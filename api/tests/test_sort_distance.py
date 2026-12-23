"""The distance sort and its cursor."""

from datetime import UTC, date, datetime

from rows import make_distance, make_event
from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.queries import EventFilters, list_events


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
    event = make_event(name, day, kind=kind, district=district)
    event.price_min_cents = cents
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
    session.add_all([make_distance(alfa, 10, "10k"), make_distance(bravo, 42, "marathon")])
    session.commit()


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


def test_the_distance_cursor_holds_the_exact_length(session: Session) -> None:
    """Lengths that differ after the fourth decimal are still told apart across pages."""
    now = datetime(2026, 1, 1, tzinfo=UTC)
    for name, km in (("Um", 10.00006), ("Dois", 10.00007), ("Tres", 10.00008)):
        event = make_event(name, date(2026, 5, 1))
        session.add(event)
        session.flush()
        session.add(make_distance(event, 0, "10k"))
        session.flush()
        event.distances[0].distance_km = km
    session.commit()
    assert _names(session, "distance_km", now) == ["Um", "Dois", "Tres"]
