"""Series editions, source links, and selected calendar events."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.models_children import EventSource

_MAX_IDS = 200


def series_labels(session: Session, event: Event) -> list[str]:
    """Return other editions as ``year|slug``.

    Args:
        session: Open database session.
        event: The edition being shown.

    Returns:
        Labels for the other editions. A blank series key matches nothing.
    """
    if not event.series_key:
        return []
    rows = session.scalars(
        select(Event)
        .where(Event.series_key == event.series_key, Event.id != event.id)
        .order_by(Event.edition_year, Event.slug)
    ).all()
    return [f"{row.edition_year}|{row.slug}" for row in rows]


def source_labels(session: Session, event: Event) -> list[str]:
    """Return contributing sources as ``source_id|url``.

    Args:
        session: Open database session.
        event: The event whose sources are listed.

    Returns:
        One label per source, ordered by source id.
    """
    rows = session.scalars(
        select(EventSource)
        .where(EventSource.event_id == event.id)
        .order_by(EventSource.source_id, EventSource.external_id)
    ).all()
    return [f"{row.source_id}|{row.source_url}" for row in rows]


def ics_path(event: Event) -> str:
    """Return the calendar path for one event.

    Args:
        event: The event being shown.

    Returns:
        A path under the versioned API.
    """
    return f"/api/v1/events/{event.id}.ics"


def events_for_ids(session: Session, raw: str) -> list[Event]:
    """Load events for a comma-separated id list, in that order.

    Args:
        session: Open database session.
        raw: Comma-separated UUIDs.

    Returns:
        Events that still exist, in request order.

    Raises:
        ValueError: The list is empty, longer than 200, or not all UUIDs.
    """
    idents = _parse_ids(raw)
    found = {
        row.id: row for row in session.scalars(select(Event).where(Event.id.in_(idents))).all()
    }
    return [found[ident] for ident in idents if ident in found]


def _parse_ids(raw: str) -> list[uuid.UUID]:
    """Parse ids."""
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if not parts or len(parts) > _MAX_IDS:
        raise ValueError(len(parts))
    return [uuid.UUID(part) for part in parts]
