"""Move the distances and enrollment phases of a duplicate event."""

import uuid
from collections.abc import Callable

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from sports_api.merging_facts import fill_distance, fill_window
from sports_api.models import EnrollmentWindow, RaceDistance


def merge_distances(
    session: Session, keep: uuid.UUID, gone: uuid.UUID
) -> list[tuple[uuid.UUID, uuid.UUID]]:
    """Complete the distances that both events have, and move the others.

    Args:
        session: Open database session.
        keep: Event that stays.
        gone: Event that goes.

    Returns:
        For each distance of the kept event, the one of the duplicate that it stands for.
        A moved distance is paired with itself.
    """
    kept = _distances(session, keep)
    rows = _distances(session, gone)
    # Equal names first. Two rows of one event cannot share a name.
    twins = _take_twins(kept, rows, _same_name)
    twins |= _take_twins(kept, [row for row in rows if row.id not in twins], _same_length)
    pairs: list[tuple[uuid.UUID, uuid.UUID]] = []
    for row in rows:
        twin = twins.get(row.id, row)
        if twin is row:
            row.event_id = keep
        else:
            fill_distance(twin, row)
        pairs.append((twin.id, row.id))
    session.flush()
    return pairs


def _take_twins(
    kept: list[RaceDistance],
    rows: list[RaceDistance],
    alike: Callable[[RaceDistance, RaceDistance], bool],
) -> dict[uuid.UUID, RaceDistance]:
    """Pair each row with one kept distance, and take that one off the list."""
    twins: dict[uuid.UUID, RaceDistance] = {}
    for row in rows:
        twin = next((item for item in kept if alike(item, row)), None)
        if twin is not None:
            kept.remove(twin)
            twins[row.id] = twin
    return twins


def _same_name(left: RaceDistance, right: RaceDistance) -> bool:
    """Return whether two distances have one name."""
    return left.normalized_name == right.normalized_name


def _distances(session: Session, event_id: uuid.UUID) -> list[RaceDistance]:
    """Load the distances of an event in a stable order."""
    stmt = select(RaceDistance).where(RaceDistance.event_id == event_id)
    return list(session.scalars(stmt.order_by(RaceDistance.distance_km, RaceDistance.id)))


def _same_length(left: RaceDistance, right: RaceDistance) -> bool:
    """Return whether two distances are one. A run and a walk of 10 km are not."""
    near = max(0.5, 0.05 * left.distance_km)
    same_kind = "" in (left.sub_discipline, right.sub_discipline) or (
        left.sub_discipline == right.sub_discipline
    )
    return same_kind and abs(left.distance_km - right.distance_km) <= near


def merge_windows(
    session: Session,
    event_id: uuid.UUID,
    distance_id: uuid.UUID | None,
    *of_duplicate: ColumnElement[bool],
) -> None:
    """Move the phases of one distance. A phase that the kept event has is completed.

    Args:
        session: Open database session.
        event_id: Event that stays.
        distance_id: Its distance. None for phases of the whole event.
        *of_duplicate: Selects the phases of the duplicate.
    """
    stored = session.scalars(
        select(EnrollmentWindow).where(
            EnrollmentWindow.event_id == event_id,
            EnrollmentWindow.race_distance_id.is_not_distinct_from(distance_id),
        )
    )
    phases = {row.phase_name: row for row in stored}
    for row in session.scalars(select(EnrollmentWindow).where(*of_duplicate)).all():
        twin = phases.get(row.phase_name)
        if twin is None:
            row.event_id, row.race_distance_id = event_id, distance_id
        elif twin is not row:
            fill_window(twin, row)
    session.flush()
