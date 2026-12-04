import structlog
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from app.auth import get_current_user, require_admin
from app.dependencies import get_device_service
from app.models import DeviceCreate, DeviceResponse, DeviceSummary, DeviceStatus, DeviceType, StatusUpdate
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe

logger = structlog.get_logger(__name__)

router = APIRouter(
	prefix="/devices",
	tags=["devices"],
	dependencies=[Depends(get_current_user)],
)


@router.post(
	"",
	response_model=DeviceResponse,
	status_code=status.HTTP_201_CREATED,
	responses={409: {"description": "A device with this ID already exists"}},
	dependencies=[Depends(require_admin)],
)
def register_device(
	device: DeviceCreate,
	service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
	logger.info("device_registration_requested", device_id=device.device_id)
	return service.register(device)


@router.get("", response_model=list[DeviceResponse])
def list_devices(
	status: DeviceStatus | None = Query(None, description="Filter by device status"),
	device_type: DeviceType | None = Query(None, description="Filter by device type"),
	search: str | None = Query(
		None, max_length=120, description="Search in device_id, name, or ip_address"
	),
	limit: int | None = Query(None, ge=1, le=100, description="Limit results (1-100)"),
	offset: int = Query(0, ge=0, description="Offset for pagination"),
	service: DeviceService = Depends(get_device_service),
) -> list[DeviceResponse]:
	return service.list(
		status=status,
		device_type=device_type,
		search=search,
		limit=limit,
		offset=offset,
	)


@router.get("/summary", response_model=DeviceSummary)
def get_device_summary(
	service: DeviceService = Depends(get_device_service),
) -> DeviceSummary:
	return service.get_device_summary()


@router.get(
	"/{device_id}",
	response_model=DeviceResponse,
	responses={404: {"description": "Device not found"}},
)
def get_device(
	device_id: Annotated[str, Path(min_length=1, max_length=64)],
	service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
	return service.get_device(device_id)


@router.get(
	"/{device_id}/probe",
	responses={404: {"description": "Device not found"}},
)
async def probe_device(
	device_id: Annotated[str, Path(min_length=1, max_length=64)],
	service: DeviceService = Depends(get_device_service),
) -> dict[str, str | bool]:
	service.get_device(device_id)
	return await simulate_device_probe(device_id)


@router.patch(
	"/{device_id}/status",
	response_model=DeviceResponse,
	responses={404: {"description": "Device not found"}},
	dependencies=[Depends(require_admin)],
)
def update_device_status(
	device_id: Annotated[str, Path(min_length=1, max_length=64)],
	status_update: StatusUpdate,
	service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
	logger.info("device_status_changed", device_id=device_id, new_status=status_update.status)
	return service.update_status(device_id, status_update)
