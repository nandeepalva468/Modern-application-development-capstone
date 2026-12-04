from datetime import datetime
from ipaddress import IPv4Address
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints


DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]


class DeviceCreate(BaseModel):
	model_config = ConfigDict(
		json_schema_extra={
			"examples": [
				{
					"device_id": "router-01",
					"name": "Main router",
					"device_type": "router",
					"ip_address": "192.168.1.10",
					"status": "online",
				}
			]
		}
	)

	device_id: Annotated[
		str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
	]
	name: Annotated[
		str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
	]
	device_type: DeviceType
	ip_address: IPv4Address
	status: DeviceStatus = "online"


class DeviceResponse(BaseModel):
	device_id: str
	name: str
	device_type: DeviceType
	ip_address: IPv4Address
	status: DeviceStatus


class DeviceSummary(BaseModel):
	total_devices: int
	online_count: int
	offline_count: int
	device_types: list[DeviceType]


class StatusUpdate(BaseModel):
	model_config = ConfigDict(json_schema_extra={"examples": [{"status": "offline"}]})

	status: DeviceStatus


class AlertResponse(BaseModel):
	device_id: str
	message: str
	timestamp: datetime


class DeviceGroupCount(BaseModel):
	device_type: DeviceType
	status: DeviceStatus
	count: int


class DeviceAlertCount(BaseModel):
	device_id: str
	name: str
	alert_count: int


class AnalyticsAlertResponse(AlertResponse):
	id: int


class DeviceAnalytics(BaseModel):
	total_devices: int
	online_count: int
	offline_count: int
	devices_by_type: dict[DeviceType, int]
	devices_by_type_and_status: list[DeviceGroupCount]
	total_alerts: int
	alert_counts_per_device: list[DeviceAlertCount]
	repeated_alert_devices: list[DeviceAlertCount]
	latest_alerts: list[AnalyticsAlertResponse]


class HealthResponse(BaseModel):
	status: Literal["ok"]
