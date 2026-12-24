"""Database fixtures backed by the Compose Postgres service."""

import os
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from hypothesis import settings as hypothesis_settings
from psycopg import sql
from sqlalchemy import make_url, text
from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.db import make_engine, make_session_factory
from sports_api.ratelimit import reset_limits

# A fixed seed makes a failing example repeat on every run (PY-TEST-004).
hypothesis_settings.register_profile("ci", derandomize=True)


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


@contextmanager
def _database_of_this_process() -> Iterator[None]:
    """Give a mutation run a database of its own.

    mutmut tests one mutant per processor at the same time, and every test empties the tables. A
    shared database would make them wait, and mutmut would count the wait as a timeout.
    """
    shared = os.environ["DATABASE_URL"]
    if "MUTANT_UNDER_TEST" not in os.environ:
        yield
        return
    url = make_url(shared)
    name = sql.Identifier(f"mutant_{os.getpid()}")
    server = url.set(drivername="postgresql", database="postgres")
    with psycopg.connect(server.render_as_string(hide_password=False), autocommit=True) as link:
        link.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(name))
        link.execute(sql.SQL("CREATE DATABASE {}").format(name))
        own = url.set(database=f"mutant_{os.getpid()}")
        os.environ["DATABASE_URL"] = own.render_as_string(hide_password=False)
        try:
            yield
        finally:
            os.environ["DATABASE_URL"] = shared
            link.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(name))


@pytest.fixture(scope="session")
def settings() -> Iterator[Settings]:
    """Settings."""
    with _database_of_this_process():
        yield Settings(
            database_url=os.environ["DATABASE_URL"],
            api_key=os.environ["API_KEY"],
            http_delay_seconds=0,
            cors_origins="http://127.0.0.1:5173",
            seed_demo=False,
        )


@pytest.fixture(scope="session", autouse=True)
def migrated(settings: Settings) -> None:  # pylint: disable=redefined-outer-name
    """Migrated."""
    os.environ["DATABASE_URL"] = settings.database_url
    command.upgrade(Config("alembic.ini"), "head")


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
            "search_examined, search_queries, llm_usage, llm_profiles, event_aliases, merge_dismissals CASCADE",
        ),
    )
    db.commit()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()
