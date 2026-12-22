from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import relationship

from app.core.time import utc_now_naive
from app.db.base import Base


class Reading(Base):
    __tablename__ = "readings"

    id = Column(Integer, primary_key=True, index=True)

    timestamp = Column(
        DateTime,
        nullable=False,
        default=utc_now_naive,
        index=True,
    )

    sensor_id = Column(
        String(50),
        ForeignKey("sensors.id"),
        nullable=False,
        index=True,
    )

    temperature = Column(Float, nullable=False)
    humidity = Column(Float, nullable=True)
    door_open = Column(Boolean, nullable=True)

    is_anomaly = Column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    sensor = relationship(
        "Sensor",
        back_populates="readings",
    )
