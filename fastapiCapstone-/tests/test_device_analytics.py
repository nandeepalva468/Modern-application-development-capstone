import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.db import database
from app.db.database import Base
from app.db.models import AlertRow, DeviceRow, UserRow
from app.repositories.sqlalchemy_analytics_repository import SQLAlchemyAnalyticsRepository
from app.security import create_access_token, hash_password


_TEST_ADMIN_USERNAME = "analytics-admin"
_TEST_ADMIN_PASSWORD_HASH = hash_password("analytics-test-password")
_TEST_ADMIN_HEADERS = {
	"Authorization": f"Bearer {create_access_token(_TEST_ADMIN_USERNAME, _TEST_ADMIN_PASSWORD_HASH)}",
}


@pytest.fixture
def analytics_database(tmp_path, monkeypatch):
	engine = create_engine(
		f"sqlite:///{(tmp_path / 'analytics.db').as_posix()}",
		connect_args={"check_same_thread": False},
	)
	Base.metadata.create_all(engine)
	with Session(engine) as session:
		session.add(UserRow(
			username=_TEST_ADMIN_USERNAME,
			hashed_password=_TEST_ADMIN_PASSWORD_HASH,
			role="admin",
		))
		session.commit()
	monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
	monkeypatch.setattr(main, "engine", engine)
	yield engine
	engine.dispose()


@pytest.fixture
def populated_analytics(analytics_database):
	with Session(analytics_database) as session:
		session.add_all([
			DeviceRow(
				device_id=device_id,
				name=device_id.title(),
				device_type=device_type,
				ip_address=f"192.0.2.{index}",
				status=status,
			)
			for index, (device_id, device_type, status) in enumerate([
				("switch-b", "switch", "online"),
				("router-a", "router", "offline"),
				("server-b", "server", "offline"),
				("server-a", "server", "online"),
				("router-b", "router", "online"),
				("switch-a", "switch", "online"),
			], start=1)
		])
		session.add_all([
			AlertRow(
				id=alert_id,
				device_id=device_id,
				message=f"Alert {alert_id}",
				timestamp=datetime.fromisoformat(timestamp),
			)
			for alert_id, device_id, timestamp in [
				(1, "router-a", "2026-01-01T10:00:00+05:30"),
				(2, "router-a", "2026-01-01T05:00:00+00:00"),
				(3, "router-a", "2026-01-01T05:00:00+00:00"),
				(4, "server-a", "2026-01-01T06:00:00"),
				(5, "server-a", "2025-12-31T23:00:00"),
				(6, "switch-a", "2026-01-01T05:00:00+00:00"),
				(7, "orphan-device", "2026-01-02T00:00:00+00:00"),
			]
		])
		session.commit()
	return analytics_database


def test_grouped_device_totals_are_not_multiplied_by_alerts(populated_analytics):
	with Session(populated_analytics) as session:
		result = SQLAlchemyAnalyticsRepository(session).get_device_analytics()

	assert (result.total_devices, result.online_count, result.offline_count) == (6, 4, 2)
	assert result.devices_by_type == {"router": 2, "switch": 2, "server": 2}
	assert [group.model_dump() for group in result.devices_by_type_and_status] == [
		{"device_type": "router", "status": "offline", "count": 1},
		{"device_type": "router", "status": "online", "count": 1},
		{"device_type": "server", "status": "offline", "count": 1},
		{"device_type": "server", "status": "online", "count": 1},
		{"device_type": "switch", "status": "online", "count": 2},
	]


def test_alert_joins_include_zero_counts_and_repeat_threshold(populated_analytics):
	with Session(populated_analytics) as session:
		result = SQLAlchemyAnalyticsRepository(session).get_device_analytics()

	assert result.total_alerts == 7
	assert [
		(device.device_id, device.name, device.alert_count)
		for device in result.alert_counts_per_device
	] == [
		("router-a", "Router-A", 3),
		("router-b", "Router-B", 0),
		("server-a", "Server-A", 2),
		("server-b", "Server-B", 0),
		("switch-a", "Switch-A", 1),
		("switch-b", "Switch-B", 0),
	]
	assert [
		(device.device_id, device.alert_count)
		for device in result.repeated_alert_devices
	] == [("router-a", 3), ("server-a", 2)]


