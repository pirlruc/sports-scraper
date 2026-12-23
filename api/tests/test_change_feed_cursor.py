"""Cursors, resume cursors, rollbacks, and the lock of the commit triggers."""

import base64
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from callapi import call, code_of
from readjson import read_model
from rows import make_event
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_api import _client

from sports_api.config import Settings
from sports_api.db import make_engine, make_session_factory
from sports_api.models import EventChange
from sports_api.pipeline_changes import now_utc
from sports_api.schedule import LOCK_KEYS
from sports_api.schemas import EventChangePageOut
from sqlkit import cell, rows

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


def test_a_cursor_of_the_first_release_still_continues(
    session: Session, settings: Settings
) -> None:
    """The old cursor, time and id, resumes after the rows it had passed."""
    first, _second = _two_events(session)
    session.add_all([_change(first, "date_changed") for _ in range(3)])
    session.commit()
    rows = list(session.scalars(select(EventChange).order_by(EventChange.feed_seq)))
    old = f"{rows[0].detected_at.isoformat()}|{rows[0].id}".encode()
    page = _read(settings, cursor=base64.urlsafe_b64encode(old).decode("ascii"))
    assert [item.id for item in page.items] == [str(row.id) for row in rows[1:]]
    nothing = base64.urlsafe_b64encode(f"1999-01-01T00:00:00+00:00|{uuid.uuid4()}".encode())
    assert len(_read(settings, cursor=nothing.decode("ascii")).items) == 3


def test_a_cursor_belongs_to_its_filters(session: Session, settings: Settings) -> None:
    """The fingerprint turns a cursor used with other filters into a 400."""
    first, second = _two_events(session)
    session.add_all([_change(first, "date_changed"), _change(first, "gpx_added")])
    session.commit()
    page = _read(settings, event_ids=str(first), limit=1)
    assert page.next_cursor is not None
    client = _client(settings)
    other = call(
        client, "GET", _FEED, params={"event_ids": str(second), "cursor": page.next_cursor}
    )
    assert other.status_code == 400
    assert code_of(other) == "bad_query"
    assert call(client, "GET", _FEED, params={"cursor": page.next_cursor}).status_code == 400
    same = call(client, "GET", _FEED, params={"event_ids": str(first), "cursor": page.next_cursor})
    assert same.status_code == 200
    garbage = call(client, "GET", _FEED, params={"cursor": "not-a-cursor"})
    assert garbage.status_code == 400


def test_resume_cursor_is_set_on_every_page(session: Session, settings: Settings) -> None:
    """Also an empty page: it holds the newest number that the reader could see."""
    first, second = _two_events(session)
    empty = _read(settings)
    assert empty.items == [] and empty.next_cursor is None and empty.resume_cursor
    session.add_all([_change(first, "date_changed"), _change(first, "gpx_added")])
    session.commit()
    page = _read(settings, limit=1)
    assert page.next_cursor == page.resume_cursor
    nothing = _read(settings, event_ids=str(second))
    assert nothing.items == [] and nothing.next_cursor is None and nothing.resume_cursor
    # The empty page holds the newest number, so the reader does not read the others again.
    session.add(_change(second, "status_changed"))
    session.commit()
    later = _read(settings, event_ids=str(second), cursor=nothing.resume_cursor)
    assert [item.change_type for item in later.items] == ["status_changed"]
    assert _read(settings, event_ids=str(second), cursor=later.resume_cursor).items == []


def test_a_rolled_back_savepoint_stamps_nothing(session: Session) -> None:
    """The trigger waits for the commit and does not see a row that was rolled back."""
    first, _second = _two_events(session)
    before = cell(session, "SELECT last_value FROM event_feed_seq")
    with session.begin_nested() as savepoint:
        session.add(_change(first, "date_changed"))
        session.flush()
        savepoint.rollback()
    session.commit()
    after = cell(session, "SELECT last_value FROM event_feed_seq")
    assert cell(session, "SELECT count(*) FROM event_changes") == 0
    # One number came from the default of the insert. A stamp would have used a second.
    assert isinstance(before, int) and after == before + 1


def test_the_triggers_take_the_registered_lock(session: Session) -> None:
    """The key in the functions is the one of LOCK_KEYS."""
    sources = rows(session, "SELECT prosrc FROM pg_proc WHERE proname LIKE 'event_feed_stamp_%'")
    assert len(sources) == 2
    for (source,) in sources:
        assert f"pg_advisory_xact_lock({LOCK_KEYS['event_feed']})" in str(source)
    assert LOCK_KEYS["event_feed"] not in {LOCK_KEYS["events"], LOCK_KEYS["refresh"]}


def test_a_stamp_is_final_at_commit(session: Session) -> None:
    """A new row gets a number above 2^32 and the time of its commit, not of its insert."""
    first, _second = _two_events(session)
    row = _change(first, "date_changed")
    row.detected_at = datetime(2020, 1, 1, tzinfo=UTC)
    session.add(row)
    session.commit()
    session.refresh(row)
    assert row.feed_seq >= 2**32
    assert row.detected_at.year == datetime.now(UTC).year
