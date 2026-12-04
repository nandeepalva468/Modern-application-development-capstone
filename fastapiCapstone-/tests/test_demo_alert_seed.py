import sqlite3
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.db import database
from app.db.database import Base
from app.db.models import AlertRow, DeviceRow, UserRow
from app.security import create_access_token, hash_password
from scripts.seed_demo_alerts import DEMO_MESSAGES, manage_demo_alerts


TARGETS = ("demo-router", "demo-switch", "demo-server")


def records(path):
	with sqlite3.connect(path) as connection:
		return {
			table: connection.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()
			for table in ("devices", "alerts")
		}


@pytest.fixture
def demo_database(tmp_path):
	path = tmp_path / "isolated.db"
	engine = create_engine(f"sqlite:///{path.as_posix()}")
	Base.metadata.create_all(engine)
	with Session(engine) as session:
		session.add_all([
			DeviceRow(
				device_id=device_id,
				name=device_id.title(),
				device_type=device_type,
				ip_address=f"192.0.2.{index}",
				status=status,
			)
			for index, (device_id, device_type, status) in enumerate([
				("demo-router", "router", "offline"),
				("demo-switch", "switch", "online"),
				("demo-server", "server", "online"),
				("untouched-device", "server", "offline"),
			], start=1)
		])
		session.add_all([
			AlertRow(
				id=101,
				device_id="untouched-device",
				message=DEMO_MESSAGES[0] + " User-created lookalike; preserve me.",
				timestamp=datetime(2020, 1, 1, tzinfo=timezone.utc),
			),
			AlertRow(
				id=102,
				device_id="legacy-orphan",
				message="Existing non-demo alert",
				timestamp=datetime(2020, 1, 2, tzinfo=timezone.utc),
			),
		])
		session.commit()
	yield path, engine, tmp_path / "backups"
	engine.dispose()


def test_seed_twice_backs_up_before_writes_and_preserves_existing_rows(demo_database):
	path, _, backups = demo_database
	before = records(path)
	first = manage_demo_alerts(path, backups, device_ids=TARGETS)
	after = records(path)
	second = manage_demo_alerts(path, backups, device_ids=TARGETS)

	assert len(first.inserted_ids) == 4
	assert first.existing_ids == first.deleted_ids == []
	assert second.inserted_ids == second.deleted_ids == []
	assert second.existing_ids == first.inserted_ids
	assert first.backup_path != second.backup_path
	assert records(first.backup_path) == before
	assert records(second.backup_path) == after
	assert records(path) == after
	assert after["devices"] == before["devices"]
	assert after["alerts"][:2] == before["alerts"]
	assert len(after["alerts"]) == len(before["alerts"]) + 4


def test_cleanup_is_exact_repeatable_and_allows_reseeding(demo_database):
	path, _, backups = demo_database
	before = records(path)
	seeded = manage_demo_alerts(path, backups, device_ids=TARGETS)
	with_demos = records(path)
	cleaned = manage_demo_alerts(path, backups, cleanup=True)
	second_cleanup = manage_demo_alerts(path, backups, cleanup=True)

	assert cleaned.deleted_ids == seeded.inserted_ids
	assert cleaned.inserted_ids == cleaned.existing_ids == []
	assert records(cleaned.backup_path) == with_demos
	assert second_cleanup.deleted_ids == []
	assert records(path) == before
	reseeded = manage_demo_alerts(path, backups, device_ids=TARGETS)
	assert len(reseeded.inserted_ids) == 4
	assert records(path)["devices"] == before["devices"]


@pytest.mark.parametrize("targets", [
	("demo-router", "demo-switch", "missing-device"),
	("demo-router", "demo-router", "demo-server"),
	("demo-switch", "demo-router", "demo-server"),
])
def test_invalid_targets_do_not_change_any_records(demo_database, targets):
	path, _, backups = demo_database
	before = records(path)
	with pytest.raises(ValueError):
		manage_demo_alerts(path, backups, device_ids=targets)
	assert records(path) == before


