"""Year, month, and weekend filters, plus the unpaged total."""

from datetime import UTC, date, datetime

from rows import make_event
from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.queries import EventFilters, count_events, list_events
from sports_api.schedule import next_weekend


def _race(session: Session, name: str, day: date) -> Event:
    """Race."""
    event = make_event(name, day)
    session.add(event)
    return event


def test_next_weekend_from_a_thursday() -> None:
    """17 December 2026 is a Thursday, so the weekend is the 19th and 20th."""
    assert next_weekend(datetime(2026, 12, 17, 12, tzinfo=UTC)) == (
        date(2026, 12, 19),
        date(2026, 12, 20),
    )
    assert next_weekend(datetime(2026, 12, 20, 12, tzinfo=UTC)) == (
        date(2026, 12, 19),
        date(2026, 12, 20),
    )


def test_year_month_weekend_and_total(session: Session) -> None:
    """The page total ignores the cursor and the weekend is Saturday and Sunday."""
    _race(session, "Sabado", date(2026, 12, 19))
    _race(session, "Janeiro", date(2026, 1, 4))
    session.commit()
    now = datetime(2026, 12, 17, 12, tzinfo=UTC)
    weekend, _cursor = list_events(session, EventFilters(weekend=True), now)
    assert [row.name for row in weekend] == ["Sabado"]
    december, _next = list_events(session, EventFilters(year=2026, month=12), now)
    assert [row.name for row in december] == ["Sabado"]
    assert count_events(session, EventFilters(year=2026), now) == 2


def test_a_race_of_several_days_counts_until_its_last_day(session: Session) -> None:
    """On the second day the race is still on, so it stays in the list."""
    race = _race(session, "Ultra", date(2026, 12, 18))
    race.end_date = date(2026, 12, 20)
    session.commit()
    now = datetime(2026, 12, 19, 12, tzinfo=UTC)
    assert count_events(session, EventFilters(date_from=date(2026, 12, 20)), now) == 1
    assert count_events(session, EventFilters(date_from=date(2026, 12, 21)), now) == 0
    assert count_events(session, EventFilters(weekend=True), now) == 1
