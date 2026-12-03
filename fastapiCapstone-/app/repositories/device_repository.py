from copy import deepcopy

from app.models import AlertResponse, DeviceResponse, DeviceStatus, DeviceType, StatusUpdate


class InMemoryDeviceRepository:
	def __init__(self) -> None:
		self._devices: dict[str, DeviceResponse] = {}
		self._alerts: list[AlertResponse] = []

	def add_device(self, device: DeviceResponse) -> DeviceResponse:
		stored_device = deepcopy(device)
		self._devices[stored_device.device_id] = stored_device
		return deepcopy(stored_device)

	def list_devices(
		self,
		status: DeviceStatus | None = None,
		device_type: DeviceType | None = None,
		search: str | None = None,
		limit: int | None = None,
		offset: int = 0,
	) -> list[DeviceResponse]:
		devices = list(self._devices.values())
		
		# Apply filters
		if status is not None:
			devices = [d for d in devices if d.status == status]
		
		if device_type is not None:
			devices = [d for d in devices if d.device_type == device_type]
		
		if search is not None:
			search_lower = search.lower()
			devices = [
				d for d in devices
				if search_lower in d.device_id.lower()
				or search_lower in d.name.lower()
				or search_lower in str(d.ip_address).lower()
			]
		
		# Sort by device_id
		devices = sorted(devices, key=lambda d: d.device_id)
		
		# Apply pagination
		if offset > 0:
			devices = devices[offset:]
		
		if limit is not None:
			devices = devices[:limit]
		
		return deepcopy(devices)

	def get_device(self, device_id: str) -> DeviceResponse | None:
		device = self._devices.get(device_id)
		return deepcopy(device) if device is not None else None

	def update_status(
		self, device_id: str, status: DeviceStatus | StatusUpdate
	) -> DeviceResponse | None:
		device = self._devices.get(device_id)
		if device is None:
			return None

		status_value = status.status if isinstance(status, StatusUpdate) else StatusUpdate(status=status).status
		updated_device = deepcopy(device)
		updated_device.status = status_value
		self._devices[device_id] = updated_device
		return deepcopy(updated_device)

	def save_alert(self, alert: AlertResponse) -> AlertResponse:
		stored_alert = deepcopy(alert)
		self._alerts.append(stored_alert)
		return deepcopy(stored_alert)

	def list_alerts(self) -> list[AlertResponse]:
		return deepcopy(self._alerts)