def test_conflicting_existing_marker_rolls_back_partial_inserts(demo_database):
	path, engine, backups = demo_database
	with Session(engine) as session:
		session.add(AlertRow(
			device_id="demo-server",
			message=DEMO_MESSAGES[1],
			timestamp=datetime(2020, 1, 3, tzinfo=timezone.utc),
		))
		session.commit()
	before = records(path)
	with pytest.raises(ValueError, match="different devices"):
		manage_demo_alerts(path, backups, device_ids=TARGETS)
	assert records(path) == before


def test_missing_alert_schema_stops_without_creating_tables(tmp_path):
	path = tmp_path / "no-alerts.db"
	with sqlite3.connect(path) as connection:
		connection.execute(
			"CREATE TABLE devices (device_id TEXT, name TEXT, device_type TEXT, "
			"ip_address TEXT, status TEXT)"
		)
	before = path.read_bytes()
	with pytest.raises(ValueError, match="Unsupported alerts schema"):
		manage_demo_alerts(path, tmp_path / "backups", device_ids=TARGETS)
	assert path.read_bytes() == before
	assert not (tmp_path / "backups").exists()


def test_missing_database_is_not_created(tmp_path):
	path = tmp_path / "missing.db"
	with pytest.raises(FileNotFoundError):
		manage_demo_alerts(path, tmp_path / "backups", device_ids=TARGETS)
	assert not path.exists()


def test_backup_failure_prevents_writes(demo_database, tmp_path):
	path, _, _ = demo_database
	blocked = tmp_path / "not-a-directory"
	blocked.write_text("Do not replace")
	before = records(path)
	with pytest.raises(FileExistsError):
		manage_demo_alerts(path, blocked, device_ids=TARGETS)
	assert records(path) == before


def test_seeded_join_group_having_latest_and_traced_endpoint(demo_database, monkeypatch):
	path, engine, backups = demo_database
	seeded = manage_demo_alerts(path, backups, device_ids=TARGETS)
	monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
	monkeypatch.setattr(main, "engine", engine)
	admin_username = "demo-analytics-admin"
	admin_password_hash = hash_password("demo-analytics-password")
	with Session(engine) as session:
		session.add(UserRow(
			username=admin_username,
			hashed_password=admin_password_hash,
			role="admin",
		))
		session.commit()
	statements = []

	def record_query(connection, cursor, statement, parameters, context, executemany):
		statements.append(statement)

	with TestClient(
		main.app,
		headers={
			"Authorization": f"Bearer {create_access_token(admin_username, admin_password_hash)}",
		},
	) as client:
		event.listen(engine, "before_cursor_execute", record_query)
		try:
			response = client.get(
				"/analytics/devices", headers={"X-Request-ID": "demo-seed-test"}
			)
		finally:
			event.remove(engine, "before_cursor_execute", record_query)

	assert response.status_code == 200
	assert response.headers["X-Request-ID"] == "demo-seed-test"
	result = response.json()
	assert (result["total_devices"], result["online_count"], result["offline_count"]) == (4, 2, 2)
	assert result["devices_by_type"] == {"router": 1, "switch": 1, "server": 2}
	assert result["total_alerts"] == 6
	assert result["repeated_alert_devices"] == [{
		"device_id": "demo-router", "name": "Demo-Router", "alert_count": 2,
	}]
	assert {row["device_id"]: row["alert_count"] for row in result["alert_counts_per_device"]} == {
		"demo-router": 2, "demo-switch": 1, "demo-server": 1, "untouched-device": 1,
	}
	assert [row["id"] for row in result["latest_alerts"]] == [
		seeded.inserted_ids[3], seeded.inserted_ids[2], seeded.inserted_ids[1], 101,
	]
	sql = "\n".join(statements).upper()
	for clause in ("JOIN DEVICES", "LEFT OUTER JOIN", "GROUP BY", "HAVING", "EXISTS", "ORDER BY"):
		assert clause in sql
	assert all(statement.lstrip().upper().startswith("SELECT") for statement in statements)
