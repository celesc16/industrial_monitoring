"""Tests of the maintenance scheduling endpoint."""

from datetime import datetime, timedelta, timezone

from app.models.incident import Incident
from app.models.reading import Reading

SCHEDULE_URL = "/api/v1/maintenance/sensors/SENSOR-001/schedule"

EXPECTED_KEYS = {
    "sensor_id",
    "recommended_window_days",
    "minimum_window_days",
    "maximum_window_days",
    "expected_cost_per_day",
    "expected_unplanned_cost_per_day",
    "expected_planned_cost_per_day",
    "failure_probability_at_window",
    "weibull_shape",
    "weibull_scale_days",
    "parameters_estimated",
    "run_to_failure_cost_per_day",
    "avoided_cost_per_day",
    "config_used",
}


def _add_incident_history(db, sensor_id="SENSOR-001", count=6) -> None:
    """Un incidente de una hora cada 10 días, más una separación distinta."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add_all([
        Incident(
            sensor_id=sensor_id,
            started_at=now - timedelta(days=10 * index + index % 2),
            last_anomaly_at=now
            - timedelta(days=10 * index + index % 2, hours=-1),
            ended_at=now
            - timedelta(days=10 * index + index % 2, hours=-1),
            end_reason="recuperado",
            readings_count=60,
            peak_temperature=12.0,
            min_temp=2.0,
            max_temp=8.0,
            probable_cause="puerta_abierta",
        )
        for index in range(count)
    ])
    db.commit()


def _add_anomalous_readings(db, sensor_id="SENSOR-001", count=60) -> None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add_all([
        Reading(
            timestamp=now - timedelta(seconds=5 * index),
            sensor_id=sensor_id,
            temperature=12.0,
            is_anomaly=True,
        )
        for index in range(count)
    ])
    db.commit()


class TestComputeMaintenanceSchedule:
    def test_returns_schedule_with_default_config(self, client, auth):
        response = client.post(SCHEDULE_URL, headers=auth())

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == EXPECTED_KEYS
        assert body["sensor_id"] == "SENSOR-001"
        assert body["recommended_window_days"] > 0
        assert body["parameters_estimated"] is False

    def test_custom_body_config_is_echoed(self, client, auth):
        response = client.post(
            SCHEDULE_URL,
            json={
                "preventive_cost": 5_000.0,
                "failure_cost": 50_000.0,
            },
            headers=auth(),
        )

        assert response.status_code == 200
        config = response.json()["config_used"]
        assert config["preventive_cost"] == 5_000.0
        assert config["failure_cost"] == 50_000.0
        assert config["min_window_days"] > 0

    def test_incident_history_enables_estimation(self, client, db, auth):
        _add_incident_history(db)

        body = client.post(SCHEDULE_URL, headers=auth()).json()

        assert body["parameters_estimated"] is True
        assert body["weibull_shape"] > 0
        assert body["weibull_scale_days"] > 0
        assert (
            body["minimum_window_days"]
            <= body["recommended_window_days"]
            <= body["maximum_window_days"]
        )

    def test_window_reflects_days_between_incidents(
        self, client, db, auth
    ):
        _add_incident_history(db)

        body = client.post(SCHEDULE_URL, headers=auth()).json()

        assert 9.0 < body["weibull_scale_days"] < 12.0

    def test_consecutive_anomalies_are_not_separate_failures(
        self, client, db, auth
    ):
        _add_anomalous_readings(db)

        body = client.post(SCHEDULE_URL, headers=auth()).json()

        assert body["parameters_estimated"] is False

    def test_invalid_config_returns_422(self, client, auth):
        response = client.post(
            SCHEDULE_URL,
            json={
                "preventive_cost": 10_000.0,
                "failure_cost": 1_000.0,
            },
            headers=auth(),
        )

        assert response.status_code == 422

    def test_unknown_sensor_returns_404(self, client, auth):
        response = client.post(
            "/api/v1/maintenance/sensors/NO-EXISTE/schedule",
            headers=auth(),
        )

        assert response.status_code == 404
        assert "no está registrado" in response.json()["detail"]

    def test_requires_authentication(self, client):
        response = client.post(SCHEDULE_URL)

        assert response.status_code == 401

    def test_rejects_invalid_token(self, client):
        response = client.post(
            SCHEDULE_URL,
            headers={"Authorization": "Bearer token-invalido"},
        )

        assert response.status_code == 401
