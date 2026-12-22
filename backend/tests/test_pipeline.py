import asyncio
from unittest.mock import AsyncMock

import pytest

from app.core.exceptions import (
    InactiveSensorError,
    SensorNotFoundError,
)
from app.models.sensor import Sensor
from app.services import alert_policy, pipeline


@pytest.fixture(autouse=True)
def _reset_alert_state():
    alert_policy._sensor_states.clear()

    yield

    alert_policy._sensor_states.clear()


@pytest.fixture
def patched_pipeline(monkeypatch, session_factory):
    monkeypatch.setattr(pipeline, "SessionLocal", session_factory)
    telegram_send = AsyncMock(return_value=False)
    broadcast = AsyncMock(return_value=None)
    monkeypatch.setattr(pipeline, "send_telegram_alert", telegram_send)
    monkeypatch.setattr(pipeline.manager, "broadcast", broadcast)
    return telegram_send, broadcast


def _run(coro):
    return asyncio.run(coro)


class TestProcessReadingErrors:
    def test_unknown_sensor_raises(self, db, patched_pipeline):
        payload = {
            "sensor_id": "NO-EXISTE",
            "temperature": 5.0,
            "humidity": 45.0,
        }

        with pytest.raises(SensorNotFoundError):
            _run(pipeline.process_reading(payload))

    def test_inactive_sensor_raises(self, db, patched_pipeline):
        sensor = db.get(Sensor, "SENSOR-001")
        sensor.is_active = False
        db.commit()

        payload = {
            "sensor_id": "SENSOR-001",
            "temperature": 5.0,
            "humidity": 45.0,
        }

        with pytest.raises(InactiveSensorError):
            _run(pipeline.process_reading(payload))


class TestProcessReadingSuccess:
    def test_normal_reading_is_persisted(self, db, patched_pipeline):
        _, broadcast = patched_pipeline

        record = _run(
            pipeline.process_reading(
                {
                    "sensor_id": "SENSOR-001",
                    "temperature": 5.0,
                    "humidity": 45.5,
                    "door_open": False,
                },
            )
        )

        assert record["sensor_id"] == "SENSOR-001"
        assert record["is_anomaly"] is False
        assert record["humidity"] == 45.5
        assert record["door_open"] is False
        assert isinstance(record["id"], int)

        broadcast.assert_awaited_once()

        sensor = db.get(Sensor, "SENSOR-001")
        assert sensor.last_seen_at is not None

    def test_optional_fields_default_to_none(self, db, patched_pipeline):
        record = _run(
            pipeline.process_reading(
                {
                    "sensor_id": "SENSOR-001",
                    "temperature": 5.0,
                },
            )
        )

        assert record["humidity"] is None
        assert record["door_open"] is None

    def test_out_of_range_temperature_is_anomaly(
        self, db, patched_pipeline
    ):
        record = _run(
            pipeline.process_reading(
                {
                    "sensor_id": "SENSOR-001",
                    "temperature": 12.0,
                },
            )
        )

        assert record["is_anomaly"] is True

    def test_single_anomaly_does_not_send_alert(
        self, db, patched_pipeline
    ):
        telegram_send, _ = patched_pipeline

        _run(
            pipeline.process_reading(
                {
                    "sensor_id": "SENSOR-001",
                    "temperature": 12.0,
                    "humidity": 55.0,
                },
            )
        )

        telegram_send.assert_not_awaited()

    def test_consecutive_anomalies_send_telegram_alert(
        self, db, patched_pipeline
    ):
        telegram_send, _ = patched_pipeline

        payload = {
            "sensor_id": "SENSOR-001",
            "temperature": 12.0,
            "humidity": 55.0,
        }

        for _ in range(alert_policy.REQUIRED_CONSECUTIVE_ANOMALIES):
            record = _run(
                pipeline.process_reading(
                    payload,
                )
            )

        assert record["is_anomaly"] is True
        telegram_send.assert_awaited_once()

    def test_normal_reading_resets_anomaly_counter(
        self, db, patched_pipeline
    ):
        telegram_send, _ = patched_pipeline

        payload = {
            "sensor_id": "SENSOR-001",
            "temperature": 12.0,
            "humidity": 55.0,
        }

        for _ in range(
            alert_policy.REQUIRED_CONSECUTIVE_ANOMALIES - 1
        ):
            _run(
                pipeline.process_reading(
                    payload,
                )
            )

        _run(
            pipeline.process_reading(
                {
                    "sensor_id": "SENSOR-001",
                    "temperature": 5.0,
                },
            )
        )

        _run(
            pipeline.process_reading(
                payload,
            )
        )

        telegram_send.assert_not_awaited()

    def test_reading_queryable_in_new_session(
        self, db, session_factory, patched_pipeline
    ):
        _run(
            pipeline.process_reading(
                {
                    "sensor_id": "SENSOR-001",
                    "temperature": 6.0,
                    "humidity": 44.0,
                },
            )
        )

        check_session = session_factory()
        try:
            from app.models.reading import Reading

            reading = (
                check_session.query(Reading)
                .filter(Reading.sensor_id == "SENSOR-001")
                .first()
            )
            assert reading is not None
            assert reading.temperature == 6.0
            assert reading.humidity == 44.0
        finally:
            check_session.close()
