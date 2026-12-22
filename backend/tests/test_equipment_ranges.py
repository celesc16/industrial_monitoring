"""Tests de los rangos de temperatura por tipo de equipo."""

import pytest

from app.models.sensor import (
    DEFAULT_TEMP_RANGES,
    EquipmentType,
    Sensor,
    default_temp_range,
    resolve_temp_range,
)
from app.schemas.reading import SensorReadingIn


class TestDefaultTempRange:
    def test_refrigerador_range(self):
        assert default_temp_range(
            EquipmentType.REFRIGERADOR.value
        ) == (2.0, 8.0)

    def test_camara_fria_range(self):
        assert default_temp_range(
            EquipmentType.CAMARA_FRIA.value
        ) == (8.0, 15.0)

    def test_ambiente_controlado_range(self):
        assert default_temp_range(
            EquipmentType.AMBIENTE_CONTROLADO.value
        ) == (15.0, 30.0)

    def test_unknown_type_falls_back_to_refrigerador(self):
        assert default_temp_range("desconocido") == (2.0, 8.0)

    def test_every_equipment_type_has_a_range(self):
        for equipment_type in EquipmentType:
            assert equipment_type.value in DEFAULT_TEMP_RANGES


class TestResolveTempRange:
    def test_uses_type_range_when_not_configured(self):
        sensor = Sensor(
            id="SENSOR-X",
            name="Cámara de depósito",
            location="Depósito",
            equipment_type=EquipmentType.CAMARA_FRIA.value,
        )

        assert resolve_temp_range(sensor) == (8.0, 15.0)

    def test_explicit_range_wins_over_type_range(self):
        sensor = Sensor(
            id="SENSOR-X",
            name="Heladera de vacunas",
            location="Sala",
            equipment_type=EquipmentType.REFRIGERADOR.value,
            min_temp=2.5,
            max_temp=7.5,
        )

        assert resolve_temp_range(sensor) == (2.5, 7.5)


class TestSeededEquipment:
    def test_seeded_sensors_have_known_equipment_type(self, db):
        sensors = db.query(Sensor).all()

        assert sensors

        for sensor in sensors:
            assert sensor.equipment_type in {
                equipment_type.value
                for equipment_type in EquipmentType
            }

    def test_seeded_sensors_respect_their_type_range(self, db):
        sensors = db.query(Sensor).all()

        for sensor in sensors:
            min_temp, max_temp = resolve_temp_range(sensor)

            assert min_temp < max_temp
            assert (
                min_temp,
                max_temp,
            ) == default_temp_range(sensor.equipment_type)

    def test_seed_covers_every_equipment_type(self, db):
        types = {
            sensor.equipment_type
            for sensor in db.query(Sensor).all()
        }

        assert types == {
            equipment_type.value
            for equipment_type in EquipmentType
        }

    def test_calibration_date_is_optional(self, db):
        calibrated = [
            sensor
            for sensor in db.query(Sensor).all()
            if sensor.calibrated_at is not None
        ]

        assert calibrated


class TestReadingSchema:
    @pytest.mark.parametrize(
        "temperature, humidity, door_open",
        [
            (5.0, 45.0, True),
            (-18.0, None, None),
        ],
    )
    def test_accepts_optional_cold_chain_fields(
        self, temperature, humidity, door_open
    ):
        payload = SensorReadingIn(
            sensor_id="SENSOR-001",
            temperature=temperature,
            humidity=humidity,
            door_open=door_open,
        )

        assert payload.temperature == temperature
        assert payload.humidity == humidity
        assert payload.door_open == door_open

    def test_optional_fields_default_to_none(self):
        payload = SensorReadingIn(
            sensor_id="SENSOR-001",
            temperature=5.0,
        )

        assert payload.humidity is None
        assert payload.door_open is None

    def test_industrial_variables_are_ignored(self):
        payload = SensorReadingIn(
            sensor_id="SENSOR-001",
            temperature=5.0,
            vibration=1.5,
            pressure=100.0,
        )

        assert not hasattr(payload, "vibration")
        assert not hasattr(payload, "pressure")
