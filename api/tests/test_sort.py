"""Repeated filters and keyset sorts."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy.orm import Session

from sports_api.models import Event, RaceDistance
from sports_api.present import ApiError, _filters
from sports_api.queries import EventFilters, list_events
from sports_api.textutil import normalize_name, slug_for


def _race(
    session: Session,
    name: str,
    *,
    kind: str,
    district: str,
    day: date,
    cents: int | None,
) -> Event:
    """Race."""
    event = Event(
        name=name,
        slug=slug_for(name, day.year, district),
        normalized_name=normalize_name(name),
        search_text=normalize_name(name),
        event_type=kind,
        sub_discipline=kind,
        region="mainland",
        district=district,
        municipality=district,
        start_date=day,
        edition_year=day.year,
        status="upcoming",
        price_min_cents=cents,
    )
    session.add(event)
    return event


def _seed(session: Session) -> None:
    """Seed."""
    alfa = _race(session, "Alfa", kind="road", district="Lisboa", day=date(2026, 1, 10), cents=1000)
    bravo = _race(
        session, "Bravo", kind="trail", district="Porto", day=date(2026, 6, 1), cents=5000
    )
    _race(session, "Charlie", kind="road", district="Faro", day=date(2026, 3, 1), cents=None)
    session.flush()
    session.add(
        RaceDistance(
            event_id=alfa.id,
            name="10 km",
            normalized_name="10 km",
            distance_km=10,
            distance_bucket="10k",
        ),
    )
    session.add(
        RaceDistance(
            event_id=bravo.id,
            name="42 km",
            normalized_name="42 km",
            distance_km=42,
            distance_bucket="marathon",
        ),
    )
    session.commit()


def test_repeated_filters_keep_matches(session: Session) -> None:
    """Modality, district, and bucket accept more than one value."""
    _seed(session)
    now = datetime(2026, 1, 1, tzinfo=UTC)
    both, _cursor = list_events(session, EventFilters(event_type=("road", "trail")), now)
    assert [row.name for row in both] == ["Alfa", "Charlie", "Bravo"]
    north, _next = list_events(session, EventFilters(district=("Porto", "Faro")), now)
    assert [row.name for row in north] == ["Charlie", "Bravo"]
    ten, _tail = list_events(session, EventFilters(distance_bucket=("10k",)), now)
    assert [row.name for row in ten] == ["Alfa"]


def test_sorts_page_with_a_keyset_cursor(session: Session) -> None:
    """Each sort walks forward from the cursor of the previous row."""
    _seed(session)
    now = datetime(2026, 1, 1, tzinfo=UTC)
    assert _names(session, "name", now) == ["Alfa", "Bravo", "Charlie"]
    assert _names(session, "-date", now) == ["Bravo", "Charlie", "Alfa"]
    assert _names(session, "price", now) == ["Alfa", "Bravo", "Charlie"]
    assert _names(session, "distance_km", now) == ["Alfa", "Bravo", "Charlie"]


def test_a_sort_cursor_does_not_apply_to_another_sort(session: Session) -> None:
    """A price cursor is rejected when the page is ordered by date."""
    _seed(session)
    now = datetime(2026, 1, 1, tzinfo=UTC)
    _first, cursor = list_events(session, EventFilters(sort="price", limit=1), now)
    assert cursor
    with pytest.raises(ValueError):
        list_events(session, EventFilters(sort="date", cursor=cursor, limit=1), now)
    with pytest.raises(ValueError):
        list_events(session, EventFilters(sort="name", cursor=cursor, limit=1), now)
    with pytest.raises(ValueError):
        list_events(session, EventFilters(sort="nope"), now)


def test_a_single_value_still_selects_one_choice() -> None:
    """A lone string remains valid beside a repeated value."""
    filters = _filters(event_type="road", district=["Porto", "Faro"], distance_bucket="10k")
    assert filters.event_type == ("road",)
    assert filters.district == ("Porto", "Faro")
    assert filters.distance_bucket == ("10k",)


def test_unknown_sort_is_rejected() -> None:
    """An unknown sort is a parameter error."""
    with pytest.raises(ApiError) as caught:
        _filters(sort="popular")
    assert caught.value.status_code == 400
    assert caught.value.code == "bad_sort"


def _names(session: Session, sort: str, now: datetime) -> list[str]:
    """Names."""
    found: list[str] = []
    cursor = ""
    for _page in range(5):
        rows, nxt = list_events(session, EventFilters(sort=sort, cursor=cursor, limit=1), now)
        found.extend(row.name for row in rows)
        if nxt is None:
            break
        cursor = nxt
    return found
