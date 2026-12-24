"""Which enrollment phases count: those of the whole event, and of a distance that is on offer."""

from sqlalchemy import exists
from sqlalchemy.sql.elements import ColumnElement

from sports_api.models import EnrollmentWindow, Event, RaceDistance


def is_offered() -> ColumnElement[bool]:
    """Return an SQL predicate for ``EnrollmentWindow`` rows that count.

    Returns:
        False for a phase of a distance that the organizer withdrew.
    """
    withdrawn = exists().where(
        RaceDistance.id == EnrollmentWindow.race_distance_id, RaceDistance.is_active.is_(False)
    )
    return ~withdrawn.correlate(EnrollmentWindow)


def offered(event: Event) -> list[EnrollmentWindow]:
    """Return the phases of an event that count.

    Args:
        event: Event with its distances and phases.

    Returns:
        The phases, without those of a distance that the organizer withdrew.
    """
    withdrawn = {row.id for row in event.distances if not row.is_active}
    return [row for row in event.windows if row.race_distance_id not in withdrawn]
