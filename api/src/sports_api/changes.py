"""Incremental event change feed and UUID batch parsing."""

import base64
import hashlib
import uuid
from datetime import datetime
from typing import NamedTuple

from sqlalchemy import func, select, tuple_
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


class ChangePage(NamedTuple):
    """One page of the feed with the two cursors."""

    items: list[EventChangeOut]
    next_cursor: str | None
    resume_cursor: str


_V2 = "v2"


def _fingerprint(since: datetime | None, event_ids: tuple[uuid.UUID, ...]) -> str:
    """Return eight hex digits that name the filters of a cursor."""
    canonical = (since.isoformat() if since else "") + "|" + ",".join(sorted(map(str, event_ids)))
    return hashlib.sha256(canonical.encode()).hexdigest()[:8]


def _encode_change_cursor(feed_seq: int, fingerprint: str) -> str:
    """Encode the position in the feed together with the filters it belongs to."""
    payload = f"{_V2}|{feed_seq}|{fingerprint}".encode()
    return base64.urlsafe_b64encode(payload).decode("ascii")


def _decode_change_cursor(session: Session, cursor: str, fingerprint: str) -> int:
    """Return the feed_seq after which to read.

    A cursor of the first release, ``<iso time>|<uuid>``, still works for one release. It
    resumes after the newest row that the old order put at or before it, so a row can come
    twice and none is lost. The consumer drops a repeat by id.

    Args:
        session: Open database session.
        cursor: The cursor of the caller.
        fingerprint: Fingerprint of the filters of this request.

    Returns:
        The feed_seq after which to read.

    Raises:
        ValueError: The cursor is not valid or was issued for other filters.
    """
    raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
    if raw.startswith(f"{_V2}|"):
        _, seq, found = raw.split("|")
        if found != fingerprint:
            raise ValueError("cursor belongs to other filters")
        return int(seq)
    ts_str, id_str = raw.split("|", 1)
    point = tuple_(datetime.fromisoformat(ts_str), uuid.UUID(id_str))
    stmt = select(func.max(EventChange.feed_seq)).where(
        tuple_(EventChange.detected_at, EventChange.id) <= point
    )
    return session.scalar(stmt) or 0


def list_event_changes(
    session: Session,
    *,
    since: datetime | None,
    event_ids_raw: str,
    limit: int,
    cursor: str,
) -> ChangePage:
    """Return a cursor page of event changes in commit order.

    Args:
        session: Open database session.
        since: Optional inclusive timestamp lower bound.
        event_ids_raw: Optional comma-separated event UUID filter.
        limit: Page size, capped at 200.
        cursor: Optional opaque pagination cursor.

    Returns:
        The matching changes, the next cursor when more rows exist, and a cursor to resume
        from that is set on every page.

    Raises:
        ValueError: Invalid ``event_ids`` or ``cursor``.
    """
    event_ids = parse_uuid_list(event_ids_raw)
    fingerprint = _fingerprint(since, event_ids)
    after = _decode_change_cursor(session, cursor, fingerprint) if cursor else 0
    # Read before the page: a row that commits between the two reads has a higher number.
    visible = session.scalar(select(func.max(EventChange.feed_seq))) or 0
    stmt = select(EventChange).where(EventChange.feed_seq > after)
    if since is not None:
        stmt = stmt.where(EventChange.detected_at >= since)
    if event_ids:
        stmt = stmt.where(EventChange.event_id.in_(current_ids(session, event_ids)))
    rows = list(session.scalars(stmt.order_by(EventChange.feed_seq).limit(limit + 1)).all())
    more = len(rows) > limit
    rows = rows[:limit]
    resume = _encode_change_cursor(rows[-1].feed_seq if rows else max(visible, after), fingerprint)
    return ChangePage([_to_out(row) for row in rows], resume if more else None, resume)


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
