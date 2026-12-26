import os
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.seed import seed_sensors


ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"

# Sin esta variable los tests usan SQLite en memoria.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")


def alembic_config(database_url: str) -> Config:
    config = Config(ALEMBIC_INI)
    config.attributes["database_url"] = database_url

    return config


@pytest.fixture(scope="session")
def migrated_engine():
    """Base externa con el esquema creado solo por las migraciones."""
    # Los tests vacían las tablas: evita apuntar por error a una base real.
    if not (make_url(TEST_DATABASE_URL).database or "").endswith("_test"):
        pytest.exit("TEST_DATABASE_URL debe apuntar a una base '..._test'.")

    command.upgrade(alembic_config(TEST_DATABASE_URL), "head")
    engine = create_engine(TEST_DATABASE_URL)

    yield engine

    engine.dispose()


@pytest.fixture()
def engine(request):
    if TEST_DATABASE_URL:
        engine = request.getfixturevalue("migrated_engine")
        tables = ", ".join(Base.metadata.tables)

        with engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            connection.execute(
                text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE")
            )

        return engine

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    return engine


@pytest.fixture()
def session_factory(engine):
    factory = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    return factory


@pytest.fixture()
def db(session_factory) -> Iterator:
    session = session_factory()

    try:
        seed_sensors(session)
        yield session
    finally:
        session.rollback()
        session.close()


def _disable_external_side_effects(
    monkeypatch: pytest.MonkeyPatch,
    session_factory,
) -> None:
    from app.services import pipeline

    monkeypatch.setattr(pipeline, "SessionLocal", session_factory)
    monkeypatch.setattr(
        pipeline,
        "send_telegram_alert",
        AsyncMock(return_value=False),
    )
    monkeypatch.setattr(
        pipeline.manager,
        "broadcast",
        AsyncMock(return_value=None),
    )


@pytest.fixture()
def client(monkeypatch, db, session_factory):
    from fastapi.testclient import TestClient

    from app.db.session import get_db
    from app.main import create_app

    test_app = create_app()

    def override_get_db():
        yield db

    test_app.dependency_overrides[get_db] = override_get_db

    _disable_external_side_effects(monkeypatch, session_factory)

    return TestClient(test_app)


@pytest.fixture()
def auth(client, db):
    from app.db.seed import seed_users

    seed_users(db)

    def _auth(email: str = "admin@demo.com", password: str = "1234") -> dict:
        response = client.post(
            "/api/login",
            json={"email": email, "password": password},
        )
        assert response.status_code == 200, response.text
        return {
            "Authorization": (
                f"Bearer {response.json()['access_token']}"
            )
        }

    return _auth


@pytest.fixture()
def viewer_client(client, auth):
    """Cliente con sesión de operario."""
    client.headers.update(auth("operario@demo.com"))

    return client
