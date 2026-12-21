"""Enrollment deadlines follow the event filters and skip closed windows."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.enrollments import enrollment_pairs, list_enrollments
from sports_api.icsfeed import enrollment_ics
from sports_api.models import EnrollmentWindow, Event, RaceDistance
from sports_api.queries import EventFilters
from tests.rows import make_event


def _event(session: Session, name: str, kind: str) -> Event:
    """Event."""
    event = make_event(name, kind=kind)
    session.add(event)
    return event


def _window(session: Session, event: Event, name: str, closes: datetime) -> None:
    """Window."""
    session.add(
        EnrollmentWindow(
            event_id=event.id,
            phase_name=name,
            opens_at=closes - timedelta(days=10),
            closes_at=closes,
            price_cents=1000,
        ),
    )


def test_closed_windows_wait_for_an_explicit_request(session: Session) -> None:
    """A closed window is hidden until include_closed is set."""
    road = _event(session, "Estrada", "road")
    trail = _event(session, "Trilho", "trail")
    session.flush()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    _window(session, road, "Open", now + timedelta(days=2))
    _window(session, road, "Shut", now - timedelta(days=1))
    _window(session, trail, "Later", now + timedelta(days=9))
    session.commit()
    open_rows, _cursor, total = list_enrollments(session, EventFilters(), now, include_closed=False)
    assert [row.phase_name for row in open_rows] == ["Open", "Later"]
    assert total == 2
    trails, _next, trail_total = list_enrollments(
        session, EventFilters(event_type=("trail",)), now, include_closed=False
    )
    assert [(row.name, row.event_type) for row in trails] == [("Trilho", "trail")]
    assert trail_total == 1
    everything, _tail, full = list_enrollments(session, EventFilters(), now, include_closed=True)
    assert [row.phase_name for row in everything] == ["Shut", "Open", "Later"]
    assert full == 3


def test_a_row_names_the_race_and_the_distance(session: Session) -> None:
    """A race repeats its phases per distance, so a row says which one it is."""
    event = _event(session, "Serra", "trail")
    session.flush()
    distance = RaceDistance(
        event_id=event.id, name="Longo", distance_km=25, distance_bucket="long_trail"
    )
    session.add(distance)
    session.flush()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    _window(session, event, "Fase 1", now + timedelta(days=2))
    _window(session, event, "Fase 2", now + timedelta(days=3))
    session.flush()
    session.query(EnrollmentWindow).filter_by(
        phase_name="Fase 1"
    ).one().race_distance_id = distance.id
    session.commit()
    rows, _cursor, _total = list_enrollments(session, EventFilters(), now, include_closed=False)
    assert [row.distance_name for row in rows] == ["Longo", ""]
    assert {(row.slug, row.start_date) for row in rows} == {
        (event.slug, event.start_date.isoformat())
    }
    feed = enrollment_ics(enrollment_pairs(session, EventFilters(), now, include_closed=False))
    assert "Serra: Fase 1 fecha" in feed.decode()


def test_enrollment_pages_follow_the_close_time(session: Session) -> None:
    """The cursor resumes after the last close time."""
    event = _event(session, "Pagina", "road")
    session.flush()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    _window(session, event, "First", now + timedelta(days=1))
    _window(session, event, "Second", now + timedelta(days=4))
    session.commit()
    first, cursor, total = list_enrollments(
        session, EventFilters(limit=1), now, include_closed=False
    )
    assert [row.phase_name for row in first] == ["First"]
    assert total == 2
    assert cursor
    second, nxt, _again = list_enrollments(
        session, EventFilters(limit=1, cursor=cursor), now, include_closed=False
    )
    assert [row.phase_name for row in second] == ["Second"]
    assert nxt is None
