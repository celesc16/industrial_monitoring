from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.api.v1.endpoints import (
    health,
    incidents,
    maintenance,
    readings,
    sensors,
    simulate,
    stats,
)

# Todo lo que se agregue acá pide sesión. Solo queda afuera el chequeo de salud.
protected_router = APIRouter(dependencies=[Depends(get_current_user)])

protected_router.include_router(incidents.router)
protected_router.include_router(maintenance.router)
protected_router.include_router(readings.router)
protected_router.include_router(sensors.router)
protected_router.include_router(simulate.router)
protected_router.include_router(stats.router)

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(protected_router)
