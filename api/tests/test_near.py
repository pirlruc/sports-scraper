"""Events within a radius, and a municipality name used as that point."""

from datetime import UTC, date, datetime

from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.queries import EventFilters, list_events
from sports_api.schemas import EventPageOut
from sports_api.settings import Settings
from sports_api.textutil import normalize_name, slug_for
from tests.callapi import call
from tests.test_api import _client


def _placed(session: Session, name: str, municipality: str, lat: float, lon: float) -> Event:
    """Placed."""
    event = Event(
        name=name,
        slug=slug_for(name, 2026, municipality),
        normalized_name=normalize_name(name),
        search_text=normalize_name(name),
        event_type="road",
        sub_discipline="road",
        region="mainland",
        district="Lisboa",
        municipality=municipality,
        latitude=lat,
        longitude=lon,
        start_date=date(2026, 8, 1),
        edition_year=2026,
        status="upcoming",
    )
    session.add(event)
    return event


def test_radius_and_municipality_name(session: Session) -> None:
    """A 25 km circle keeps Sintra and drops Porto. The name matches Sintra."""
    _placed(session, "Perto", "Sintra", 38.82303, -9.35766)
    _placed(session, "Longe", "Porto", 41.1617, -8.62094)
    session.commit()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    nearby, _cursor = list_events(
        session,
        EventFilters(near_lat=38.82303, near_lon=-9.35766, radius_km=25),
        now,
    )
    assert [row.name for row in nearby] == ["Perto"]
    named, _next = list_events(session, EventFilters(municipality="sintra"), now)
    assert [row.name for row in named] == ["Perto"]


def test_bad_radius_is_rejected(settings: Settings) -> None:
    """A radius other than 25, 50, or 100 is a client error."""
    response = call(_client(settings), "GET", "/api/v1/events", params={"radius_km": 10})
    assert response.status_code == 400


def test_distance_from_the_same_point(session: Session, settings: Settings) -> None:
    """The page reports zero kilometres when the event sits on the search point."""
    _placed(session, "Perto", "Sintra", 38.82303, -9.35766)
    session.commit()
    response = call(
        _client(settings),
        "GET",
        "/api/v1/events",
        params={"near_lat": 38.82303, "near_lon": -9.35766, "radius_km": 25},
    )
    page = TypeAdapter(EventPageOut).validate_json(response.content)
    assert page.items[0].distance_from_km == 0.0
