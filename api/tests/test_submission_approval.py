"""An approval takes the row, waits for the worker, and cannot create the race twice."""

import threading
import uuid
from datetime import date

import pytest
from rows import make_event
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from sports_api import submissions
from sports_api.config import Settings
from sports_api.db import make_engine, make_session_factory
from sports_api.models import Event, EventSubmission
from sports_api.present import ApiError
from sports_api.schedule import lock_key
from sports_api.submissions import approve_submission


def _pending(session: Session, name: str = "Trail da Lagoa Azul") -> uuid.UUID:
    """Store a pending submission and return its id."""
    row = EventSubmission(
        name=name,
        start_date=date(2027, 9, 20),
        event_type="trail",
        sub_discipline="trail",
        region="mainland",
        municipality="Sintra",
        status="pending",
    )
    session.add(row)
    session.commit()
    return row.id


def _code(session: Session, ident: uuid.UUID) -> str:
    """Return the code of a refused approval."""
    with pytest.raises(ApiError) as caught:
        approve_submission(session, ident, "")
    return caught.value.code


def test_a_second_operator_waits_for_the_first_and_is_refused(
    session: Session, settings: Settings
) -> None:
    """The row is locked, so the late approval sees the decision and not a pending row."""
    ident = _pending(session)
    factory = make_session_factory(make_engine(settings))
    answers: list[str] = []
    with factory() as first:
        first.execute(select(EventSubmission).where(EventSubmission.id == ident).with_for_update())

        def late() -> None:
            with factory() as second:
                answers.append(_code(second, ident))

        waiting = threading.Thread(target=late)
        waiting.start()
        threading.Event().wait(0.3)
        assert waiting.is_alive()
        first.execute(
            text("UPDATE event_submissions SET status = 'rejected' WHERE id = :id"), {"id": ident}
        )
        first.commit()
    waiting.join(timeout=10)
    assert answers == ["already_reviewed"]
    assert session.scalars(select(Event)).all() == []


def test_an_approval_waits_for_a_crawl(
    session: Session, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While the worker holds its lock the answer is 409 catalog_busy and nothing is stored."""
    monkeypatch.setattr("sports_api.worker_lock.WAIT", "50ms")
    ident = _pending(session)
    engine = make_engine(settings)
    with engine.connect() as held:
        held.execute(text("SELECT pg_advisory_lock(:key)"), {"key": lock_key("events")})
        assert _code(session, ident) == "catalog_busy"
    engine.dispose()
    assert session.scalars(select(Event)).all() == []
    assert session.get(EventSubmission, ident) is not None


def test_a_race_stored_in_between_is_a_conflict_not_a_server_error(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The unique index of the catalog is the last guard, and it answers 409."""
    ident = _pending(session)
    session.add(make_event("Trail da Lagoa Azul", date(2027, 9, 20), district="Lisboa"))
    session.commit()
    monkeypatch.setattr(submissions, "linked_event", lambda *_args: None)
    assert _code(session, ident) == "duplicate_event"
    row = session.get(EventSubmission, ident)
    assert row is not None and row.status == "pending"
