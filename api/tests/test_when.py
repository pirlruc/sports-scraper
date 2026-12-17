"""Year, month, and weekend filters, plus the unpaged total."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.queries import EventFilters, count_events, list_events
from sports_api.schedule import next_weekend
from sports_api.textutil import normalize_name, slug_for


def _race(session: Session, name: str, day: date) -> Event:
    """Race."""
    event = Event(
        name=name,
        slug=slug_for(name, day.year, "Sintra"),
        normalized_name=normalize_name(name),
        search_text=normalize_name(name),
        event_type="road",
        sub_discipline="road",
        region="mainland",
        district="Lisboa",
        municipality="Sintra",
        start_date=day,
        edition_year=day.year,
        status="upcoming",
    )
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
