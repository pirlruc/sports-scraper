"""Replay the schema from an empty database through v2 and back."""

import os

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from sports_api.db import make_engine
from sports_api.settings import Settings


def test_upgrade_downgrade_and_upgrade(settings: Settings) -> None:
    """The v2 revision upgrades and downgrades on the test database."""
    os.environ["DATABASE_URL"] = settings.database_url
    config = Config("alembic.ini")
    engine = make_engine(settings)
    try:
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        names = {column["name"] for column in inspect(engine).get_columns("events")}
        assert "is_youth" in names
        command.downgrade(config, "base")
    finally:
        command.upgrade(config, "head")
        engine.dispose()
