from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse, DeviceResponse, DeviceStatus, DeviceType, StatusUpdate


class SQLAlchemyDeviceRepository:
	def __init__(self, session: Session) -> None:
		self._session = session

	def add_device(self, device: DeviceResponse) -> DeviceResponse:
		self._session.add(DeviceRow(
			device_id=device.device_id,
			name=device.name,
			device_type=device.device_type,
			ip_address=str(device.ip_address),
			status=device.status,
		))
		return device.model_copy(deep=True)

	def list_devices(
		self,
		status: DeviceStatus | None = None,
		device_type: DeviceType | None = None,
		search: str | None = None,
		limit: int | None = None,
		offset: int = 0,
	) -> list[DeviceResponse]:
		query = select(DeviceRow)
		
		if status is not None:
			query = query.where(DeviceRow.status == status)
		
		if device_type is not None:
			query = query.where(DeviceRow.device_type == device_type)
		
		if search is not None:
			search_pattern = f"%{search}%"
			query = query.where(
				(DeviceRow.device_id.ilike(search_pattern)) |
				(DeviceRow.name.ilike(search_pattern)) |
				(DeviceRow.ip_address.ilike(search_pattern))
			)
		
		# Sort by device_id before pagination
		query = query.order_by(DeviceRow.device_id)
		
		# Apply offset
		if offset > 0:
			query = query.offset(offset)
		
		# Apply limit
		if limit is not None:
			query = query.limit(limit)
		
		rows = self._session.scalars(query).all()
		return [DeviceResponse.model_validate(row, from_attributes=True) for row in rows]

	def get_device(self, device_id: str) -> DeviceResponse | None:
		row = self._session.scalar(
			select(DeviceRow).where(DeviceRow.device_id == device_id)
		)
		if row is None:
			return None
		return DeviceResponse.model_validate(row, from_attributes=True)

	def update_status(
		self, device_id: str, status: DeviceStatus | StatusUpdate
	) -> DeviceResponse | None:
		row = self._session.scalar(
			select(DeviceRow).where(DeviceRow.device_id == device_id)
		)
		if row is None:
			return None
		row.status = (
			status.status if isinstance(status, StatusUpdate)
			else StatusUpdate(status=status).status
		)
		return DeviceResponse.model_validate(row, from_attributes=True)

	def save_alert(self, alert: AlertResponse) -> AlertResponse:
		self._session.add(AlertRow(
			device_id=alert.device_id,
			message=alert.message,
			timestamp=alert.timestamp,
		))
		return alert.model_copy(deep=True)

	def list_alerts(self) -> list[AlertResponse]:
		rows = self._session.scalars(select(AlertRow).order_by(AlertRow.id)).all()
		return [AlertResponse.model_validate(row, from_attributes=True) for row in rows]
