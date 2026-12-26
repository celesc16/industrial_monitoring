"""Tests de las migraciones y del control de versión al arrancar."""

from datetime import datetime, timedelta

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect

from app.db import session
from app.db.base import Base
from app.db.seed import seed_sensors
from app.models.incident import Incident
from app.models.reading import Reading
from app.models.sensor import Sensor
from app.models.user import User
from tests.conftest import TEST_DATABASE_URL, alembic_config


@pytest.fixture()
def empty_url(tmp_path):
    return f"sqlite:///{tmp_path}/vacia.db"


@pytest.fixture()
def app_database(empty_url, monkeypatch):
    """La base vacía, usada como base de la aplicación."""
    engine = create_engine(empty_url)
    monkeypatch.setattr(session, "engine", engine)
    monkeypatch.setattr(
        session, "SessionLocal", session.sessionmaker(bind=engine)
    )

    yield engine

    engine.dispose()


def _tables(url: str) -> set[str]:
    engine = create_engine(url)

    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


class TestMigrations:
    def test_upgrade_creates_every_table(self, empty_url):
        command.upgrade(alembic_config(empty_url), "head")

        assert _tables(empty_url) == {
            *Base.metadata.tables,
            "alembic_version",
        }

    def test_models_match_migrations(self, empty_url):
        config = alembic_config(empty_url)
        command.upgrade(config, "head")

        # Falla si se cambió un modelo sin crear su migración.
        command.check(config)

    def test_downgrade_removes_every_table(self, empty_url):
        config = alembic_config(empty_url)
        command.upgrade(config, "head")
        command.downgrade(config, "base")

        assert _tables(empty_url) == {"alembic_version"}

    @pytest.mark.skipif(
        not TEST_DATABASE_URL, reason="Requiere TEST_DATABASE_URL"
    )
    def test_external_database_round_trip(self, engine):
        # Suelta las conexiones para que no bloqueen el borrado de tablas.
        engine.dispose()
        config = alembic_config(TEST_DATABASE_URL)

        command.check(config)
        command.downgrade(config, "base")
        command.upgrade(config, "head")

        assert set(Base.metadata.tables) <= _tables(TEST_DATABASE_URL)


class TestStartup:
    def test_init_db_rejects_database_without_migrations(self, app_database):
        with pytest.raises(RuntimeError, match="alembic upgrade head"):
            session.init_db()

        assert inspect(app_database).get_table_names() == []

    def test_init_db_skips_demo_users_by_default(
        self, app_database, empty_url, monkeypatch
    ):
        monkeypatch.setattr(session.settings, "seed_demo_users", False)
        command.upgrade(alembic_config(empty_url), "head")

        session.init_db()

        with session.SessionLocal() as db:
            assert db.query(Sensor).count() == 5
            assert db.query(User).count() == 0

    def test_init_db_loads_initial_data_once(
        self, app_database, empty_url, monkeypatch
    ):
        monkeypatch.setattr(session.settings, "seed_demo_users", True)
        command.upgrade(alembic_config(empty_url), "head")

        session.init_db()
        session.init_db()

        with session.SessionLocal() as db:
            assert db.query(Sensor).count() == 5
            assert db.query(User).count() == 2

    def test_init_db_builds_incidents_from_history(
        self, app_database, empty_url
    ):
        command.upgrade(alembic_config(empty_url), "head")

        with session.SessionLocal() as db:
            seed_sensors(db)
            db.add_all([
                Reading(
                    timestamp=datetime(2026, 12, 1) + timedelta(seconds=5 * i),
                    sensor_id="SENSOR-001",
                    temperature=temperature,
                    is_anomaly=temperature > 8,
                )
                for i, temperature in enumerate((5, 9, 9, 9, 5))
            ])
            db.commit()

        session.init_db()
        session.init_db()

        with session.SessionLocal() as db:
            assert db.query(Incident).count() == 1
            assert db.query(Reading).count() == 5
