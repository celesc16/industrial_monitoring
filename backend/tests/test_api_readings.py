from datetime import datetime, timedelta, timezone

from app.models.reading import Reading


def _add_readings(db) -> None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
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
            timestamp=now - timedelta(minutes=1),
            sensor_id="SENSOR-001",
            temperature=12.0,
            humidity=52.0,
            door_open=True,
            is_anomaly=True,
        ),
        Reading(
            timestamp=now - timedelta(minutes=2),
            sensor_id="SENSOR-002",
            temperature=10.0,
            humidity=60.0,
            door_open=False,
            is_anomaly=False,
        ),
    ])
    db.commit()


class TestGetReadings:
    def test_empty_db(self, viewer_client):
        response = viewer_client.get("/api/v1/readings")

        assert response.status_code == 200
        body = response.json()
        assert body["items"] == []
        assert body["pagination"]["total_items"] == 0
        assert body["pagination"]["total_pages"] == 0

    def test_returns_readings_sorted_desc(self, viewer_client, db):
        _add_readings(db)

        response = viewer_client.get("/api/v1/readings")

        assert response.status_code == 200
        body = response.json()
        assert body["pagination"]["total_items"] == 3
        timestamps = [item["timestamp"] for item in body["items"]]
        assert timestamps == sorted(timestamps, reverse=True)

    def test_filters_by_sensor(self, viewer_client, db):
        _add_readings(db)

        response = viewer_client.get(
            "/api/v1/readings", params={"sensor_id": "SENSOR-002"}
        )

        body = response.json()
        assert body["pagination"]["total_items"] == 1
        assert body["items"][0]["sensor_id"] == "SENSOR-002"

    def test_filters_by_anomaly(self, viewer_client, db):
        _add_readings(db)

        response = viewer_client.get(
            "/api/v1/readings", params={"is_anomaly": "true"}
        )

        body = response.json()
        assert body["pagination"]["total_items"] == 1
        assert body["items"][0]["is_anomaly"] is True

    def test_filters_by_date_range(self, viewer_client, db):
        _add_readings(db)
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        response = viewer_client.get(
            "/api/v1/readings",
            params={
                "date_from": (now - timedelta(minutes=1, seconds=30)).isoformat()
            },
        )

        body = response.json()
        assert body["pagination"]["total_items"] == 2

    def test_pages(self, viewer_client, db):
        _add_readings(db)

        response = viewer_client.get(
            "/api/v1/readings", params={"page": 2, "page_size": 2}
        )

        body = response.json()
        assert body["pagination"]["page"] == 2
        assert len(body["items"]) == 1

    def test_invalid_page_rejected(self, viewer_client):
        assert viewer_client.get(
            "/api/v1/readings", params={"page": 0}
        ).status_code == 422

    def test_invalid_page_size_rejected(self, viewer_client):
        assert viewer_client.get(
            "/api/v1/readings", params={"page_size": 1000}
        ).status_code == 422

    def test_reading_shape(self, viewer_client, db):
        _add_readings(db)

        item = viewer_client.get("/api/v1/readings").json()["items"][0]
        assert set(item.keys()) == {
            "id",
            "timestamp",
            "sensor_id",
            "temperature",
            "humidity",
            "door_open",
            "is_anomaly",
        }


class TestExportReadingsCsv:
    def test_returns_csv_with_attachment_header(self, viewer_client, db):
        _add_readings(db)

        response = viewer_client.get("/api/v1/readings/export")

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")
        assert "attachment" in response.headers["content-disposition"]
        assert response.headers["content-disposition"].startswith(
            'attachment; filename="lecturas_cadena_frio_'
        )

    def test_csv_contains_rows(self, viewer_client, db):
        _add_readings(db)

        content = viewer_client.get("/api/v1/readings/export").text

        assert "Fecha;Hora;Sensor" in content
        assert "Humedad (%)" in content
        assert "Puerta" in content
        assert "SENSOR-001" in content
        assert "SENSOR-002" in content

    def test_empty_export_has_only_header(self, viewer_client):
        content = viewer_client.get("/api/v1/readings/export").text

        lines = content.strip().splitlines()
        assert len(lines) == 1
        assert lines[0].startswith("\ufeffFecha;Hora;Sensor")
