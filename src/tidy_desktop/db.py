"""Database setup shared by every feature: engine, sessions and the model base class."""

import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///tidy-desktop.db")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(engine)


class Base(DeclarativeBase):
    """Parent class of every ORM model; its metadata is what Alembic compares against."""


def get_session() -> Iterator[Session]:
    """Open a session for one request and close it when the request is done."""
    with SessionLocal() as session:
        yield session
