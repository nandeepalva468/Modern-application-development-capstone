from typing import Protocol

from app.models import AlertResponse, DeviceAnalytics, DeviceResponse, DeviceStatus, DeviceType, StatusUpdate


class AnalyticsRepository(Protocol):
	def get_device_analytics(self) -> DeviceAnalytics: ...


class DeviceRepository(Protocol):
	def add_device(self, device: DeviceResponse) -> DeviceResponse: ...

	def list_devices(
		self,
		status: DeviceStatus | None = None,
		device_type: DeviceType | None = None,
		search: str | None = None,
		limit: int | None = None,
		offset: int = 0,
	) -> list[DeviceResponse]: ...

	def get_device(self, device_id: str) -> DeviceResponse | None: ...

	def update_status(
		self, device_id: str, status: DeviceStatus | StatusUpdate
	) -> DeviceResponse | None: ...

	def save_alert(self, alert: AlertResponse) -> AlertResponse: ...

	def list_alerts(self) -> list[AlertResponse]: ...