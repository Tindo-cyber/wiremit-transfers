"""Shared test setup.

API tests run against a real PostgreSQL database (not mocks), because most of
the rules we care about (foreign keys, CHECK constraints, ordering) live there.

To protect your development data, tests use a separate database,
`wiremit_test` by default (override with TEST_DB_NAME). It is created if
missing, and rebuilt from schema.sql + seed.sql before every test, so each
test starts from the same known data.
"""

import os
from pathlib import Path

import psycopg
import pytest

os.environ["DB_NAME"] = os.getenv("TEST_DB_NAME", "wiremit_test")

from fastapi.testclient import TestClient  # noqa: E402

from app.db import connection_info  # noqa: E402
from app.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = (ROOT / "schema.sql").read_text()
SEED = (ROOT / "seed.sql").read_text()


def _ensure_test_database():
    test_db = os.environ["DB_NAME"]
    admin_info = psycopg.conninfo.make_conninfo(connection_info(), dbname="postgres")
    with psycopg.connect(admin_info, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (test_db,)).fetchone()
        if not exists:
            conn.execute(psycopg.sql.SQL("CREATE DATABASE {}").format(psycopg.sql.Identifier(test_db)))


@pytest.fixture(scope="session", autouse=True)
def _test_database():
    _ensure_test_database()


@pytest.fixture
def db():
    """Reset the test database to the seed data and hand back a connection."""
    with psycopg.connect(connection_info()) as conn:
        conn.execute(SCHEMA)
        conn.execute(SEED)
        conn.commit()
        yield conn


@pytest.fixture
def client(db):
    return TestClient(app)
