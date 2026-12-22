from dataclasses import dataclass

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import SensorNotFoundError
from app.models.incident import Incident
from app.models.reading import Reading
from app.models.sensor import Sensor

SECONDS_PER_DAY = 86_400.0


@dataclass
class SensorUsageHistory:
    sensor_id: str
    span_days: float
    incident_count: int
    failure_intervals_days: list[float]


class MaintenanceRepository:
    """Data access for the maintenance scheduler domain."""

    def __init__(self, db: Session):
        self._db = db

    def get_usage_history(self, sensor_id: str) -> SensorUsageHistory:
        if self._db.get(Sensor, sensor_id) is None:
            raise SensorNotFoundError(sensor_id)

        first_reading_at, last_reading_at = (
            self._db.query(
                func.min(Reading.timestamp),
                func.max(Reading.timestamp),
            )
            .filter(Reading.sensor_id == sensor_id)
            .one()
        )

        span_days = (
            (last_reading_at - first_reading_at).total_seconds()
            / SECONDS_PER_DAY
            if first_reading_at is not None
            else 0.0
        )

        incidents = (
            self._db.query(Incident)
            .filter(Incident.sensor_id == sensor_id)
            .order_by(Incident.started_at.asc())
            .all()
        )

        # Tiempo de funcionamiento normal entre el final de un incidente
        # y el comienzo del siguiente.
        failure_intervals_days = [
            (current.started_at - previous.ended_at).total_seconds()
            / SECONDS_PER_DAY
            for previous, current in zip(incidents, incidents[1:])
            if previous.ended_at is not None
            and current.started_at > previous.ended_at
        ]

        return SensorUsageHistory(
            sensor_id=sensor_id,
            span_days=span_days,
            incident_count=len(incidents),
            failure_intervals_days=failure_intervals_days,
        )
