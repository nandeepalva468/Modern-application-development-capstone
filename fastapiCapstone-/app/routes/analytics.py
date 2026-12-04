from fastapi import APIRouter, Depends

from app.auth import get_current_user
from app.dependencies import get_analytics_repository
from app.models import DeviceAnalytics
from app.repositories.contracts import AnalyticsRepository


router = APIRouter(
	prefix="/analytics",
	tags=["analytics"],
	dependencies=[Depends(get_current_user)],
)


@router.get("/devices", response_model=DeviceAnalytics)
def get_device_analytics(
	repository: AnalyticsRepository = Depends(get_analytics_repository),
) -> DeviceAnalytics:
	return repository.get_device_analytics()
