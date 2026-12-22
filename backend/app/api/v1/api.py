from fastapi import APIRouter

from app.api.v1.endpoints import (
    health,
    incidents,
    maintenance,
    readings,
    sensors,
    simulate,
    stats,
)

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(incidents.router)
api_router.include_router(maintenance.router)
api_router.include_router(readings.router)
api_router.include_router(sensors.router)
api_router.include_router(simulate.router)
api_router.include_router(stats.router)