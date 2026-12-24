"""The phases of a distance that the organizer withdrew count nowhere."""

from datetime import UTC, datetime, timedelta

from rows import make_distance, make_event
from sqlalchemy.orm import Session

from sports_api.enrollments import enrollment_pairs, list_enrollments
from sports_api.models import EnrollmentWindow, Event
from sports_api.queries import EventFilters, list_events
from sports_api.routes import event_detail

NOW = datetime.now(UTC)


def _race(session: Session, *, starts_in: int = -5) -> Event:
    """Store a race with one withdrawn distance, whose phase is open or opens soon."""
    event = make_event("Serra", (NOW + timedelta(days=60)).date(), kind="trail")
    session.add(event)
    session.flush()
    kept, gone = make_distance(event, 10, "short"), make_distance(event, 25, "long_trail")
    gone.is_active = False
    session.add_all([kept, gone])
    session.flush()
    opens = NOW + timedelta(days=starts_in)
    session.add(
        EnrollmentWindow(
            event_id=event.id,
            race_distance_id=gone.id,
            phase_name="Fase 1",
            opens_at=opens,
            closes_at=opens + timedelta(days=30),
            price_cents=1000,
        )
    )
    session.commit()
    return event


def _with_status(session: Session, status: str) -> int:
    """Count the races that a status filter finds."""
    found, _cursor = list_events(session, EventFilters(enrollment_status=status), NOW)
    return len(found)


def test_an_open_phase_does_not_open_the_race(session: Session) -> None:
    """The page, the filter, and the deadlines agree."""
    event = _race(session)
    detail = event_detail(str(event.id), session)
    assert (detail.enrollment_status, detail.enrollment_closes_at) == ("upcoming", None)
    assert detail.enrollment_windows == []
    assert (_with_status(session, "open"), _with_status(session, "upcoming")) == (0, 1)
    rows, _cursor, total = list_enrollments(session, EventFilters(), NOW, include_closed=True)
    assert (rows, total) == ([], 0)
    assert enrollment_pairs(session, EventFilters(), NOW, include_closed=True) == []


def test_a_coming_phase_does_not_open_soon(session: Session) -> None:
    """The same holds for a phase that has not begun."""
    _race(session, starts_in=2)
    assert (_with_status(session, "opening_soon"), _with_status(session, "upcoming")) == (0, 1)
