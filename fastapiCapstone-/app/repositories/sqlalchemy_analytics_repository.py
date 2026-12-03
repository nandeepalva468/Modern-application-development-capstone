from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.db.models import AlertRow, DeviceRow
from app.models import (
	AnalyticsAlertResponse,
	DeviceAlertCount,
	DeviceAnalytics,
	DeviceGroupCount,
	DeviceType,
)


class SQLAlchemyAnalyticsRepository:
	def __init__(self, session: Session) -> None:
		self._session = session

	def get_device_analytics(self) -> DeviceAnalytics:
		grouped_query = (
			select(
				DeviceRow.device_type,
				DeviceRow.status,
				func.count().label("device_count"),
			)
			.group_by(DeviceRow.device_type, DeviceRow.status)
			.order_by(DeviceRow.device_type, DeviceRow.status)
		)
		groups = [
			DeviceGroupCount(
				device_type=row.device_type,
				status=row.status,
				count=row.device_count,
			)
			for row in self._session.execute(grouped_query)
		]
		devices_by_type: dict[DeviceType, int] = {"router": 0, "switch": 0, "server": 0}
		for group in groups:
			devices_by_type[group.device_type] += group.count

		alert_count = func.count(AlertRow.id).label("alert_count")
		device_counts_query = (
			select(DeviceRow.device_id, DeviceRow.name, alert_count)
			.select_from(DeviceRow)
			.group_by(DeviceRow.device_id, DeviceRow.name)
		)
		all_device_counts = device_counts_query.outerjoin(
			AlertRow, AlertRow.device_id == DeviceRow.device_id
		).order_by(DeviceRow.device_id)
		repeated_device_counts = (
			device_counts_query
			.join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
			.having(alert_count >= 2)
			.order_by(alert_count.desc(), DeviceRow.device_id)
		)

		newer_alert = aliased(AlertRow)
		alert_time = func.julianday(AlertRow.timestamp)
		newer_time = func.julianday(newer_alert.timestamp)
		# Compare instants, not ISO strings with potentially different UTC offsets.
		newer_alert_exists = (
			select(newer_alert.id)
			.where(and_(
				newer_alert.device_id == AlertRow.device_id,
				or_(
					newer_time > alert_time,
					and_(newer_time == alert_time, newer_alert.id > AlertRow.id),
				),
			))
			.correlate(AlertRow)
			.exists()
		)
		latest_query = (
			select(AlertRow)
			.join(DeviceRow, DeviceRow.device_id == AlertRow.device_id)
			.where(~newer_alert_exists)
			.order_by(alert_time.desc(), AlertRow.id.desc())
		)

		return DeviceAnalytics(
			total_devices=sum(group.count for group in groups),
			online_count=sum(group.count for group in groups if group.status == "online"),
			offline_count=sum(group.count for group in groups if group.status == "offline"),
			devices_by_type=devices_by_type,
			devices_by_type_and_status=groups,
			total_alerts=self._session.execute(select(func.count(AlertRow.id))).scalar_one(),
			alert_counts_per_device=[
				DeviceAlertCount.model_validate(row._mapping)
				for row in self._session.execute(all_device_counts)
			],
			repeated_alert_devices=[
				DeviceAlertCount.model_validate(row._mapping)
				for row in self._session.execute(repeated_device_counts)
			],
			latest_alerts=[
				AnalyticsAlertResponse.model_validate(row, from_attributes=True)
				for row in self._session.scalars(latest_query)
			],
		)
