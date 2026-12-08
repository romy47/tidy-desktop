from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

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
