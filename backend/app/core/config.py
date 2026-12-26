from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR.parent / ".env"

# Valores publicados en el repositorio: no protegen nada.
PUBLIC_JWT_SECRETS = {
    "dev-secret-change-me-in-production",
    "cambiar-este-secreto-en-produccion",
}
MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        protected_namespaces=("settings_",),
        # El .env también tiene variables que solo usa Docker Compose.
        extra="ignore",
        # Que un error de configuración no muestre claves en los registros.
        hide_input_in_errors=True,
    )

    environment: Literal["development", "production"] = "development"

    project_name: str = (
        "Sistema de Monitoreo Industrial "
        "y Detección de Anomalías"
    )

    api_v1_prefix: str = "/api/v1"

    cors_origins: list[str] = ["*"]

    app_time_zone: str = (
        "America/Argentina/Mendoza"
    )

    mqtt_broker: str = "localhost"
    mqtt_port: int = 1883
    mqtt_topic: str = "sensores/+/datos"
    mqtt_username: str = ""
    mqtt_password: str = ""

    sensor_offline_seconds: int = 10

    # Sin datos durante más tiempo que este, dos anomalías ya no se
    # consideran parte del mismo incidente.
    incident_max_gap_seconds: int = 1800

    database_url: str = (
        "sqlite:///./monitoreo.db"
    )

    readings_db_batch_size: int = Field(
        default=1000,
        ge=1,
    )

    readings_csv_batch_size: int = Field(
        default=1000,
        ge=1,
    )

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    jwt_secret: str = (
        "dev-secret-change-me-in-production"
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # Crea las cuentas demo, cuya contraseña es pública.
    seed_demo_users: bool = False

    @model_validator(mode="after")
    def check_production(self) -> "Settings":
        """En producción no se arranca con valores de desarrollo."""
        if self.environment != "production":
            return self

        problems = []

        if (
            self.jwt_secret in PUBLIC_JWT_SECRETS
            or len(self.jwt_secret) < MIN_JWT_SECRET_LENGTH
        ):
            problems.append(
                "JWT_SECRET debe ser propio y tener al menos "
                f"{MIN_JWT_SECRET_LENGTH} caracteres"
            )

        if "*" in self.cors_origins:
            problems.append("CORS_ORIGINS debe indicar los orígenes permitidos")

        if self.seed_demo_users:
            problems.append("SEED_DEMO_USERS debe estar en false")

        if problems:
            raise ValueError(
                "Configuración no válida para producción: "
                + "; ".join(problems)
                + "."
            )

        return self


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
