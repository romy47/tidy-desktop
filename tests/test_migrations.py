from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"


def alembic_config(db_url: str) -> Config:
    config = Config(ALEMBIC_INI)
    config.set_main_option("sqlalchemy.url", db_url)
    return config


def test_migrations_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'test.db'}"
    config = alembic_config(db_url)

    command.upgrade(config, "head")
    assert "files" in inspect(create_engine(db_url)).get_table_names()

    command.downgrade(config, "base")
    assert "files" not in inspect(create_engine(db_url)).get_table_names()


def test_models_match_migrations(tmp_path: Path) -> None:
    """Fails if a model changed but nobody ran `make migration`."""
    config = alembic_config(f"sqlite:///{tmp_path / 'test.db'}")

    command.upgrade(config, "head")
    command.check(config)  # raises if autogenerate would produce a new migration


def test_watcher_migration_fills_in_existing_rows(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'test.db'}"
    config = alembic_config(db_url)
    command.upgrade(config, "d79390103507")  # files table before the watcher columns
    engine = create_engine(db_url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO files (path, hash, size, created_at)"
                " VALUES ('/Users/me/Desktop/Notes.TXT', :hash, 5, '2026-12-07 20:00:00')"
            ),
            {"hash": "0" * 64},
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT folder, file_type, status, attempts, last_error FROM files")
        ).one()
    assert tuple(row) == ("/Users/me/Desktop", "txt", "new", 0, None)
