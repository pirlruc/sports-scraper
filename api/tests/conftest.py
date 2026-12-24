"""Database fixtures backed by the Compose Postgres service."""

import os
import time
from collections.abc import Iterator

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from hypothesis import settings as hypothesis_settings
from sqlalchemy import text
from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.db import make_engine, make_session_factory
from sports_api.ratelimit import reset_limits

# A fixed seed makes a failing example repeat on every run (PY-TEST-004).
hypothesis_settings.register_profile("ci", derandomize=True)

# Advisory lock of a test run. The worker uses 814001 and 814002.
_TEST_RUN_LOCK = 814900


def _database_url() -> str:
    """Use DATABASE_URL, or the first host that accepts the test database.

    GitHub Actions runs pytest inside a container. Compose publishes Postgres on
    the runner, which that container reaches as host.docker.internal.
    """
    configured = os.environ.get("DATABASE_URL")
    if configured:
        return configured
    for host in ("127.0.0.1", "host.docker.internal"):
        target = f"postgresql://sports:sports@{host}:54330/sports"
        try:
            with psycopg.connect(target, connect_timeout=2):
                return f"postgresql+psycopg://sports:sports@{host}:54330/sports"
        except psycopg.Error:
            continue
    return "postgresql+psycopg://sports:sports@127.0.0.1:54330/sports"


os.environ.setdefault("API_KEY", "test-api-key-0123456789ab")
os.environ.setdefault("DATABASE_URL", _database_url())


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Settings."""
    return Settings(
        database_url=os.environ["DATABASE_URL"],
        api_key=os.environ["API_KEY"],
        http_delay_seconds=0,
        cors_origins="http://127.0.0.1:5173",
        seed_demo=False,
    )


@pytest.fixture(scope="session", autouse=True)
def migrated(settings: Settings) -> Iterator[None]:  # pylint: disable=redefined-outer-name
    """Migrate the database, and keep it for this test run alone.

    mutmut runs one pytest per processor against the same database, so they take turns.
    """
    os.environ["DATABASE_URL"] = settings.database_url
    with psycopg.connect(settings.database_url.replace("+psycopg", ""), autocommit=True) as held:
        # Asked again and again: a waiting statement keeps a snapshot open, and CREATE INDEX
        # CONCURRENTLY of a migration waits for it, so both would wait until one fails.
        while held.execute("SELECT pg_try_advisory_lock(%s)", (_TEST_RUN_LOCK,)).fetchone() != (
            True,
        ):
            time.sleep(0.1)
        command.upgrade(Config("alembic.ini"), "head")
        yield


@pytest.fixture
def session(settings: Settings) -> Iterator[Session]:  # pylint: disable=redefined-outer-name
    """Session."""
    reset_limits()
    engine = make_engine(settings)
    factory = make_session_factory(engine)
    db = factory()
    db.execute(
        text(
            "TRUNCATE events, event_sources, race_distances, enrollment_windows, "
            "event_changes, event_submissions, "
            "scrape_runs, scrape_run_errors, http_cache, sync_jobs, job_ticks, "
            "search_examined, search_queries, llm_usage, event_aliases, merge_dismissals CASCADE",
        ),
    )
    db.commit()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()
