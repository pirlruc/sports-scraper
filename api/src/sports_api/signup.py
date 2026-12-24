"""Whether a runner can sign up for an event, and until when."""

from datetime import datetime

from sports_api.models import Event
from sports_api.phases import offered
from sports_api.textutil import derive_enrollment_status, signup_deadline
from sports_api.vocab import EnrollmentCode


def signup_state(event: Event, now: datetime) -> tuple[EnrollmentCode, str | None]:
    """Return the enrollment status of an event and its deadline.

    Args:
        event: Event with its distances and phases.
        now: Current time.

    Returns:
        The status, and the last instant to sign up in ISO format when a source says it.
    """
    spots = [row.spots_remaining for row in event.distances if row.is_active]
    pairs = [(row.opens_at, row.closes_at) for row in offered(event)]
    status = derive_enrollment_status(event.status, pairs, spots, now)
    deadline = signup_deadline([closes for _opens, closes in pairs], status, now)
    return status, deadline.isoformat() if deadline else None
