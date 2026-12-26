from datetime import datetime, timedelta, timezone

from app.models.reading import Reading


def _add_readings(db) -> None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    old = now - timedelta(hours=50)
    db.add_all([
        Reading(
            timestamp=now,
            sensor_id="SENSOR-001",
            temperature=5.0,
            humidity=45.0,
            door_open=False,
            is_anomaly=False,
        ),
        Reading(
            timestamp=now - timedelta(hours=1),
            sensor_id="SENSOR-001",
            temperature=12.0,
            humidity=52.0,
            door_open=True,
            is_anomaly=True,
        ),
        Reading(
            timestamp=old,
            sensor_id="SENSOR-002",
            temperature=18.0,
            humidity=61.0,
            door_open=False,
            is_anomaly=True,
        ),
    ])
    db.commit()


class TestStats:
    def test_empty_db(self, viewer_client):
        response = viewer_client.get("/api/v1/stats")

        assert response.status_code == 200
        body = response.json()
        assert body["total_readings"] == 0
        assert body["total_anomalies"] == 0
        assert body["anomalies_last_24h"] == 0
        assert body["latest_reading"] is None

    def test_counts(self, viewer_client, db):
        _add_readings(db)

        response = viewer_client.get("/api/v1/stats")

        assert response.status_code == 200
        body = response.json()
        assert body["total_readings"] == 3
        assert body["total_anomalies"] == 2
        assert body["anomalies_last_24h"] == 1
        assert body["latest_reading"]["sensor_id"] == "SENSOR-001"
        assert body["latest_reading"]["is_anomaly"] is False

    def test_filtered_by_sensor(self, viewer_client, db):
        _add_readings(db)

        response = viewer_client.get(
            "/api/v1/stats", params={"sensor_id": "SENSOR-002"}
        )

        assert response.status_code == 200
        body = response.json()
        assert body["total_readings"] == 1
        assert body["total_anomalies"] == 1
        assert body["anomalies_last_24h"] == 0
