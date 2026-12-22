from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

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


# Columnas del modelo de IA que se quitó. Eran obligatorias, así que si
# siguen en la tabla no se puede guardar ninguna lectura.
REMOVED_READING_COLUMNS = ("prediction", "anomaly_score")


def drop_removed_columns() -> None:
    """Adapta una base creada antes de quitar el modelo de IA."""
    existing = {
        column["name"]
        for column in inspect(engine).get_columns("readings")
    }

    with engine.begin() as connection:
        for name in REMOVED_READING_COLUMNS:
            if name in existing:
                connection.execute(
                    text(f"ALTER TABLE readings DROP COLUMN {name}")
                )


def init_db() -> None:
    from app.db.base import Base

    from app.models import Incident, Reading, Sensor, User  # noqa: F401
    from app.db.seed import seed_sensors, seed_users
    from app.services.incident_service import backfill_incidents

    Base.metadata.create_all(bind=engine)
    drop_removed_columns()

    db = SessionLocal()

    try:
        seed_sensors(db)
        seed_users(db)
        backfill_incidents(db)
    finally:
        db.close()


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()