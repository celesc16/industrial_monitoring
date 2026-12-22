from datetime import datetime, timedelta

import pytest

from app.models.incident import Incident
from app.models.reading import Reading
from app.models.sensor import Sensor
from app.services import alert_policy, pipeline
from app.services.incident_service import (
    backfill_incidents,
    register_reading,
)

START = datetime(2026, 12, 1, 12, 0, 0)
SENSOR_ID = "SENSOR-001"  # rango de 2 a 8 °C


@pytest.fixture(autouse=True)
def _reset_alert_state():
    alert_policy._sensor_states.clear()
    yield
    alert_policy._sensor_states.clear()


def _reading(seconds, temperature, door_open=False, sensor_id=SENSOR_ID):
    return Reading(
        timestamp=START + timedelta(seconds=seconds),
        sensor_id=sensor_id,
        temperature=temperature,
        door_open=door_open,
        is_anomaly=not 2.0 <= temperature <= 8.0,
    )


def _live(db, readings):
    for reading in readings:
        db.add(reading)
        register_reading(db, db.get(Sensor, reading.sensor_id), reading)
    db.commit()


def _history(db, readings):
    for reading in readings:
        db.add(reading)
        db.flush()
    db.commit()
    backfill_incidents(db)


# Los incidentes tienen que salir iguales en vivo y desde el historial.
@pytest.fixture(params=[_live, _history], ids=["en_vivo", "historial"])
def feed(request, db):
    def _feed(*readings):
        request.param(db, readings)
        return db.query(Incident).order_by(Incident.id).all()

    return _feed


def _series(*temperatures, step=5, start=0, **kwargs):
    return [
        _reading(start + index * step, temperature, **kwargs)
        for index, temperature in enumerate(temperatures)
    ]


class TestGrouping:
    def test_consecutive_anomalies_are_one_incident(self, feed):
        [incident] = feed(*_series(5, 9, 11, 12, 10, 9, 7, 5))

        assert incident.started_at == START + timedelta(seconds=5)
        assert incident.ended_at == START + timedelta(seconds=30)
        assert incident.duration_seconds == 25
        assert incident.readings_count == 5
        assert incident.peak_temperature == 12
        assert incident.end_reason == "recuperado"

    def test_isolated_anomalies_are_not_an_incident(self, feed):
        assert feed(*_series(5, 9, 9, 5, 9, 5)) == []

    def test_incident_stays_open_until_recovery(self, feed):
        [incident] = feed(*_series(5, 9, 10, 11, 12))

        assert incident.ended_at is None
        assert incident.duration_seconds == 15

    def test_recovery_separates_incidents(self, feed):
        incidents = feed(*_series(9, 9, 9, 5, 9, 9, 9, 5))

        assert [item.readings_count for item in incidents] == [3, 3]

    def test_long_gap_ends_incident_at_last_reading(self, feed):
        first, second = feed(
            *_series(9, 9, 9),
            *_series(9, 9, 9, start=7200),
        )

        assert first.end_reason == "sin_datos"
        assert first.ended_at == START + timedelta(seconds=10)
        assert second.started_at == START + timedelta(seconds=7200)
        assert second.ended_at is None

    def test_long_gap_breaks_the_count(self, feed):
        assert feed(*_series(9, 9), *_series(9, 9, start=7200)) == []

    def test_sensors_do_not_mix(self, feed):
        assert feed(
            _reading(0, 9),
            _reading(1, 9, sensor_id="SENSOR-003"),
            _reading(2, 9),
            _reading(3, 9, sensor_id="SENSOR-003"),
        ) == []

    def test_peak_of_cold_incident_is_the_lowest(self, feed):
        [incident] = feed(*_series(5, 1, -2, 0))

        assert incident.peak_temperature == -2


