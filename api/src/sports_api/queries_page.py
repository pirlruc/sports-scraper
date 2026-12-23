"""Keyset pages for every supported event sort."""

import base64
import uuid
from datetime import date
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Select

from sports_api.models import UNPRICED_CENTS, Event, RaceDistance
from sports_api.queries_cursor import decode_cursor, encode_cursor
from sports_api.queries_geo import haversine_expr

_SORTS = frozenset({"date", "-date", "distance_km", "price", "name", "near"})
_UNPRICED = UNPRICED_CENTS
_UNDISTANCED = 1_000_000.0
# Farther than any place on Earth, so races without coordinates come last.
_NOWHERE = 100_000.0
Stmt = Select[Event]
Point = tuple[float, float]


class _Pageable(Protocol):
    """The filter fields a keyset page reads."""

    sort: str
    cursor: str
    limit: int


def turn_page(
    session: Session, stmt: Stmt, filters: _Pageable, point: Point | None = None
) -> tuple[list[Event], str | None]:
    """Return one page and the cursor of its last row.

    Args:
        session: Open database session.
        stmt: Filtered event select, without ordering.
        filters: Request filters. Uses sort, cursor, and limit.
        point: Origin of the ``near`` sort. Without it, ``near`` sorts by date.

    Returns:
        The page and the next cursor, if another page exists.

    Raises:
        ValueError: The sort or the cursor cannot be applied.
    """
    sort = _usable(filters.sort or "date", point)
    limit = min(max(filters.limit, 1), 200)
    ordered = _ordered(stmt, sort, point)
    cursor = filters.cursor
    if cursor:
        ordered = ordered.where(_seek(sort, cursor, point))
    ordered = ordered.options(
        selectinload(Event.distances),
        selectinload(Event.windows),
        selectinload(Event.sources),
    )
    rows = list(session.scalars(ordered.limit(limit + 1)))
    page = rows[:limit]
    if len(rows) <= limit:
        return page, None
    return page, _mark(session, sort, page[-1], point)


def _usable(sort: str, point: Point | None) -> str:
    """Check the sort. Nearest first needs a place to measure from."""
    if sort not in _SORTS:
        raise ValueError(sort)
    return "date" if sort == "near" and point is None else sort


def _ordered(stmt: Stmt, sort: str, point: Point | None) -> Stmt:
    """Ordered."""
    if sort == "near":
        return stmt.order_by(_away(point), Event.start_date, Event.id)
    if sort == "-date":
        return stmt.order_by(Event.start_date.desc(), Event.id.desc())
    if sort == "name":
        return stmt.order_by(Event.normalized_name, Event.id)
    if sort == "price":
        return stmt.order_by(_price(), Event.id)
    if sort == "distance_km":
        return stmt.order_by(_km(), Event.id)
    return stmt.order_by(Event.start_date, Event.id)


def _seek(sort: str, cursor: str, point: Point | None) -> ColumnElement[bool]:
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
    if sort == "near":
        return _seek_near(key, ident, point)
    km = float(key)
    kilometres = _km()
    return (kilometres > km) | ((kilometres == km) & (Event.id > ident))


def _mark(session: Session, sort: str, event: Event, point: Point | None) -> str:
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
    elif sort == "near":
        key = _near_key(session, event, point)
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
    # repr keeps every digit of the float, so the next page starts right after this race.
    return repr(_UNDISTANCED if least is None else float(least))


def _away(point: Point | None) -> ColumnElement[float]:
    """Kilometres from the point. Races without coordinates are farthest."""
    if point is None:
        raise ValueError("near")
    return func.coalesce(haversine_expr(point[0], point[1]), _NOWHERE)


def _seek_near(key: str, ident: uuid.UUID, point: Point | None) -> ColumnElement[bool]:
    """Continue after a race at a distance, on a day. The cursor holds both."""
    km_text, day_text = key.split("|", 1)
    km, day = float(km_text), date.fromisoformat(day_text)
    away = _away(point)
    after_day = (Event.start_date > day) | ((Event.start_date == day) & (Event.id > ident))
    return (away > km) | ((away == km) & after_day)


def _near_key(session: Session, event: Event, point: Point | None) -> str:
    """Read the distance as the database computes it, so the next page starts right after."""
    km = session.scalar(select(_away(point)).where(Event.id == event.id))
    return f"{float(km or 0.0)!r}|{event.start_date.isoformat()}"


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
