"""Wrong edits are refused, and an edit and a crawl do not overwrite each other."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from sports_api.db import make_engine, make_session_factory
from sports_api.models import Event
from sports_api.present import ApiError
from sports_api.settings import Settings
from tests.editkit import DAY, crawled, draft, edited


def _refused(session: Session, event: Event, facts: dict[str, object]) -> str:
    """Return the code of a refused edit."""
    with pytest.raises(ApiError) as caught:
        edited(session, event, {"facts": facts})
    session.rollback()
    return caught.value.code


def test_wrong_values_are_refused(session: Session) -> None:
    """Nothing is stored when one value is wrong."""
    event = crawled(session)
    assert _refused(session, event, {"official_url": "ftp://x"}) == "bad_url"
    assert _refused(session, event, {"organizer_name": "a@b.pt"}) == "pii_rejected"
    assert _refused(session, event, {"end_date": "2027-01-01"}) == "bad_dates"
    assert _refused(session, event, {"name": "  a  "}) == "bad_name"
    session.refresh(event)
    assert (event.start_date, event.locked_fields) == (DAY, [])


def test_an_edit_cannot_make_a_second_copy(session: Session) -> None:
    """Two events cannot have one name, day, and town."""
    crawled(session)
    other = draft("Trail Diferente")
    other.external_id = "2"
    event = crawled(session, other)
    assert _refused(session, event, {"name": "Corrida Ficticia"}) == "duplicate_event"
    assert _refused(session, Event(id=uuid.uuid4()), {}) == "not_found"


def test_a_crawl_sees_an_edit_made_after_it_read_the_event(
    session: Session, settings: Settings
) -> None:
    """The worker holds events in memory. It must not write an old value over an edit."""
    event = crawled(session)
    engine = make_engine(settings)
    with make_session_factory(engine)() as worker:
        assert worker.get(Event, event.id) is not None
        edited(session, event, {"facts": {"name": "Corrigida"}})
        crawled(worker)
    engine.dispose()
    session.refresh(event)
    assert event.name == "Corrigida"


def test_an_edit_does_not_wait_for_a_long_write(session: Session, settings: Settings) -> None:
    """While a crawl writes the event, the operator is asked to try again."""
    event = crawled(session)
    engine = make_engine(settings)
    with engine.connect() as crawl:
        crawl.execute(text("SELECT id FROM events FOR UPDATE"))
        assert _refused(session, event, {"name": "Corrigida"}) == "event_busy"
        crawl.rollback()
    engine.dispose()
