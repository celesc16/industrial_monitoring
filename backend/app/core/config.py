from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        protected_namespaces=("settings_",),
    )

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


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()