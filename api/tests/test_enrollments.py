"""Enrollment deadlines follow the event filters and skip closed windows."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.enrollments import list_enrollments
from sports_api.models import EnrollmentWindow, Event
from sports_api.queries import EventFilters
from sports_api.textutil import normalize_name, slug_for


def _event(session: Session, name: str, kind: str) -> Event:
    """Event."""
    folded = normalize_name(name)
    event = Event()
    event.name = name
    event.slug = slug_for(name, 2026, "Sintra")
    event.normalized_name = folded
    event.search_text = folded
    event.event_type = kind
    event.sub_discipline = kind
    event.region = "mainland"
    event.district = "Lisboa"
    event.municipality = "Sintra"
    event.start_date = date(2026, 8, 1)
    event.edition_year = 2026
    event.status = "upcoming"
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
    assert [row.name for row in trails] == ["Trilho"]
    assert trail_total == 1
    everything, _tail, full = list_enrollments(session, EventFilters(), now, include_closed=True)
    assert [row.phase_name for row in everything] == ["Shut", "Open", "Later"]
    assert full == 3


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
