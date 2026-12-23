"""The feed is stamped at commit, so a late commit is still delivered, once."""

import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from callapi import call, items_of
from readjson import read_model
from rows import make_event
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_api import _client

from sports_api.changes import list_event_changes
from sports_api.config import Settings
from sports_api.db import make_engine, make_session_factory
from sports_api.models import Event, EventChange
from sports_api.pipeline_changes import now_utc
from sports_api.schemas import EventChangePageOut

_FEED = "/api/v1/events/changes"


def _factory(settings: Settings) -> Callable[[], Session]:
    """Return a factory for sessions that commit on their own."""
    return make_session_factory(make_engine(settings))


def _two_events(session: Session) -> tuple[uuid.UUID, uuid.UUID]:
    """Store two events and return their ids."""
    first, second = make_event("Primeira"), make_event("Segunda", kind="trail")
    session.add_all([first, second])
    session.commit()
    return first.id, second.id


def _change(event_id: uuid.UUID, kind: str) -> EventChange:
    """Return a change the way the pipeline builds one: stamped by the application."""
    return EventChange(event_id=event_id, change_type=kind, detected_at=now_utc())


def _read(settings: Settings, **params: str | int | None) -> EventChangePageOut:
    """Read one page of the feed through the route."""
    return read_model(call(_client(settings), "GET", _FEED, params=params), EventChangePageOut)


def test_late_commit_is_delivered_after_the_one_a_reader_passed(
    session: Session, settings: Settings
) -> None:
    """A writes first and commits last. The cursor of B must not hide it."""
    first, second = _two_events(session)
    factory = _factory(settings)
    with factory() as writer_a, factory() as writer_b:
        writer_a.add(_change(first, "date_changed"))
        writer_a.flush()
        writer_b.add(_change(second, "status_changed"))
        writer_b.commit()
        page_b = _read(settings)
        assert [item.change_type for item in page_b.items] == ["status_changed"]
        assert page_b.resume_cursor is not None
        writer_a.commit()
    page_a = _read(settings, cursor=page_b.resume_cursor)
    assert [item.change_type for item in page_a.items] == ["date_changed"]
    # The stamp of A is the one of its commit, later than B although A wrote first.
    assert page_a.items[0].detected_at > page_b.items[0].detected_at


def test_updated_since_sees_a_row_that_commits_after_the_watermark(
    session: Session, settings: Settings
) -> None:
    """A reader that kept the newest updated_at it saw still finds the late commit."""
    first, second = _two_events(session)
    start = datetime.now(UTC)
    factory = _factory(settings)
    with factory() as writer_a, factory() as writer_b:
        writer_a.get_one(Event, first).updated_at = now_utc()
        writer_a.flush()
        writer_b.get_one(Event, second).updated_at = now_utc()
        writer_b.commit()
        client = _client(settings)
        seen = call(client, "GET", "/api/v1/events", params={"updated_since": start.isoformat()})
        assert [item["name"] for item in items_of(seen)] == ["Segunda"]
        watermark = session.scalar(select(Event.updated_at).where(Event.id == second))
        assert watermark is not None
        writer_a.commit()
    late = call(client, "GET", "/api/v1/events", params={"updated_since": watermark.isoformat()})
    assert {item["name"] for item in items_of(late)} == {"Primeira", "Segunda"}


def _write(
    factory: Callable[[], Session],
    seed: int,
    event_id: uuid.UUID,
    inserted: list[uuid.UUID],
    guard: threading.Lock,
) -> None:
    """Insert twelve changes, each held for a while before its commit."""
    for step in range(12):
        with factory() as writer:
            row = _change(event_id, "date_changed")
            writer.add(row)
            writer.flush()
            with guard:
                inserted.append(row.id)
            threading.Event().wait(((seed + 3) * (step + 5) % 11) / 1000)
            writer.commit()


def _drain(factory: Callable[[], Session], threads: list[threading.Thread]) -> list[str]:
    """Poll the feed with resume cursors until the writers are done and a page is empty."""
    delivered: list[str] = []
    cursor = ""
    for thread in threads:
        thread.start()
    while True:
        alive = any(thread.is_alive() for thread in threads)
        with factory() as reader:
            page = list_event_changes(reader, since=None, event_ids_raw="", limit=7, cursor=cursor)
        delivered.extend(item.id for item in page.items)
        cursor = page.resume_cursor
        if not alive and not page.items:
            break
    for thread in threads:
        thread.join()
    return delivered


def test_every_row_is_delivered_once_under_random_commits(
    session: Session, settings: Settings
) -> None:
    """Writers that commit in any order, and a reader that polls all the while."""
    first, second = _two_events(session)
    factory = _factory(settings)
    inserted: list[uuid.UUID] = []
    guard = threading.Lock()
    threads = [
        threading.Thread(
            target=_write, args=(factory, index, (first, second)[index % 2], inserted, guard)
        )
        for index in range(6)
    ]
    delivered = _drain(factory, threads)
    assert len(delivered) == len(set(delivered)) == len(inserted) == 72
    assert set(delivered) == {str(ident) for ident in inserted}
