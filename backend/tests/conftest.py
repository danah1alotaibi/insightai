"""Tests run against a real PostgreSQL database, built by the real migrations."""

import os

import pytest

# Must be set before the app is imported. TEST_DATABASE_URL is wiped by the tests.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://insightai:insightai@localhost:5432/insightai_test",
)
os.environ["JWT_SECRET"] = "test-only-secret-that-is-long-enough-123456"
os.environ["COOKIE_SECURE"] = "false"
# Settings on the developer's machine or in CI must not change what the tests check.
os.environ["LOGIN_ATTEMPTS_PER_MINUTE"] = "10"
os.environ["LLM_BASE_URL"] = os.environ["LLM_MODEL"] = os.environ["LLM_API_KEY"] = ""

from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from alembic import command  # noqa: E402
from app.core.rate_limit import auth_limiter  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    if not engine.url.database.endswith("_test"):
        raise RuntimeError("Refusing to wipe a database whose name does not end in _test")
    config = Config("alembic.ini")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    command.check(config)  # fails if models and migrations have drifted apart


@pytest.fixture(autouse=True)
def clean_state():
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users, refresh_tokens, datasets CASCADE"))
    auth_limiter.reset()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session
