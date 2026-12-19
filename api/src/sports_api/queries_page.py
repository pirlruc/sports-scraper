"""Keyset pages for every supported event sort."""

import base64
import uuid
from datetime import date
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Select

from sports_api.models import Event, RaceDistance
from sports_api.queries_cursor import decode_cursor, encode_cursor

_SORTS = frozenset({"date", "-date", "distance_km", "price", "name"})
_UNPRICED = 2_000_000_000
_UNDISTANCED = 1_000_000.0
Stmt = Select[Event]


class _Pageable(Protocol):
    """The filter fields a keyset page reads."""

    sort: str
    cursor: str
    limit: int


def turn_page(session: Session, stmt: Stmt, filters: _Pageable) -> tuple[list[Event], str | None]:
    """Return one page and the cursor of its last row.

    Args:
        session: Open database session.
        stmt: Filtered event select, without ordering.
        filters: Request filters. Uses sort, cursor, and limit.

    Returns:
        The page and the next cursor, if another page exists.

    Raises:
        ValueError: The sort or the cursor cannot be applied.
    """
    sort = filters.sort or "date"
    if sort not in _SORTS:
        raise ValueError(sort)
    limit = min(max(filters.limit, 1), 200)
    ordered = _ordered(stmt, sort)
    cursor = filters.cursor
    if cursor:
        ordered = ordered.where(_seek(sort, cursor))
    ordered = ordered.options(
        selectinload(Event.distances),
        selectinload(Event.windows),
        selectinload(Event.sources),
    )
    rows = list(session.scalars(ordered.limit(limit + 1)))
    page = rows[:limit]
    if len(rows) <= limit:
        return page, None
    return page, _mark(session, sort, page[-1])


def _ordered(stmt: Stmt, sort: str) -> Stmt:
    """Ordered."""
    if sort == "-date":
        return stmt.order_by(Event.start_date.desc(), Event.id.desc())
    if sort == "name":
        return stmt.order_by(Event.normalized_name, Event.id)
    if sort == "price":
        return stmt.order_by(_price(), Event.id)
    if sort == "distance_km":
        return stmt.order_by(_km(), Event.id)
    return stmt.order_by(Event.start_date, Event.id)


def _seek(sort: str, cursor: str) -> ColumnElement[bool]:
    """Seek."""
    if sort == "date":
        day, ident = decode_cursor(cursor)
        return (Event.start_date > day) | ((Event.start_date == day) & (Event.id > ident))
    key, ident = _keyed(cursor, sort)
    if sort == "-date":
        day = date.fromisoformat(key)
        return (Event.start_date < day) | ((Event.start_date == day) & (Event.id < ident))
    if sort == "name":
        return (Event.normalized_name > key) | ((Event.normalized_name == key) & (Event.id > ident))
    if sort == "price":
        cents = int(key)
        column = _price()
        return (column > cents) | ((column == cents) & (Event.id > ident))
    km = float(key)
    kilometres = _km()
    return (kilometres > km) | ((kilometres == km) & (Event.id > ident))


def _mark(session: Session, sort: str, event: Event) -> str:
    """Mark."""
    if sort == "date":
        return encode_cursor(event.start_date, event.id)
    if sort == "-date":
        key = event.start_date.isoformat()
    elif sort == "name":
        key = event.normalized_name
    elif sort == "price":
        cents = _UNPRICED if event.price_min_cents is None else event.price_min_cents
        key = str(cents)
    else:
        key = _distance_key(session, event)
    raw = "\x1f".join((sort, key, str(event.id)))
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _keyed(cursor: str, sort: str) -> tuple[str, uuid.UUID]:
    """Keyed."""
    raw = base64.urlsafe_b64decode(cursor.encode()).decode()
    found, key, ident = raw.split("\x1f", 2)
    if found != sort:
        raise ValueError(found)
    return key, uuid.UUID(ident)


def _distance_key(session: Session, event: Event) -> str:
    """Distance key."""
    least = session.scalar(
        select(func.min(RaceDistance.distance_km)).where(
            RaceDistance.event_id == event.id, RaceDistance.is_active.is_(True)
        )
    )
    km = _UNDISTANCED if least is None else float(least)
    return f"{km:.4f}"


def _price() -> ColumnElement[int]:
    """Price."""
    return func.coalesce(Event.price_min_cents, _UNPRICED)


def _km() -> ColumnElement[float]:
    """Km."""
    least = (
        select(func.min(RaceDistance.distance_km))
        .where(RaceDistance.event_id == Event.id, RaceDistance.is_active.is_(True))
        .scalar_subquery()
    )
    return func.coalesce(least, _UNDISTANCED)
