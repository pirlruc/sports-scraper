"""Distance filters match one race, not a different race for each bound."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from sports_api.models import Event, RaceDistance
from sports_api.queries import EventFilters, list_events
from sports_api.textutil import normalize_name, slug_for


def test_bounds_must_match_the_same_distance(session: Session) -> None:
    """A short race and a long race do not satisfy each other's bounds."""
    event = Event(
        name="Dupla",
        slug=slug_for("Dupla", 2026, "Sintra"),
        normalized_name=normalize_name("Dupla"),
        search_text=normalize_name("Dupla"),
        event_type="road",
        sub_discipline="road",
        region="mainland",
        district="Lisboa",
        municipality="Sintra",
        start_date=date(2026, 8, 1),
        edition_year=2026,
        status="upcoming",
    )
    session.add(event)
    session.flush()
    session.add(
        RaceDistance(
            event_id=event.id,
            name="Curto",
            normalized_name="curto",
            distance_km=5,
            distance_bucket="5k",
        ),
    )
    session.add(
        RaceDistance(
            event_id=event.id,
            name="Longo",
            normalized_name="longo",
            distance_km=42,
            distance_bucket="marathon",
        ),
    )
    session.commit()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    empty, _cursor = list_events(
        session, EventFilters(min_distance_km=40, max_distance_km=10), now
    )
    assert empty == []
    found, _next = list_events(
        session, EventFilters(min_distance_km=4, max_distance_km=12), now
    )
    assert [row.id for row in found] == [event.id]
