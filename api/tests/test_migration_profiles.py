"""The migration that counts the calls of the analysis apart."""

import os

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.db import make_engine

_READ = text("SELECT calls, prefill_calls FROM llm_usage")


def test_the_counts_of_a_day_survive_both_ways(session: Session, settings: Settings) -> None:
    """A downgrade gives the calls of the analysis back to the shared count."""
    session.execute(
        text(
            "INSERT INTO llm_usage (day, calls, prefill_calls, analysis_calls) "
            "VALUES ('2026-12-24', 5, 2, 3)"
        )
    )
    session.commit()
    session.close()
    os.environ["DATABASE_URL"] = settings.database_url
    config = Config("alembic.ini")
    engine = make_engine(settings)
    try:
        command.downgrade(config, "d6a2c8e41b97")
        with engine.connect() as link:
            assert tuple(link.execute(_READ).one()) == (8, 2)
        command.upgrade(config, "head")
        with engine.connect() as link:
            assert tuple(link.execute(_READ).one()) == (8, 2)
            assert link.scalar(text("SELECT analysis_calls FROM llm_usage")) == 0
    finally:
        command.upgrade(config, "head")
        engine.dispose()
