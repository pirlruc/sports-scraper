"""Which races have a deadline, and what a row of the deadlines says."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.enrollments import enrollment_pairs, list_enrollments
from sports_api.models import EnrollmentWindow, RaceDistance
from sports_api.queries import EventFilters
from test_enrollments import _event, _window


def test_a_cancelled_race_has_no_deadline(session: Session) -> None:
    """Nobody can sign up for it. A request for cancelled races still lists it."""
    event = _event(session, "Anulada", "road")
    event.status = "cancelled"
    session.flush()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    _window(session, event, "Fase 1", now + timedelta(days=2))
    session.commit()
    assert enrollment_pairs(session, EventFilters(), now, include_closed=False) == []
    asked = EventFilters(enrollment_status="cancelled")
    assert len(enrollment_pairs(session, asked, now, include_closed=False)) == 1
    assert len(enrollment_pairs(session, EventFilters(), now, include_closed=True)) == 1


def test_a_row_shows_the_tidied_name(session: Session) -> None:
    """The deadlines name a distance as the page of the race does."""
    event = _event(session, "Serra", "trail")
    session.flush()
    distance = RaceDistance(
        event_id=event.id, name="TRAIL LONGO", distance_km=25, distance_bucket="long_trail"
    )
    distance.display_name = "Trail Longo"
    session.add(distance)
    session.flush()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    _window(session, event, "Fase 1", now + timedelta(days=2))
    session.flush()
    session.query(EnrollmentWindow).one().race_distance_id = distance.id
    session.commit()
    rows, _cursor, _total = list_enrollments(session, EventFilters(), now, include_closed=False)
    assert [row.distance_name for row in rows] == ["Trail Longo"]
