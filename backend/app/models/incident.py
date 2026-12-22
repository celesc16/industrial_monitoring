import enum

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.db.base import Base


class IncidentCause(str, enum.Enum):
    PUERTA_ABIERTA = "puerta_abierta"
    CORTE_ENERGIA = "corte_energia"
    EXCESO_FRIO = "exceso_frio"
    FALLA_EQUIPO = "falla_equipo"
    SIN_DETERMINAR = "sin_determinar"


class IncidentEndReason(str, enum.Enum):
    RECUPERADO = "recuperado"
    SIN_DATOS = "sin_datos"
    SENSOR_DESACTIVADO = "sensor_desactivado"


class Incident(Base):
    """Grupo de lecturas seguidas fuera del rango de un equipo."""

    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)

    sensor_id = Column(
        String(50),
        ForeignKey("sensors.id"),
        nullable=False,
        index=True,
    )

    started_at = Column(DateTime, nullable=False, index=True)
    last_anomaly_at = Column(DateTime, nullable=False)

    # None mientras el incidente sigue en curso.
    ended_at = Column(DateTime, nullable=True, index=True)
    end_reason = Column(String(32), nullable=True)

    readings_count = Column(Integer, nullable=False)

    # Temperatura más alejada del rango durante el incidente.
    peak_temperature = Column(Float, nullable=False)

    # Rango vigente al abrirse, por si después se cambia en el equipo.
    min_temp = Column(Float, nullable=False)
    max_temp = Column(Float, nullable=False)

    probable_cause = Column(String(32), nullable=False)

    sensor = relationship("Sensor")

    @property
    def sensor_name(self) -> str:
        return self.sensor.name

    @property
    def duration_seconds(self) -> float:
        end = self.ended_at or self.last_anomaly_at

        return (end - self.started_at).total_seconds()
