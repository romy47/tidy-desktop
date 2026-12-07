from typing import Annotated

from fastapi import APIRouter, Depends

from tidy_desktop.health.schemas import Health
from tidy_desktop.health.service import HealthService, get_health_service

router = APIRouter(tags=["health"])


@router.get("/health")
def health(service: Annotated[HealthService, Depends(get_health_service)]) -> Health:
    return service.check()
