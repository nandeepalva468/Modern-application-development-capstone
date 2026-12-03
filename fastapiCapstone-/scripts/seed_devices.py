#!/usr/bin/env python
"""Seed NetPulse database with demo devices.

This script is idempotent: it identifies existing demo records by name or IP
and skips them on repeated runs. It reports inserted and skipped counts.

Usage:
    python scripts/seed_devices.py
"""

import sys
from pathlib import Path

# Add parent directory to path so imports work
sys.path.insert(0, str(Path(__file__).parent.parent))

from ipaddress import IPv4Address

from app.db.database import SessionLocal, engine, Base
from app.db.models import DeviceRow
from app.models import DeviceResponse
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService, DeviceAlreadyExistsError

# Exact 15 devices from the dataset
SEED_DEVICES = [
    {"name": "Cisco-Core-Router-01", "device_type": "router", "ip_address": "192.168.60.11", "status": "online"},
    {"name": "Branch-Router-02", "device_type": "router", "ip_address": "192.168.60.12", "status": "offline"},
    {"name": "Office-Router-03", "device_type": "router", "ip_address": "192.168.60.13", "status": "online"},
    {"name": "Edge-Router-04", "device_type": "router", "ip_address": "192.168.60.14", "status": "online"},
    {"name": "Lab-Router-05", "device_type": "router", "ip_address": "192.168.60.15", "status": "offline"},
    {"name": "Cisco-Edge-Switch-01", "device_type": "switch", "ip_address": "10.20.60.21", "status": "online"},
    {"name": "Floor-Switch-02", "device_type": "switch", "ip_address": "10.20.60.22", "status": "online"},
    {"name": "Branch-Switch-03", "device_type": "switch", "ip_address": "10.20.60.23", "status": "offline"},
    {"name": "Lab-Switch-04", "device_type": "switch", "ip_address": "10.20.60.24", "status": "online"},
    {"name": "Access-Switch-05", "device_type": "switch", "ip_address": "10.20.60.25", "status": "online"},
    {"name": "App-Server-01", "device_type": "server", "ip_address": "172.16.60.31", "status": "online"},
    {"name": "Database-Server-02", "device_type": "server", "ip_address": "172.16.60.32", "status": "online"},
    {"name": "Backup-Server-03", "device_type": "server", "ip_address": "172.16.60.33", "status": "offline"},
    {"name": "File-Server-04", "device_type": "server", "ip_address": "172.16.60.34", "status": "online"},
    {"name": "Monitoring-Server-05", "device_type": "server", "ip_address": "172.16.60.35", "status": "online"},
]


def device_exists_by_name_or_ip(session, name: str, ip_address: str) -> bool:
    """Check if a device with the given name or IP already exists."""
    return session.query(DeviceRow).filter(
        (DeviceRow.name == name) | (DeviceRow.ip_address == ip_address)
    ).first() is not None


def seed_database():
    """Seed the database with demo devices."""
    # Ensure tables exist
    Base.metadata.create_all(engine)
    
    session = SessionLocal()
    try:
        inserted = 0
        skipped = 0
        
        for device_data in SEED_DEVICES:
            name = device_data["name"]
            ip_address = device_data["ip_address"]
            
            # Check if device already exists by name or IP (stable unique attributes)
            if device_exists_by_name_or_ip(session, name, ip_address):
                skipped += 1
                print(f"  Skipped: {name} ({ip_address}) - already exists")
                continue
            
            # Generate device_id from name (replace hyphens/spaces with hyphens, lowercase)
            device_id = name.lower().replace(" ", "-")
            
            # Create device using the service
            repository = SQLAlchemyDeviceRepository(session)
            service = DeviceService(repository)
            
            try:
                device_response = DeviceResponse(
                    device_id=device_id,
                    name=name,
                    device_type=device_data["device_type"],
                    ip_address=IPv4Address(ip_address),
                    status=device_data["status"],
                )
                service.register(device_response)
                inserted += 1
                print(f"  Inserted: {name} ({ip_address}) - {device_data['device_type']} - {device_data['status']}")
            except DeviceAlreadyExistsError:
                # Device with same ID already exists - skip
                skipped += 1
                print(f"  Skipped: {name} - device_id '{device_id}' already exists")
        
        # Commit all changes
        session.commit()
        
        print(f"\n✓ Seed complete: {inserted} inserted, {skipped} skipped")
        return inserted, skipped
        
    except Exception as e:
        session.rollback()
        print(f"✗ Error during seeding: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    print("Seeding NetPulse database with demo devices...")
    seed_database()
