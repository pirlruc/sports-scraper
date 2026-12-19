"""A finished race keeps its facts when its page announces the next edition."""

from datetime import date

from sqlalchemy.orm import Session

from sports_api.adapters import EventDraft
from sports_api.models import Event, EventSource
from sports_api.pipeline import upsert_event
from tests.test_pipeline import _draft

NEXT = date(2027, 6, 13)


def _announced(source: str = "atrp") -> EventDraft:
    """Return the page of the next edition, before it has rules or results."""
    draft = _draft(source)
    draft.start_date = NEXT
    draft.results_url = ""
    return draft


def _finished(session: Session, status: str = "completed") -> Event:
    """Store a race that is over, with its documents."""
    draft = _draft("atrp")
    draft.regulamento_url = "https://example.test/2026.pdf"
    event = upsert_event(session, draft)
    event.status = status
    session.commit()
    return event


def test_the_next_edition_is_a_new_event(session: Session) -> None:
    """The old row keeps its date and documents, and both share the series."""
    for status in ("completed", "cancelled"):
        session.query(Event).delete()
        old = _finished(session, status)
        new = upsert_event(session, _announced())
        session.commit()
        assert new.id != old.id
        assert (old.start_date, old.status) == (date(2026, 6, 14), status)
        assert old.results_url and old.regulamento_url
        assert (new.start_date, new.status, new.edition_year) == (NEXT, "upcoming", 2027)
        assert (new.results_url, new.regulamento_url) == ("", "")
        assert new.series_key == old.series_key


def test_the_source_follows_the_new_edition(session: Session) -> None:
    """A second read finds the new event, and another source joins it."""
    old = _finished(session)
    upsert_event(session, _draft("lap2go"))
    new = upsert_event(session, _announced())
    assert upsert_event(session, _announced()).id == new.id
    assert upsert_event(session, _announced("lap2go")).id == new.id
    assert session.query(Event).count() == 2
    links = session.query(EventSource).filter_by(event_id=old.id).all()
    assert sorted(link.source_id for link in links) == ["atrp", "lap2go"]
    assert new.source_count == 2


def test_a_postponed_race_stays_one_event(session: Session) -> None:
    """A race not run yet moves, also into the next year."""
    event = _finished(session, "upcoming")
    moved = upsert_event(session, _announced())
    assert (moved.id, moved.start_date) == (event.id, NEXT)


def test_a_corrected_date_after_the_race_stays_one_event(session: Session) -> None:
    """A few days are a correction, not another edition."""
    event = _finished(session)
    fixed = _draft("atrp")
    fixed.start_date = date(2026, 6, 21)
    assert upsert_event(session, fixed).id == event.id
