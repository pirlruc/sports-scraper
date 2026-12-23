"""The two migrations that stamp the change feed at commit."""

import os
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from alembic import command
from alembic.config import Config
from rows import make_event
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.db import make_engine

_BEFORE = "e8b3f1c07a52"
_STAMPS = "a3c7e9f1b254"
_NEW_INDEXES = {"ix_event_changes_feed_seq", "ix_event_changes_detected_id"}
_OLD_INDEX = "ix_event_changes_detected_event"
_INSERT_CHANGE = text(
    "INSERT INTO event_changes (id, event_id, change_type, detected_at) "
    "VALUES (:id, :event, 'date_changed', :at)"
)


@contextmanager
def _database(session: Session, settings: Settings) -> Iterator[tuple[Config, Engine, uuid.UUID]]:
    """Yield the Alembic config, an engine, and a stored event; bring the schema back to head."""
    event = make_event("Corrida")
    session.add(event)
    session.commit()
    ident = event.id
    session.close()
    os.environ["DATABASE_URL"] = settings.database_url
    config = Config("alembic.ini")
    engine = make_engine(settings)
    try:
        yield config, engine, ident
    finally:
        command.upgrade(config, "head")


def _seed(link: Connection, event: uuid.UUID, count: int) -> list[uuid.UUID]:
    """Store ``count`` changes, two to a month, ordered by time and then by id."""
    ids = sorted(uuid.uuid4() for _ in range(count))
    for index, ident in enumerate(ids):
        stamp = f"2026-0{1 + index // 2}-01T10:00:00+00"
        link.execute(_INSERT_CHANGE, {"id": ident, "event": event, "at": stamp})
    return ids


def _indexes(link: Connection) -> set[str]:
    """Return the index names of event_changes."""
    rows = link.execute(text("SELECT indexname FROM pg_indexes WHERE tablename = 'event_changes'"))
    return {str(row[0]) for row in rows}


def _nullable(link: Connection) -> str:
    """Return whether feed_seq accepts NULL."""
    query = text(
        "SELECT is_nullable FROM information_schema.columns "
        "WHERE table_name = 'event_changes' AND column_name = 'feed_seq'"
    )
    return str(link.scalar(query))


def test_old_rows_are_numbered_in_feed_order(session: Session, settings: Settings) -> None:
    """Rows from before the triggers get 1.. in time then id order, below 2^32."""
    with _database(session, settings) as (config, engine, event):
        command.downgrade(config, _BEFORE)
        with engine.begin() as link:
            ids = _seed(link, event, 5)
        command.upgrade(config, "head")
        with engine.connect() as link:
            numbered = link.execute(
                text("SELECT id, feed_seq FROM event_changes ORDER BY feed_seq")
            )
            rows = [(row[0], row[1]) for row in numbered]
            assert [row[0] for row in rows] == ids
            assert [row[1] for row in rows] == [1, 2, 3, 4, 5]
            assert _nullable(link) == "NO"
            assert _indexes(link) >= _NEW_INDEXES
            assert _OLD_INDEX not in _indexes(link)
            top = link.scalar(text("SELECT nextval('event_feed_seq')"))
            assert top is not None and top >= 2**32


def test_the_backfill_can_start_again(session: Session, settings: Settings) -> None:
    """A run that stopped half way numbers the rest after the numbers it gave."""
    with _database(session, settings) as (config, engine, event):
        command.downgrade(config, _BEFORE)
        with engine.begin() as link:
            ids = _seed(link, event, 4)
        command.upgrade(config, _STAMPS)
        with engine.begin() as link:
            link.execute(
                text("UPDATE event_changes SET feed_seq = 7 WHERE id = :id"), {"id": ids[0]}
            )
        command.upgrade(config, "head")
        with engine.connect() as link:
            rows = link.execute(text("SELECT id, feed_seq FROM event_changes ORDER BY feed_seq"))
            found = [(row[0], row[1]) for row in rows]
        assert found == [(ids[0], 7), (ids[1], 8), (ids[2], 9), (ids[3], 10)]


def test_down_and_up_again(session: Session, settings: Settings) -> None:
    """The downgrade leaves the old index and no trigger, and the upgrade is repeatable."""
    with _database(session, settings) as (config, engine, event):
        command.downgrade(config, _STAMPS)
        with engine.connect() as link:
            assert _nullable(link) == "YES"
            assert _OLD_INDEX in _indexes(link)
            assert not _NEW_INDEXES & _indexes(link)
        command.downgrade(config, _BEFORE)
        with engine.connect() as link:
            triggers = link.scalar(
                text("SELECT count(*) FROM pg_trigger WHERE tgname LIKE 'event_feed%'")
            )
            columns = link.scalar(
                text(
                    "SELECT count(*) FROM information_schema.columns WHERE column_name = 'feed_seq'"
                )
            )
            assert (triggers, columns) == (0, 0)
        command.upgrade(config, "head")
        with engine.connect() as link:
            assert _indexes(link) >= _NEW_INDEXES


def test_a_migration_gives_up_waiting_for_a_lock(session: Session, settings: Settings) -> None:
    """SQL-MIG-002: env.py sets lock_timeout, so a blocked ALTER fails and does not queue."""
    with _database(session, settings) as (config, engine, _event):
        command.downgrade(config, _BEFORE)
        holder = engine.connect()
        holder.execute(text("LOCK TABLE events IN ACCESS SHARE MODE"))
        # Without a limit the downgrade would wait until the holder lets go, and succeed.
        release = threading.Timer(9, holder.rollback)
        release.start()
        try:
            with pytest.raises(OperationalError, match="lock timeout"):
                command.downgrade(config, "d4a8e2c91f57")
        finally:
            release.cancel()
            holder.rollback()
            holder.close()
