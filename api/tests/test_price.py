"""Price ceiling, youth flag, and an external results link."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from sports_api.models import Event, RaceDistance
from sports_api.queries import EventFilters, list_events
from sports_api.textutil import normalize_name, slug_for


def _race(session: Session, name: str, *, cents: int | None, youth: bool, link: str) -> Event:
    """Race."""
    event = Event(
        name=name,
        slug=slug_for(name, 2026, "Sintra"),
        normalized_name=normalize_name(name),
        search_text=normalize_name(name),
        event_type="road",
        sub_discipline="road",
        region="mainland",
        district="Lisboa",
        municipality="Sintra",
        start_date=date(2026, 8, 1),
        edition_year=2026,
        status="upcoming",
        price_min_cents=cents,
        is_youth=youth,
        results_url=link,
    )
    session.add(event)
    return event


def test_price_youth_and_results_link(session: Session) -> None:
    """A price ceiling, the youth flag, and a results link each select one race."""
    _race(session, "Barato", cents=1500, youth=False, link="")
    _race(session, "Jovem", cents=5000, youth=True, link="https://example.test/results")
    session.commit()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    cheap, _cursor = list_events(session, EventFilters(price_max_eur=20), now)
    assert [row.name for row in cheap] == ["Barato"]
    youth, _next = list_events(session, EventFilters(youth=True), now)
    assert [row.name for row in youth] == ["Jovem"]
    linked, _tail = list_events(session, EventFilters(has_results_link=True), now)
    assert [row.name for row in linked] == ["Jovem"]


def test_a_distance_results_link_counts(session: Session) -> None:
    """A link stored on the distance counts when the event link is empty."""
    event = _race(session, "Distancia", cents=None, youth=False, link="")
    session.flush()
    session.add(
        RaceDistance(
            event_id=event.id,
            name="10 km",
            normalized_name="10 km",
            distance_km=10,
            distance_bucket="10k",
            results_url="https://example.test/d",
        ),
    )
    session.commit()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    rows, _cursor = list_events(session, EventFilters(has_results_link=True), now)
    assert [row.name for row in rows] == ["Distancia"]
