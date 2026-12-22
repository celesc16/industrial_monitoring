from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.models.sensor import EquipmentType


SensorConnectionStatus = Literal["online", "offline", "inactive"]


class SensorLatestReading(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: datetime
    temperature: float
    humidity: float | None = None
    door_open: bool | None = None
    is_anomaly: bool


class SensorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    location: str
    description: str | None
    equipment_type: EquipmentType
    min_temp: float
    max_temp: float
    calibrated_at: datetime | None
    is_active: bool
    connection_status: SensorConnectionStatus
    last_seen_at: datetime | None
    created_at: datetime
    updated_at: datetime
    latest_reading: SensorLatestReading | None


class SensorStatusUpdate(BaseModel):
    is_active: bool
