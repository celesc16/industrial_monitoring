import enum

from sqlalchemy import Boolean, Column, DateTime, Float, String
from sqlalchemy.orm import relationship

from app.core.time import utc_now_naive
from app.db.base import Base


class EquipmentType(str, enum.Enum):
    REFRIGERADOR = "refrigerador"
    CAMARA_FRIA = "camara_fria"
    AMBIENTE_CONTROLADO = "ambiente_controlado"


DEFAULT_TEMP_RANGES: dict[str, tuple[float, float]] = {
    EquipmentType.REFRIGERADOR.value: (2.0, 8.0),
    EquipmentType.CAMARA_FRIA.value: (8.0, 15.0),
    EquipmentType.AMBIENTE_CONTROLADO.value: (15.0, 30.0),
}


def default_temp_range(equipment_type: str) -> tuple[float, float]:
    """Rango de temperatura por defecto según el tipo de equipo."""
    return DEFAULT_TEMP_RANGES.get(
        equipment_type,
        DEFAULT_TEMP_RANGES[EquipmentType.REFRIGERADOR.value],
    )


class Sensor(Base):
    __tablename__ = "sensors"

    id = Column(String(50), primary_key=True, index=True)

    name = Column(String(120), nullable=False)
    location = Column(String(180), nullable=False)
    description = Column(String(255), nullable=True)

    equipment_type = Column(
        String(32),
        nullable=False,
        default=EquipmentType.REFRIGERADOR.value,
        index=True,
    )
    min_temp = Column(Float, nullable=True)
    max_temp = Column(Float, nullable=True)
    calibrated_at = Column(DateTime, nullable=True)

    is_active = Column(Boolean, nullable=False, default=True, index=True)

    last_seen_at = Column(DateTime, nullable=True, index=True)

    created_at = Column(
        DateTime,
        nullable=False,
        default=utc_now_naive,
    )

    updated_at = Column(
        DateTime,
        nullable=False,
        default=utc_now_naive,
        onupdate=utc_now_naive,
    )

    readings = relationship(
        "Reading",
        back_populates="sensor",
    )


def resolve_temp_range(sensor: Sensor) -> tuple[float, float]:
    """Rango efectivo del equipo.

    Si el equipo no tiene rango propio configurado, se usa el
    rango por defecto de su tipo.
    """
    if (
        sensor.min_temp is not None
        and sensor.max_temp is not None
    ):
        return sensor.min_temp, sensor.max_temp

    return default_temp_range(sensor.equipment_type)