class TestProbableCause:
    def test_door_open_before_the_rise(self, feed):
        [incident] = feed(
            *_series(5, 7, door_open=True),
            *_series(9, 10, 11, start=10),
        )

        assert incident.probable_cause == "puerta_abierta"

    def test_door_opened_long_before_is_ignored(self, feed):
        [incident] = feed(
            _reading(0, 5, door_open=True),
            *_series(*[5] * 80, start=5),
            *_series(9, 10, 11, start=405),
        )

        assert incident.probable_cause == "falla_equipo"

    def test_missing_data_before_the_rise(self, feed):
        [incident] = feed(
            _reading(0, 5),
            *_series(9, 10, 11, start=60),
        )

        assert incident.probable_cause == "corte_energia"

    def test_stale_door_state_does_not_hide_an_outage(self, feed):
        [incident] = feed(
            _reading(0, 5, door_open=True),
            *_series(9, 10, 11, start=20_000),
        )

        assert incident.probable_cause == "corte_energia"

    def test_too_cold(self, feed):
        [incident] = feed(*_series(5, 1, 1, 1))

        assert incident.probable_cause == "exceso_frio"

    def test_closed_door_points_to_equipment(self, feed):
        [incident] = feed(*_series(5, 9, 10, 11))

        assert incident.probable_cause == "falla_equipo"

    def test_without_door_data_is_undetermined(self, feed):
        [incident] = feed(*_series(5, 9, 10, 11, door_open=None))

        assert incident.probable_cause == "sin_determinar"


class TestBackfill:
    def test_runs_only_once(self, db):
        _history(db, _series(5, 9, 9, 9, 5))

        assert backfill_incidents(db) == 0
        assert db.query(Incident).count() == 1

    def test_live_readings_continue_an_open_incident(self, db):
        _history(db, _series(5, 9, 9, 9))
        _live(db, _series(9, 5, start=20))

        incident = db.query(Incident).one()
        assert incident.readings_count == 4
        assert incident.end_reason == "recuperado"


class TestPipelineAndApi:
    def _send(self, client, headers, temperature, times=1):
        for _ in range(times):
            response = client.post(
                "/api/v1/simulate",
                headers=headers,
                json={
                    "sensor_id": SENSOR_ID,
                    "temperature": temperature,
                    "door_open": True,
                },
            )
            assert response.status_code == 200, response.text

    def test_alert_and_incident_start_together(
        self, client, db, auth
    ):
        headers = auth()
        self._send(client, headers, 12.0, times=2)

        assert db.query(Incident).count() == 0
        pipeline.send_telegram_alert.assert_not_awaited()

        self._send(client, headers, 12.0)

        assert db.query(Incident).count() == 1
        pipeline.send_telegram_alert.assert_awaited_once()

    def test_long_gap_restarts_alert_count(self, client, db, auth):
        headers = auth()
        self._send(client, headers, 12.0, times=3)

        for reading in db.query(Reading):
            reading.timestamp -= timedelta(hours=2)
        incident = db.query(Incident).one()
        incident.started_at -= timedelta(hours=2)
        incident.last_anomaly_at -= timedelta(hours=2)
        db.get(Sensor, SENSOR_ID).last_seen_at -= timedelta(hours=2)
        db.commit()

        self._send(client, headers, 12.0, times=3)

        assert db.query(Incident).count() == 2
        assert pipeline.send_telegram_alert.await_count == 2

    def test_list_and_filters(self, client, auth):
        headers = auth("operario@demo.com")
        self._send(client, headers, 12.0, times=3)
        self._send(client, headers, 5.0)
        self._send(client, headers, 13.0, times=3)

        def get(**params):
            response = client.get(
                "/api/v1/incidents", headers=headers, params=params
            )
            assert response.status_code == 200, response.text
            return response.json()

        page = get()
        assert page["pagination"]["total_items"] == 2
        assert page["items"][0]["ended_at"] is None
        assert page["items"][0]["peak_temperature"] == 13.0
        assert page["items"][0]["sensor_name"] == "Heladera de vacunas"
        assert page["items"][0]["probable_cause"] == "puerta_abierta"

        assert get(is_open=True)["pagination"]["total_items"] == 1
        assert get(is_open=False)["pagination"]["total_items"] == 1
        assert get(sensor_id="SENSOR-003")["items"] == []
        assert get(page_size=1)["pagination"]["total_pages"] == 2

    def test_requires_authentication(self, client):
        assert client.get("/api/v1/incidents").status_code == 401

    def test_deactivating_sensor_closes_incident(
        self, client, db, auth
    ):
        headers = auth()
        self._send(client, headers, 12.0, times=3)

        response = client.patch(
            f"/api/v1/sensors/{SENSOR_ID}/status",
            headers=headers,
            json={"is_active": False},
        )
        assert response.status_code == 200

        db.expire_all()
        incident = db.query(Incident).one()
        assert incident.end_reason == "sensor_desactivado"
        assert incident.ended_at == incident.last_anomaly_at

        client.patch(
            f"/api/v1/sensors/{SENSOR_ID}/status",
            headers=headers,
            json={"is_active": True},
        )
        self._send(client, headers, 12.0)

        assert db.query(Incident).count() == 1


