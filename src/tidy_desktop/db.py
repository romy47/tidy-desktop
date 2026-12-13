"""Database setup shared by every feature: engine, sessions and the model base class."""

import os
import sqlite3
from collections.abc import Iterator
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///tidy-desktop.db")


def enable_sqlite_concurrency(engine: Engine) -> None:
    """Let the API and the watcher (separate processes) use the same SQLite file at once.

    WAL mode lets readers keep reading while someone writes. busy_timeout makes a writer wait up
    to 5 seconds for another writer to finish instead of failing with "database is locked".
    """

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_connection: Any, _record: Any) -> None:
        if isinstance(dbapi_connection, sqlite3.Connection):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()


engine = create_engine(DATABASE_URL)
enable_sqlite_concurrency(engine)
SessionLocal = sessionmaker(engine)


class Base(DeclarativeBase):
    """Parent class of every ORM model; its metadata is what Alembic compares against."""


def get_session() -> Iterator[Session]:
    """Open a session for one request and close it when the request is done."""
    with SessionLocal() as session:
        yield session
