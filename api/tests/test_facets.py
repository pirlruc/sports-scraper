"""Facet counts follow the event-list filters."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from sports_api.models import Event, RaceDistance
from sports_api.queries import EventFilters
from sports_api.queries_facets import event_facets
from sports_api.schema_health import FacetCountOut
from sports_api.textutil import normalize_name, slug_for


def _race(
    session: Session,
    name: str,
    *,
    kind: str,
    district: str,
    day: date,
    located: bool,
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
        latitude=38.7 if located else None,
        longitude=-9.1 if located else None,
        start_date=day,
        edition_year=day.year,
        status="upcoming",
    )
    session.add(event)
    return event


def _seed(session: Session) -> None:
    """Seed."""
    alfa = _race(
        session, "Alfa", kind="road", district="Lisboa", day=date(2026, 1, 10), located=True
    )
    bravo = _race(
        session, "Bravo", kind="trail", district="Porto", day=date(2026, 6, 1), located=False
    )
    _race(session, "Charlie", kind="road", district="Faro", day=date(2026, 3, 1), located=False)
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


def test_facets_count_each_dimension(session: Session) -> None:
    """Each dimension counts events that match the list filters."""
    _seed(session)
    now = datetime(2026, 1, 1, tzinfo=UTC)
    facets = event_facets(session, EventFilters(), now)
    assert facets.total == 3
    assert facets.missing_coordinates == 2
    assert _pairs(facets.event_type) == [("road", 2), ("trail", 1)]
    assert _pairs(facets.district) == [("Faro", 1), ("Lisboa", 1), ("Porto", 1)]
    assert _pairs(facets.distance_bucket) == [("10k", 1), ("marathon", 1)]


def test_facets_follow_the_modality_filter(session: Session) -> None:
    """A modality filter narrows every count, including months and regions."""
    _seed(session)
    now = datetime(2026, 1, 1, tzinfo=UTC)
    facets = event_facets(session, EventFilters(), now)
    assert _pairs(facets.month) == [("1", 1), ("3", 1), ("6", 1)]
    assert _pairs(facets.region) == [("mainland", 3)]
    trail = event_facets(session, EventFilters(event_type=("trail",)), now)
    assert trail.total == 1
    assert _pairs(trail.event_type) == [("trail", 1)]
    assert _pairs(trail.distance_bucket) == [("marathon", 1)]


def _pairs(counts: list[FacetCountOut]) -> list[tuple[str, int]]:
    """Pairs."""
    return [(row.key, row.count) for row in counts]
