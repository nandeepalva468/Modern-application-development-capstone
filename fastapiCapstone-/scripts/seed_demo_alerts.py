"""Back up SQLite, then seed or remove only the reserved Hands-on 7 demo alerts."""

import argparse
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Sequence

from sqlalchemy import URL, create_engine, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow


BACKEND_DIR = Path(__file__).resolve().parents[1]
DEMO_MESSAGES = (
	"[DEMO NetPulse Hands-on 7: 1/4] Repeated-alert example: first event.",
	"[DEMO NetPulse Hands-on 7: 2/4] Repeated-alert example: second event.",
	"[DEMO NetPulse Hands-on 7: 3/4] JOIN example: switch event.",
	"[DEMO NetPulse Hands-on 7: 4/4] JOIN example: server event.",
)


@dataclass(frozen=True)
class DemoAlertResult:
	backup_path: Path
	inserted_ids: list[int]
	existing_ids: list[int]
	deleted_ids: list[int]


def backup_database(db_path: Path, backup_dir: Path) -> Path:
	if not db_path.is_file():
		raise FileNotFoundError(f"Existing SQLite database not found: {db_path}")

	with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as source:
		for table, required in {
			"devices": {"device_id", "name", "device_type", "ip_address", "status"},
			"alerts": {"id", "device_id", "message", "timestamp"},
		}.items():
			columns = {row[1] for row in source.execute(f"PRAGMA table_info({table})")}
			if not required <= columns:
				raise ValueError(
					f"Unsupported {table} schema: missing {sorted(required - columns)}. "
					"No changes made; schema changes require approval."
				)

		backup_dir.mkdir(parents=True, exist_ok=True)
		stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
		backup_path = backup_dir / f"netpulse.before-demo.{stamp}.db"
		backup_path.touch(mode=0o600, exist_ok=False)
		with closing(sqlite3.connect(backup_path)) as target:
			source.backup(target)
			if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
				raise RuntimeError(f"Backup integrity check failed: {backup_path}")
	return backup_path


def manage_demo_alerts(
	db_path: Path,
	backup_dir: Path,
	*,
	device_ids: Sequence[str] | None = None,
	cleanup: bool = False,
) -> DemoAlertResult:
	db_path = db_path.resolve()
	backup_path = backup_database(db_path, backup_dir.resolve())
	engine = create_engine(URL.create(
		"sqlite",
		database=db_path.as_uri(),
		query={"mode": "rw", "uri": "true"},
	))
	inserted_ids: list[int] = []
	existing_ids: list[int] = []
	deleted_ids: list[int] = []
	try:
		with Session(engine) as session, session.begin():
			# Serialize the marker check and insert without changing the app schema.
			session.connection().exec_driver_sql("BEGIN IMMEDIATE")
			demo_rows = list(session.scalars(
				select(AlertRow)
				.where(AlertRow.message.in_(DEMO_MESSAGES))
				.order_by(AlertRow.id)
			))
			if cleanup:
				for alert in demo_rows:
					deleted_ids.append(alert.id)
					session.delete(alert)
			else:
				if device_ids is None or len(device_ids) != 3 or len(set(device_ids)) != 3:
					raise ValueError("Provide three distinct existing device IDs.")
				devices = {
					device.device_id: device
					for device in session.scalars(
						select(DeviceRow).where(DeviceRow.device_id.in_(device_ids))
					)
				}
				missing = set(device_ids) - devices.keys()
				if missing:
					raise ValueError(f"Devices do not exist: {sorted(missing)}")
				if [devices[device_id].device_type for device_id in device_ids] != [
					"router", "switch", "server",
				]:
					raise ValueError("Provide device IDs in router, switch, server order.")
				by_message = {alert.message: alert for alert in demo_rows}
				if len(by_message) != len(demo_rows):
					raise ValueError("Duplicate demo markers found. Review or clean up demo alerts first.")
				targets = (device_ids[0], device_ids[0], device_ids[1], device_ids[2])
				now = datetime.now(timezone.utc)
				for index, (message, device_id) in enumerate(zip(DEMO_MESSAGES, targets)):
					existing = by_message.get(message)
					if existing is not None:
						if existing.device_id != device_id:
							raise ValueError(
								"Demo markers reference different devices. "
								"Clean up demo alerts before changing targets."
							)
						existing_ids.append(existing.id)
						continue
					alert = AlertRow(
						device_id=device_id,
						message=message,
						timestamp=now - timedelta(minutes=3 - index),
					)
					session.add(alert)
					session.flush()
					inserted_ids.append(alert.id)
	finally:
		engine.dispose()
	return DemoAlertResult(backup_path, inserted_ids, existing_ids, deleted_ids)


def main() -> None:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("action", choices=("seed", "cleanup"))
	parser.add_argument("--db", type=Path, default=BACKEND_DIR / "netpulse.db")
	parser.add_argument("--backup-dir", type=Path, default=BACKEND_DIR / "backups")
	parser.add_argument("--devices", nargs=3, metavar=("ROUTER_ID", "SWITCH_ID", "SERVER_ID"))
	args = parser.parse_args()
	if (args.action == "seed") != (args.devices is not None):
		parser.error("Use --devices ROUTER_ID SWITCH_ID SERVER_ID only with seed.")
	result = manage_demo_alerts(
		args.db, args.backup_dir, device_ids=args.devices, cleanup=args.action == "cleanup"
	)
	print(json.dumps({
		"action": args.action,
		"database": str(args.db.resolve()),
		"backup": str(result.backup_path),
		"inserted_ids": result.inserted_ids,
		"existing_ids": result.existing_ids,
		"deleted_ids": result.deleted_ids,
	}, indent=2))


if __name__ == "__main__":
	main()
