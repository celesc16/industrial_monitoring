"""Acceso a la API, configuración de producción y conexión con el broker."""

import asyncio

import pytest
from fastapi.routing import APIRoute
from pydantic import ValidationError

from app.core.config import Settings
from app.create_user import create_user
from app.main import app
from app.models.user import Role
from app.services import mqtt_client

PUBLIC_PATHS = {"/api/login", "/api/v1/health"}

DATA_ROUTES = [
    (method, route.path)
    for route in app.routes
    if isinstance(route, APIRoute) and route.path not in PUBLIC_PATHS
    for method in sorted(route.methods)
]

PRODUCTION = {
    "environment": "production",
    "jwt_secret": "x" * 32,
    "cors_origins": ["https://ejemplo.com"],
    "seed_demo_users": False,
}


def _settings(**values) -> Settings:
    # Sin .env, para no depender de la máquina donde corren los tests.
    return Settings(_env_file=None, **values)


class TestDataRoutes:
    def test_routes_are_found(self):
        assert ("GET", "/api/v1/readings/export") in DATA_ROUTES
        assert len(DATA_ROUTES) >= 9

    @pytest.mark.parametrize(("method", "path"), DATA_ROUTES)
    def test_requires_session(self, client, method, path):
        url = path.replace("{sensor_id}", "SENSOR-001")

        assert client.request(method, url).status_code == 401


class TestProductionSettings:
    def test_valid_configuration(self):
        assert _settings(**PRODUCTION).environment == "production"

    @pytest.mark.parametrize(
        ("change", "variable"),
        [
            (
                {"jwt_secret": "cambiar-este-secreto-en-produccion"},
                "JWT_SECRET",
            ),
            (
                {"jwt_secret": "dev-secret-change-me-in-production"},
                "JWT_SECRET",
            ),
            ({"jwt_secret": "corta"}, "JWT_SECRET"),
            ({"cors_origins": ["*"]}, "CORS_ORIGINS"),
            ({"seed_demo_users": True}, "SEED_DEMO_USERS"),
        ],
    )
    def test_rejects_development_values(self, change, variable):
        with pytest.raises(ValidationError, match=variable):
            _settings(**{**PRODUCTION, **change})

    def test_error_does_not_show_secrets(self):
        with pytest.raises(ValidationError) as error:
            _settings(**{**PRODUCTION, "jwt_secret": "clave-corta-privada"})

        assert "clave-corta-privada" not in str(error.value)

    def test_development_accepts_example_values(self):
        _settings(
            environment="development", cors_origins=["*"], seed_demo_users=True
        )

    def test_ignores_docker_compose_variables(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text("POSTGRES_PASSWORD=algo\n")

        Settings(_env_file=env_file)


class TestCreateUser:
    def test_created_user_can_log_in(self, client, db):
        create_user(db, "persona@ejemplo.com", "una-clave-larga", Role.ADMIN)

        response = client.post(
            "/api/login",
            json={
                "email": "persona@ejemplo.com",
                "password": "una-clave-larga",
            },
        )

        assert response.status_code == 200
        assert response.json()["role"] == "ADMIN"

    @pytest.mark.parametrize(
        ("email", "password", "message"),
        [
            ("no-es-un-email", "una-clave-larga", "email"),
            ("persona@ejemplo.com", "corta", "contraseña"),
        ],
    )
    def test_rejects_invalid_data(self, db, email, password, message):
        with pytest.raises(ValueError, match=message):
            create_user(db, email, password, Role.VIEWER)

    def test_rejects_existing_email(self, db):
        create_user(db, "persona@ejemplo.com", "una-clave-larga", Role.ADMIN)

        with pytest.raises(ValueError, match="Ya existe"):
            create_user(
                db, "persona@ejemplo.com", "otra-clave-larga", Role.ADMIN
            )


class TestMqttCredentials:
    @pytest.fixture()
    def handler_for(self, monkeypatch):
        def _build(username, password):
            monkeypatch.setattr(
                mqtt_client.settings, "mqtt_username", username
            )
            monkeypatch.setattr(
                mqtt_client.settings, "mqtt_password", password
            )
            loop = asyncio.new_event_loop()
            loop.close()

            return mqtt_client.MQTTHandler(loop)

        return _build

    def test_uses_configured_credentials(self, handler_for):
        assert handler_for("sensor", "clave").client.username == "sensor"

    def test_connects_without_user_when_not_configured(self, handler_for):
        assert not handler_for("", "").client.username
