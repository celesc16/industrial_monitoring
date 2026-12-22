from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.models.reading import Reading
from app.models.sensor import EquipmentType, Sensor, resolve_temp_range
from app.services.sensor_service import (
    get_connection_status,
    get_latest_reading,
    serialize_sensor,
)


def _build_sensor(
    is_active: bool = True,
    last_seen_at: datetime | None = None,
    equipment_type: str = EquipmentType.REFRIGERADOR.value,
    min_temp: float | None = None,
    max_temp: float | None = None,
) -> Sensor:
    return Sensor(
        id="SENSOR-001",
        name="Heladera de vacunas",
        location="Sala de vacunación - Piso 1",
        description="Heladera de storage de vacunas.",
        equipment_type=equipment_type,
        min_temp=min_temp,
        max_temp=max_temp,
        is_active=is_active,
        last_seen_at=last_seen_at,
    )


class TestGetConnectionStatus:
    def test_inactive_sensor_is_inactive(self):
        sensor = _build_sensor(is_active=False)

        assert get_connection_status(sensor) == "inactive"

    def test_active_sensor_without_last_seen_is_offline(self):
        sensor = _build_sensor(is_active=True, last_seen_at=None)

        assert get_connection_status(sensor) == "offline"

    def test_active_sensor_with_recent_activity_is_online(self):
        sensor = _build_sensor(
            is_active=True,
            last_seen_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )

        assert get_connection_status(sensor) == "online"

    def test_active_sensor_with_stale_activity_is_offline(self):
        stale = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(
            seconds=settings.sensor_offline_seconds + 1
        )
        sensor = _build_sensor(is_active=True, last_seen_at=stale)

        assert get_connection_status(sensor) == "offline"


class TestGetLatestReading:
    def test_returns_none_without_readings(self, db):
        assert get_latest_reading(db, "SENSOR-001") is None

    def test_returns_newest_reading(self, db):
        older = Reading(
            timestamp=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=5),
            sensor_id="SENSOR-001",
            temperature=4.0,
            humidity=45.0,
            door_open=False,
            is_anomaly=False,
        )
        newer = Reading(
            timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
            sensor_id="SENSOR-001",
            temperature=6.0,
            humidity=44.0,
            door_open=True,
            is_anomaly=False,
        )
        other_sensor = Reading(
            timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
            sensor_id="SENSOR-002",
            temperature=10.0,
            humidity=50.0,
            door_open=False,
            is_anomaly=False,
        )
        db.add_all([older, newer, other_sensor])
        db.commit()

        latest = get_latest_reading(db, "SENSOR-001")

        assert latest is not None
        assert latest.temperature == 6.0
        assert latest.humidity == 44.0
        assert latest.door_open is True


class TestSerializeSensor:
    def test_serialize_without_readings(self, db):
        sensor = db.get(Sensor, "SENSOR-001")
        data = serialize_sensor(db, sensor)

        assert data["id"] == "SENSOR-001"
        assert data["name"] == "Heladera de vacunas"
        assert data["equipment_type"] == EquipmentType.REFRIGERADOR.value
        assert data["min_temp"] == 2.0
        assert data["max_temp"] == 8.0
        assert data["calibrated_at"] is not None
        assert data["is_active"] is True
        assert data["connection_status"] in {"online", "offline", "inactive"}
        assert data["last_seen_at"] is None
        assert data["latest_reading"] is None

    def test_serialize_uses_type_range_without_explicit_range(self):
        sensor = _build_sensor(
            equipment_type=EquipmentType.CAMARA_FRIA.value,
        )

        min_temp, max_temp = resolve_temp_range(sensor)

        assert (min_temp, max_temp) == (8.0, 15.0)

    def test_serialize_includes_latest_reading(self, db):
        db.add(
            Reading(
                timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
                sensor_id="SENSOR-001",
                temperature=12.0,
                humidity=52.0,
                door_open=True,
                is_anomaly=True,
            )
        )
        db.commit()

        sensor = db.get(Sensor, "SENSOR-001")
        data = serialize_sensor(db, sensor)

        assert data["latest_reading"] is not None
        assert data["latest_reading"].temperature == 12.0
        assert data["latest_reading"].humidity == 52.0
        assert data["latest_reading"].door_open is True
        assert data["latest_reading"].is_anomaly is True