def test_latest_alert_subquery_orders_instants_and_breaks_ties(populated_analytics):
	with Session(populated_analytics) as session:
		result = SQLAlchemyAnalyticsRepository(session).get_device_analytics()

	assert [
		(alert.device_id, alert.id, alert.message)
		for alert in result.latest_alerts
	] == [
		("server-a", 4, "Alert 4"),
		("switch-a", 6, "Alert 6"),
		("router-a", 3, "Alert 3"),
	]
	assert result.latest_alerts[0].timestamp == datetime(2026, 1, 1, 6)
	assert result.latest_alerts[2].timestamp.isoformat() == "2026-01-01T05:00:00+00:00"


@pytest.mark.parametrize("with_device", [False, True])
def test_analytics_without_alerts_and_empty_endpoint(analytics_database, with_device):
	if with_device:
		with Session(analytics_database) as session:
			session.add(DeviceRow(
				device_id="quiet-router",
				name="Quiet router",
				device_type="router",
				ip_address="192.0.2.1",
				status="online",
			))
			session.commit()

	with TestClient(main.app, headers=_TEST_ADMIN_HEADERS) as client:
		response = client.get("/analytics/devices")

	assert response.status_code == 200
	assert response.json() == {
		"total_devices": int(with_device),
		"online_count": int(with_device),
		"offline_count": 0,
		"devices_by_type": {"router": int(with_device), "switch": 0, "server": 0},
		"devices_by_type_and_status": [
			{"device_type": "router", "status": "online", "count": 1},
		] if with_device else [],
		"total_alerts": 0,
		"alert_counts_per_device": [
			{"device_id": "quiet-router", "name": "Quiet router", "alert_count": 0},
		] if with_device else [],
		"repeated_alert_devices": [],
		"latest_alerts": [],
	}


def test_analytics_endpoint_is_read_only_and_traced(populated_analytics, caplog):
	db_path = Path(populated_analytics.url.database)
	before = hashlib.sha256(db_path.read_bytes()).hexdigest()
	statements = []

	def record_query(connection, cursor, statement, parameters, context, executemany):
		statements.append(statement)

	with TestClient(main.app, headers=_TEST_ADMIN_HEADERS) as client:
		event.listen(populated_analytics, "before_cursor_execute", record_query)
		try:
			response = client.get(
				"/analytics/devices", headers={"X-Request-ID": "analytics-test"}
			)
			repeated_response = client.get("/analytics/devices")
		finally:
			event.remove(populated_analytics, "before_cursor_execute", record_query)

	assert response.status_code == 200
	assert response.headers["X-Request-ID"] == "analytics-test"
	assert response.json() == repeated_response.json()
	result = response.json()
	assert result["total_devices"] == 6
	assert result["total_alerts"] == 7
	assert result["latest_alerts"][-1] == {
		"id": 3,
		"device_id": "router-a",
		"message": "Alert 3",
		"timestamp": "2026-01-01T05:00:00Z",
	}
	assert statements and all(
		statement.lstrip().upper().startswith("SELECT") for statement in statements
	)
	assert hashlib.sha256(db_path.read_bytes()).hexdigest() == before
	logs = [
		json.loads(record.message)
		for record in caplog.records
		if record.message.startswith("{")
	]
	completed = [
		log for log in logs
		if log.get("event") == "request_completed"
		and log.get("request_id") == "analytics-test"
	]
	assert len(completed) == 1
	assert completed[0]["path"] == "/analytics/devices"
	assert completed[0]["status_code"] == 200
