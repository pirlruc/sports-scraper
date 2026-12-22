"""Nearest first, measured from the user's location or a town."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.present import _filters
from sports_api.queries import EventFilters, list_events
from tests.rows import make_event

NOW = datetime(2026, 1, 1, tzinfo=UTC)
LISBON = (38.72, -9.14)


def _race(session: Session, name: str, day: date, at: tuple[float, float] | None) -> Event:
    """Store a race at a place, or without one. The town is the first word of the name."""
    event = make_event(name, day)
    event.municipality = name.split()[0]
    event.latitude, event.longitude = at if at else (None, None)
    session.add(event)
    return event


def _seed(session: Session) -> None:
    """Two races in Porto on different days, one in Sintra, one in Faro, one nowhere."""
    _race(session, "Porto tarde", date(2026, 9, 1), (41.15, -8.61))
    _race(session, "Porto cedo", date(2026, 3, 1), (41.15, -8.61))
    _race(session, "Sintra", date(2026, 12, 1), (38.80, -9.38))
    _race(session, "Faro", date(2026, 2, 1), (37.02, -7.93))
    _race(session, "Sem sitio", date(2026, 1, 15), None)
    session.commit()


def _walk(session: Session, filters: EventFilters) -> list[str]:
    """Read every page, one race at a time."""
    found: list[str] = []
    cursor = ""
    for _page in range(8):
        page = EventFilters(**{**filters.__dict__, "cursor": cursor, "limit": 1})
        rows, cursor_next = list_events(session, page, NOW)
        found.extend(row.name for row in rows)
        if not cursor_next:
            break
        cursor = cursor_next
    return found


def test_the_nearest_race_comes_first_and_a_tie_goes_by_day(session: Session) -> None:
    """Equal distances keep date order, and races without a place come last."""
    _seed(session)
    near = EventFilters(sort="near", near_lat=LISBON[0], near_lon=LISBON[1])
    assert _walk(session, near) == ["Sintra", "Faro", "Porto cedo", "Porto tarde", "Sem sitio"]


def test_a_town_is_a_place_to_measure_from(session: Session) -> None:
    """The chosen municipality works like a location."""
    _seed(session)
    town = EventFilters(sort="near", municipality="Porto", radius_km=None)
    assert _walk(session, town) == ["Porto cedo", "Porto tarde"]


def test_without_a_place_nearest_first_is_date_order(session: Session) -> None:
    """There is nothing to measure from, so the days decide."""
    _seed(session)
    assert _walk(session, EventFilters(sort="near")) == [
        "Sem sitio",
        "Faro",
        "Porto cedo",
        "Porto tarde",
        "Sintra",
    ]


def test_a_near_cursor_needs_the_same_sort(session: Session) -> None:
    """A cursor of another sort is refused, and the sort is accepted by the route."""
    _seed(session)
    near = EventFilters(sort="near", near_lat=LISBON[0], near_lon=LISBON[1], limit=1)
    _rows, cursor = list_events(session, near, NOW)
    assert cursor
    with pytest.raises(ValueError):
        list_events(session, EventFilters(sort="price", cursor=cursor, limit=1), NOW)
    assert _filters(sort="near").sort == "near"
