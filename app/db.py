"""Database connection settings, read from environment variables."""

import os

import psycopg
from psycopg.rows import dict_row


def connection_info() -> str:
    """Build a PostgreSQL connection string from environment variables.

    Defaults match docker-compose / .env.example for local development only.
    """
    return psycopg.conninfo.make_conninfo(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "wiremit"),
        user=os.getenv("DB_USER", "wiremit"),
        password=os.getenv("DB_PASSWORD", ""),
        connect_timeout=3,
    )


def get_connection():
    """FastAPI dependency: open one connection per request and always close it.

    `with psycopg.connect(...)` commits if the request finishes normally and
    rolls back if an error is raised, so a half-finished write is never saved.
    Rows come back as dicts, e.g. {"id": 1, "amount": Decimal("100.00"), ...}.
    """
    with psycopg.connect(connection_info(), row_factory=dict_row) as conn:
        yield conn
