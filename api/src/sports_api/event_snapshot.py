"""The published facts of an event at one moment."""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.models import EnrollmentWindow, Event, RaceDistance

# Bookkeeping. A change here is not news for a reader.
_PRIVATE = frozenset(
    {
        "updated_at",
        "last_seen_at",
        "search_text",
        "source_count",
        "extracted_by_model",
        "locked_fields",
        "is_locked",
    }
)
EVENT_COLUMNS = tuple(
    column.key for column in Event.__table__.columns if column.key not in _PRIVATE
)
DISTANCE_COLUMNS = tuple(
    column.key for column in RaceDistance.__table__.columns if column.key not in _PRIVATE
)
WINDOW_COLUMNS = tuple(column.key for column in EnrollmentWindow.__table__.columns)

type Row = dict[str, object]


@dataclass(frozen=True)
class EventSnapshot:
    """Published facts of an event at one moment."""

    event: Row
    distances: dict[uuid.UUID, Row]
    windows: dict[uuid.UUID, Row]


def snapshot_event(session: Session, event: Event) -> EventSnapshot:
    """Copy the published facts as the database has them.

    Args:
        session: Open database session.
        event: Stored event.

    Returns:
        The facts of the event, its distances, and its enrollment windows.
    """
    # Rows that this session read earlier can be older than an edit made since then.
    distances = session.scalars(
        select(RaceDistance).where(RaceDistance.event_id == event.id),
        execution_options={"populate_existing": True},
    )
    windows = session.scalars(
        select(EnrollmentWindow).where(EnrollmentWindow.event_id == event.id),
        execution_options={"populate_existing": True},
    )
    return EventSnapshot(
        event=_facts(event, EVENT_COLUMNS),
        distances={row.id: _facts(row, DISTANCE_COLUMNS) for row in distances},
        windows={row.id: _facts(row, WINDOW_COLUMNS) for row in windows},
    )


def _facts(row: object, columns: tuple[str, ...]) -> Row:
    """Copy columns. A list is stored as a tuple, so a later edit cannot reach it."""
    found: Row = {}
    for key in columns:
        value: object = getattr(row, key)
        found[key] = tuple(value) if isinstance(value, list) else value
    return found
