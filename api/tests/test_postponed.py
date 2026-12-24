"""A race marked as over opens again when its page moves it to a coming day."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session
from test_pipeline import _draft

from sports_api.adapters import EventDraft
from sports_api.models import Event
from sports_api.pipeline import upsert_event

TODAY = datetime.now(UTC).date()


def _on(day: date) -> EventDraft:
    """Return the page of a race on a day."""
    draft = _draft("atrp")
    draft.start_date = day
    return draft


def _over(session: Session, status: str = "completed") -> Event:
    """Store a race that was a week ago."""
    event = upsert_event(session, _on(TODAY - timedelta(days=7)))
    event.status = status
    session.commit()
    return event


def test_a_new_day_opens_the_race_again(session: Session) -> None:
    """The new day is less than half a year away, so it is the same race."""
    event = _over(session)
    moved = upsert_event(session, _on(TODAY + timedelta(days=30)))
    assert (moved.id, moved.status) == (event.id, "upcoming")


def test_a_correction_in_the_past_stays_over(session: Session) -> None:
    """The race still was."""
    _over(session)
    assert upsert_event(session, _on(TODAY - timedelta(days=1))).status == "completed"


def test_a_race_of_several_days_is_over_after_the_last(session: Session) -> None:
    """It began yesterday and ends today."""
    _over(session)
    draft = _on(TODAY - timedelta(days=1))
    draft.end_date = TODAY
    assert upsert_event(session, draft).status == "upcoming"


def test_a_cancelled_or_locked_race_stays(session: Session) -> None:
    """A new day does not undo a cancellation or what the operator decided."""
    event = _over(session, "cancelled")
    upsert_event(session, _on(TODAY + timedelta(days=30)))
    assert event.status == "cancelled"
    event.status, event.locked_fields = "completed", ["status"]
    session.commit()
    upsert_event(session, _on(TODAY + timedelta(days=31)))
    assert event.status == "completed"
