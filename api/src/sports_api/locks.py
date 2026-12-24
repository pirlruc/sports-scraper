"""What an operator corrected stays, whatever a source or a model says later."""

import uuid
from collections.abc import Iterable

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from sports_api.event_snapshot import EventSnapshot, Row
from sports_api.models import EnrollmentWindow, Event, RaceDistance

# Columns that only make sense together have one lock.
_TOGETHER = {
    "name": ("name", "display_name", "normalized_name", "series_key"),
    "event_type": ("event_type", "sub_discipline"),
    "place": (
        "region",
        "district",
        "municipality",
        "latitude",
        "longitude",
        "coords_precision",
    ),
    "dates": ("start_date", "end_date", "edition_year"),
}
SINGLE_LOCKS = (
    "bib_pickup_info",
    "edition_number",
    "guia_do_atleta_url",
    "has_bag_drop",
    "has_chip_timing",
    "has_pacers",
    "has_showers",
    "has_shuttle",
    "includes_medal",
    "includes_post_race_meal",
    "includes_tshirt",
    "is_youth",
    "locality",
    "mandatory_gear_summary",
    "news_url",
    "official_url",
    "organizer_name",
    "refund_transfer_policy",
    "registration_url",
    "regulamento_url",
    "results_url",
    "start_place",
    "start_time",
    "status",
    "timing_provider",
)
LOCKS = {**_TOGETHER, **{name: (name,) for name in SINGLE_LOCKS}}
_LOCK_OF = {column: lock for lock, columns in LOCKS.items() for column in columns}
_IDENTITY = frozenset({"id", "event_id"})


def locks_of(columns: Iterable[str]) -> set[str]:
    """Return the locks that hold some columns.

    Args:
        columns: Columns of an event.

    Returns:
        The names of the locks.
    """
    return {_LOCK_OF[column] for column in columns}


def hold_locks(session: Session, event: Event, before: EventSnapshot) -> None:
    """Put back every locked value that a source or a model changed.

    Args:
        session: Open database session.
        event: Updated event.
        before: Its facts before the update.
    """
    for lock in event.locked_fields:
        for column in LOCKS.get(lock, ()):
            setattr(event, column, before.event[column])
    locked = session.scalars(
        select(RaceDistance).where(RaceDistance.event_id == event.id, RaceDistance.is_locked)
    ).all()
    for distance in locked:
        facts = before.distances.get(distance.id)
        if facts is not None:
            _restore(distance, facts)
            _hold_windows(session, distance.id, before)
    if locked:
        low, high = stored_span(session, event.id)
        if low is not None:
            event.price_min_cents, event.price_max_cents = low, high


def _restore(row: object, facts: Row) -> None:
    """Write the earlier values back."""
    for column, value in facts.items():
        if column not in _IDENTITY:
            setattr(row, column, value)


def _hold_windows(session: Session, distance_id: uuid.UUID, before: EventSnapshot) -> None:
    """Give a distance exactly the phases it had."""
    stmt = select(EnrollmentWindow).where(EnrollmentWindow.race_distance_id == distance_id)
    found = {row.id: row for row in session.scalars(stmt)}
    for ident, facts in before.windows.items():
        if facts["race_distance_id"] != distance_id:
            continue
        row = found.pop(ident, None)
        if row is None:
            row = EnrollmentWindow(id=ident, event_id=facts["event_id"])
            session.add(row)
        _restore(row, facts)
    for row in found.values():
        session.delete(row)


def stored_span(session: Session, event_id: uuid.UUID) -> tuple[int | None, int | None]:
    """Return the lowest and highest price of the stored phases.

    Args:
        session: Open database session.
        event_id: Event whose phases count, except those of a distance that is switched off.

    Returns:
        Both prices in cents. None twice when no phase is stored.
    """
    session.flush()
    stmt = (
        select(func.min(EnrollmentWindow.price_cents), func.max(EnrollmentWindow.price_cents))
        .outerjoin(RaceDistance, EnrollmentWindow.race_distance_id == RaceDistance.id)
        .where(
            EnrollmentWindow.event_id == event_id,
            or_(EnrollmentWindow.race_distance_id.is_(None), RaceDistance.is_active),
        )
    )
    low, high = session.execute(stmt).one()
    return low, high
