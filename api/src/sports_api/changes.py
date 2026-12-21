"""Incremental event change feed and UUID batch parsing."""

import base64
import uuid
from datetime import datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from sports_api.aliases import current_ids
from sports_api.models import EventChange
from sports_api.schemas import EventChangeOut


def parse_uuid_list(raw: str, max_items: int = 200) -> tuple[uuid.UUID, ...]:
    """Parse a comma-separated UUID list, capping at ``max_items``.

    Args:
        raw: Comma-separated UUIDs. Empty returns ``()``.
        max_items: Maximum allowed UUIDs.

    Returns:
        Parsed UUID tuple.

    Raises:
        ValueError: More than ``max_items`` entries or a malformed UUID.
    """
    if not raw.strip():
        return ()
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if len(parts) > max_items:
        raise ValueError("too many ids")
    return tuple(uuid.UUID(part) for part in parts)


def _encode_change_cursor(detected_at: datetime, row_id: uuid.UUID) -> str:
    """Encode a keyset cursor for the change feed."""
    payload = f"{detected_at.isoformat()}|{row_id}".encode()
    return base64.urlsafe_b64encode(payload).decode("ascii")


def _decode_change_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    """Decode a keyset cursor for the change feed."""
    raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
    ts_str, id_str = raw.split("|", 1)
    return datetime.fromisoformat(ts_str), uuid.UUID(id_str)


def list_event_changes(
    session: Session,
    *,
    since: datetime | None,
    event_ids_raw: str,
    limit: int,
    cursor: str,
) -> tuple[list[EventChangeOut], str | None]:
    """Return a cursor page of event changes ordered oldest-first.

    Args:
        session: Open database session.
        since: Optional inclusive timestamp lower bound.
        event_ids_raw: Optional comma-separated event UUID filter.
        limit: Page size, capped at 200.
        cursor: Optional opaque pagination cursor.

    Returns:
        Matching change items and the next cursor when more rows exist.

    Raises:
        ValueError: Invalid ``event_ids`` or ``cursor``.
    """
    stmt = select(EventChange)
    if since is not None:
        stmt = stmt.where(EventChange.detected_at >= since)
    event_ids = parse_uuid_list(event_ids_raw)
    if event_ids:
        stmt = stmt.where(EventChange.event_id.in_(current_ids(session, event_ids)))
    if cursor:
        after_ts, after_id = _decode_change_cursor(cursor)
        stmt = stmt.where(
            or_(
                EventChange.detected_at > after_ts,
                and_(EventChange.detected_at == after_ts, EventChange.id > after_id),
            )
        )
    stmt = stmt.order_by(EventChange.detected_at.asc(), EventChange.id.asc()).limit(limit + 1)
    rows = list(session.scalars(stmt).all())
    next_cursor: str | None = None
    if len(rows) > limit:
        rows = rows[:limit]
        last = rows[-1]
        next_cursor = _encode_change_cursor(last.detected_at, last.id)
    return [_to_out(row) for row in rows], next_cursor


def _to_out(row: EventChange) -> EventChangeOut:
    """Convert an ``EventChange`` ORM row to its response schema."""
    return EventChangeOut(
        id=str(row.id),
        event_id=str(row.event_id),
        change_type=row.change_type,
        old_value=row.old_value,
        new_value=row.new_value,
        detected_at=row.detected_at.isoformat(),
    )