class TestExistingDatabase:
    def test_init_db_adds_table_and_history(self, tmp_path, monkeypatch):
        from sqlalchemy import create_engine, inspect
        from sqlalchemy.orm import sessionmaker

        from app.db import session as session_module
        from app.db.base import Base
        from app.db.seed import seed_sensors

        engine = create_engine(f"sqlite:///{tmp_path / 'previa.db'}")
        factory = sessionmaker(bind=engine, autoflush=False)

        # Base creada antes de que existieran los incidentes.
        Base.metadata.create_all(
            bind=engine,
            tables=[
                table
                for name, table in Base.metadata.tables.items()
                if name != "incidents"
            ],
        )
        with factory() as old:
            seed_sensors(old)
            old.add_all(_series(5, 9, 9, 9, 5))
            old.commit()

        assert not inspect(engine).has_table("incidents")

        monkeypatch.setattr(session_module, "engine", engine)
        monkeypatch.setattr(session_module, "SessionLocal", factory)
        session_module.init_db()
        session_module.init_db()

        with factory() as check:
            assert check.query(Incident).count() == 1
            assert check.query(Reading).count() == 5

    def test_init_db_drops_removed_model_columns(
        self, tmp_path, monkeypatch
    ):
        from sqlalchemy import create_engine, inspect, text
        from sqlalchemy.orm import sessionmaker

        from app.db import session as session_module

        engine = create_engine(f"sqlite:///{tmp_path / 'con_modelo.db'}")
        factory = sessionmaker(bind=engine, autoflush=False)
        monkeypatch.setattr(session_module, "engine", engine)
        monkeypatch.setattr(session_module, "SessionLocal", factory)

        with engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE readings ("
                "id INTEGER PRIMARY KEY, timestamp DATETIME NOT NULL, "
                "sensor_id VARCHAR(50) NOT NULL, temperature FLOAT NOT NULL, "
                "humidity FLOAT, door_open BOOLEAN, "
                "prediction INTEGER NOT NULL, is_anomaly BOOLEAN NOT NULL, "
                "anomaly_score FLOAT NOT NULL)"
            ))
            connection.execute(text(
                "INSERT INTO readings VALUES (1, "
                "'2026-12-01 12:00:00.000000', 'SENSOR-001', 5.5, 45, 0, "
                "1, 0, 0.2)"
            ))

        session_module.init_db()
        session_module.init_db()

        columns = {
            column["name"]
            for column in inspect(engine).get_columns("readings")
        }
        assert not columns & {"prediction", "anomaly_score"}

        with factory() as check:
            assert check.query(Reading).one().temperature == 5.5
            check.add(_reading(5, 6.0))
            check.commit()
            assert check.query(Reading).count() == 2
