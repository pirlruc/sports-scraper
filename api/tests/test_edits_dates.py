"""An operator moves a race, or holds its status."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from sports_api.pipeline_status import mark_calendar
from tests.editkit import crawled, draft, edited


def test_a_new_first_day_keeps_the_length(session: Session) -> None:
    """A race of two days stays one of two days, and an own last day wins."""
    item = draft()
    item.end_date = date(2027, 5, 10)
    event = crawled(session, item)
    out = edited(session, event, {"facts": {"start_date": "2028-05-06"}})
    assert (out.facts.start_date, out.facts.end_date) == (date(2028, 5, 6), date(2028, 5, 7))
    session.refresh(event)
    assert event.edition_year == 2028
    out = edited(session, event, {"facts": {"end_date": None}})
    assert out.facts.end_date == date(2028, 5, 6)


def _noon(day: date) -> datetime:
    """Return the middle of a day."""
    return datetime(day.year, day.month, day.day, 12, tzinfo=UTC)


def test_a_locked_status_ends_on_race_day(session: Session) -> None:
    """Silence of the sources does not unconfirm it, and the day of the race completes it."""
    event = crawled(session)
    edited(session, event, {"facts": {"status": "upcoming"}})
    event.last_seen_at = None
    session.commit()
    before, after = _noon(date(2027, 4, 1)), _noon(date(2027, 5, 20))
    mark_calendar(session, before)
    session.refresh(event)
    assert event.status == "upcoming"
    mark_calendar(session, after)
    session.refresh(event)
    assert event.status == "completed"
