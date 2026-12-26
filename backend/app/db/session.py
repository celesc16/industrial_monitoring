from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import BASE_DIR, settings

MIGRATIONS_DIR = BASE_DIR.parent / "migrations"

connect_args = (
    {"check_same_thread": False}
    if settings.database_url.startswith("sqlite")
    else {}
)

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def check_migrations() -> None:
    """Corta el arranque si la base no tiene aplicada la última migración."""
    config = Config()
    config.set_main_option(
        "script_location", str(MIGRATIONS_DIR).replace("%", "%%")
    )
    expected = ScriptDirectory.from_config(config).get_current_head()

    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()

    if current != expected:
        raise RuntimeError(
            "La base de datos no está actualizada "
            f"(tiene {current or 'ninguna migración'}, se espera {expected}). "
            "Corré 'alembic upgrade head' antes de iniciar el backend."
        )


def init_db() -> None:
    from app.db.seed import (
        seed_sensors,
        seed_users,
        warn_existing_demo_users,
    )
    from app.services.incident_service import backfill_incidents

    check_migrations()

    db = SessionLocal()

    try:
        seed_sensors(db)

        if settings.seed_demo_users:
            seed_users(db)
        else:
            warn_existing_demo_users(db)

        backfill_incidents(db)
    finally:
        db.close()


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
