"""Filtered event queries shared by JSON and iCalendar routes."""

import base64
import uuid
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import exists, extract, func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Select

from sports_api.models import EnrollmentWindow, Event, RaceDistance, RaceResult
from sports_api.schedule import next_weekend
from sports_api.textutil import CLOSING_SOON, OPENING_SOON, normalize_name


@dataclass
class EventFilters:
    """Query parameters for the event list."""

    event_type: str = ""
    sub_discipline: str = ""
    region: str = ""
    district: str = ""
    distance_bucket: str = ""
    min_distance_km: float | None = None
    max_distance_km: float | None = None
    min_elevation_m: int | None = None
    date_from: date | None = None
    date_to: date | None = None
    year: int | None = None
    month: int | None = None
    weekend: bool = False
    enrollment_status: str = ""
    certification: str = ""
    has_gpx: bool | None = None
    has_regulamento: bool | None = None
    has_results: bool | None = None
    q: str = ""
    cursor: str = ""
    limit: int = 50


def list_events(
    session: Session, filters: EventFilters, now: datetime
) -> tuple[list[Event], str | None]:
    """Return one page of events.

    Args:
        session: Open database session.
        filters: Request filters.
        now: Clock for enrollment status.

    Returns:
        The page and the next cursor, if another page exists.
    """
    stmt = _filtered(filters, now).order_by(Event.start_date, Event.id)
    if filters.cursor:
        day, ident = decode_cursor(filters.cursor)
        stmt = stmt.where(
            (Event.start_date > day) | ((Event.start_date == day) & (Event.id > ident))
        )
    limit = min(max(filters.limit, 1), 200)
    rows = list(session.scalars(stmt.limit(limit + 1)))
    page = rows[:limit]
    if len(rows) <= limit:
        return page, None
    last = page[-1]
    return page, encode_cursor(last.start_date, last.id)


Stmt = Select[Event]


def _filtered(filters: EventFilters, now: datetime) -> Stmt:
    """Filtered."""
    stmt = select(Event)
    stmt = _equals(stmt, filters)
    stmt = _dates(stmt, filters, now)
    stmt = _distance(stmt, filters)
    stmt = _flags(stmt, filters)
    return _enrollment(stmt, filters.enrollment_status, now)


def _equals(stmt: Stmt, filters: EventFilters) -> Stmt:
    """Equals."""
    pairs = (
        (Event.event_type, filters.event_type),
        (Event.sub_discipline, filters.sub_discipline),
        (Event.region, filters.region),
        (Event.district, filters.district),
    )
    for column, value in pairs:
        if value:
            stmt = stmt.where(column == value)
    if filters.q:
        stmt = stmt.where(Event.search_text.contains(normalize_name(filters.q)))
    if filters.certification:
        stmt = stmt.where(Event.circuits_and_certifications.contains([filters.certification]))
    return stmt


def count_events(session: Session, filters: EventFilters, now: datetime) -> int:
    """Return how many events match, ignoring the page cursor.

    Args:
        session: Open database session.
        filters: Request filters.
        now: Clock for the weekend and enrollment status.

    Returns:
        The unpaged total.
    """
    counted = session.scalar(select(func.count()).select_from(_filtered(filters, now).subquery()))
    return int(counted or 0)


def _dates(stmt: Stmt, filters: EventFilters, now: datetime) -> Stmt:
    """Dates."""
    if filters.date_from is not None:
        stmt = stmt.where(Event.start_date >= filters.date_from)
    if filters.date_to is not None:
        stmt = stmt.where(Event.start_date <= filters.date_to)
    if filters.year is not None:
        stmt = stmt.where(extract("year", Event.start_date) == filters.year)
    if filters.month is not None:
        stmt = stmt.where(extract("month", Event.start_date) == filters.month)
    if filters.weekend:
        saturday, sunday = next_weekend(now)
        stmt = stmt.where(Event.start_date >= saturday, Event.start_date <= sunday)
    return stmt


def _distance(stmt: Stmt, filters: EventFilters) -> Stmt:
    """Distance filters apply to one row, not a different row each."""
    clauses: list[ColumnElement[bool]] = []
    if filters.distance_bucket:
        clauses.append(RaceDistance.distance_bucket == filters.distance_bucket)
    if filters.min_distance_km is not None:
        clauses.append(RaceDistance.distance_km >= filters.min_distance_km)
    if filters.max_distance_km is not None:
        clauses.append(RaceDistance.distance_km <= filters.max_distance_km)
    if filters.min_elevation_m is not None:
        clauses.append(RaceDistance.elevation_gain_m >= filters.min_elevation_m)
    if not clauses:
        return stmt
    return stmt.where(exists().where(RaceDistance.event_id == Event.id, *clauses))


def _flags(stmt: Stmt, filters: EventFilters) -> Stmt:
    """Flags."""
    if filters.has_gpx:
        stmt = stmt.where(_distance_exists(RaceDistance.gpx_url != ""))
    if filters.has_regulamento:
        stmt = stmt.where(Event.regulamento_url != "")
    if filters.has_results:
        stmt = stmt.where((Event.results_url != "") | _result_exists())
    return stmt


def _enrollment(stmt: Stmt, status: str, now: datetime) -> Stmt:
    """Enrollment."""
    if status == "open":
        return stmt.where(_open_window(now, None))
    if status == "closing_soon":
        return stmt.where(_open_window(now, now + CLOSING_SOON))
    if status == "opening_soon":
        return stmt.where(_opens_soon(now))
    if status in {"cancelled", "completed", "sold_out", "upcoming", "closed"}:
        return stmt.where(Event.status == status)
    return stmt


def _distance_exists(predicate: ColumnElement[bool]) -> ColumnElement[bool]:
    """Distance exists."""
    return exists().where(RaceDistance.event_id == Event.id, predicate)


def _result_exists() -> ColumnElement[bool]:
    """Result exists."""
    return exists().where(RaceResult.event_id == Event.id)


def _open_window(now: datetime, closes_before: datetime | None) -> ColumnElement[bool]:
    """Open window."""
    clauses = [
        EnrollmentWindow.event_id == Event.id,
        EnrollmentWindow.opens_at <= now,
        EnrollmentWindow.closes_at > now,
    ]
    if closes_before is not None:
        clauses.append(EnrollmentWindow.closes_at <= closes_before)
    return exists().where(*clauses)


def _opens_soon(now: datetime) -> ColumnElement[bool]:
    """Opens soon."""
    horizon = now + OPENING_SOON
    return exists().where(
        EnrollmentWindow.event_id == Event.id,
        EnrollmentWindow.opens_at > now,
        EnrollmentWindow.opens_at <= horizon,
    )


def encode_cursor(day: date, ident: uuid.UUID) -> str:
    """Encode a keyset cursor.

    Args:
        day: Start date of the last row.
        ident: Identifier of the last row.

    Returns:
        A URL-safe cursor.
    """
    raw = f"{day.isoformat()}|{ident}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[date, uuid.UUID]:
    """Decode a keyset cursor.

    Args:
        cursor: Value from a previous page.

    Returns:
        The start date and identifier.

    Raises:
        ValueError: The cursor is not a date and a UUID.
    """
    raw = base64.urlsafe_b64decode(cursor.encode()).decode()
    day, ident = raw.split("|", 1)
    return date.fromisoformat(day), uuid.UUID(ident)
