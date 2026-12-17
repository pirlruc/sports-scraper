"""List card fields on the event summary."""

from datetime import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.models import Event, RaceDistance
from sports_api.schemas import EventDetailOut, EventPageOut
from sports_api.settings import Settings
from tests.callapi import call
from tests.readjson import read_model
from tests.test_api import _client, _event


def _card(session: Session) -> Event:
    """Fill the list-card columns on the shared fixture."""
    event = _event(session)
    event.start_time = time(9, 30)
    event.price_min_cents = 1500
    event.price_max_cents = 3200
    event.registration_url = "https://example.invalid/join"
    event.official_url = "https://example.invalid/site"
    event.poster_image_url = "https://example.invalid/poster.jpg"
    distance = session.scalars(select(RaceDistance).where(RaceDistance.event_id == event.id)).one()
    distance.sub_discipline = "trail"
    distance.results_url = "https://example.invalid/distance"
    session.commit()
    return event


def test_list_card_fields(session: Session, settings: Settings) -> None:
    """List rows expose the stored time, prices, and links."""
    _card(session)
    row = read_model(call(_client(settings), "GET", "/api/v1/events"), EventPageOut).items[0]
    assert row.start_time == "09:30"
    assert row.price_min_eur == "15.00"
    assert row.price_max_eur == "32.00"
    assert row.registration_url == "https://example.invalid/join"
    assert row.official_url == "https://example.invalid/site"
    assert row.poster_image_url == "https://example.invalid/poster.jpg"


def test_list_card_distances(session: Session, settings: Settings) -> None:
    """Distance rows and the detail copy carry the same card fields."""
    event = _card(session)
    client = _client(settings)
    row = read_model(call(client, "GET", "/api/v1/events"), EventPageOut).items[0]
    assert row.distances is not None
    assert row.distances[0].sub_discipline == "trail"
    assert row.distances[0].results_url == "https://example.invalid/distance"
    detail = read_model(call(client, "GET", f"/api/v1/events/{event.slug}"), EventDetailOut)
    assert detail.start_time == "09:30"
    assert detail.registration_url == "https://example.invalid/join"
