from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.incident import IncidentCause, IncidentEndReason
from app.schemas.reading import PaginationOut


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sensor_id: str
    sensor_name: str
    started_at: datetime
    last_anomaly_at: datetime
    ended_at: datetime | None
    end_reason: IncidentEndReason | None
    duration_seconds: float
    readings_count: int
    peak_temperature: float
    min_temp: float
    max_temp: float
    probable_cause: IncidentCause


class IncidentsPageOut(BaseModel):
    items: list[IncidentOut]
    pagination: PaginationOut
