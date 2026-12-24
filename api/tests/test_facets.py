"""Facet counts follow the event-list filters."""

from datetime import UTC, date, datetime

from rows import make_distance, make_event
from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.queries import EventFilters
from sports_api.queries_facets import event_facets
from sports_api.schema_health import FacetCountOut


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
    event = make_event(name, day, kind=kind, district=district)
    if located:
        event.latitude, event.longitude = 38.7, -9.1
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
    session.add_all([make_distance(alfa, 10, "10k"), make_distance(bravo, 42, "marathon")])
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


def test_a_circuit_filters_the_races_and_is_counted(session: Session) -> None:
    """A race that counts for two circuits is in both counts and found by each name."""
    both = make_event("Alfa", date(2026, 1, 10))
    both.circuits = ["Best Trail Series", "Circuito de Trail da AA Lisboa"]
    one = make_event("Bravo", date(2026, 2, 10))
    one.circuits = ["Best Trail Series"]
    session.add_all([both, one, make_event("Charlie", date(2026, 3, 10))])
    session.commit()
    now = datetime(2026, 1, 1, tzinfo=UTC)
    every = event_facets(session, EventFilters(), now)
    assert every.total == 3
    assert _pairs(every.circuit) == [
        ("Best Trail Series", 2),
        ("Circuito de Trail da AA Lisboa", 1),
    ]
    chosen = event_facets(session, EventFilters(circuit="Circuito de Trail da AA Lisboa"), now)
    assert chosen.total == 1
    assert _pairs(chosen.circuit) == [
        ("Best Trail Series", 1),
        ("Circuito de Trail da AA Lisboa", 1),
    ]
