"""Filtered event queries shared by JSON and iCalendar routes."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import and_, extract, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Select

from sports_api.gazetteer import lookup
from sports_api.models import Event, RaceDistance
from sports_api.models_merge import EventAlias
from sports_api.queries_cursor import decode_cursor, encode_cursor
from sports_api.queries_enrollment import apply_enrollment_filter, distance_exists
from sports_api.queries_geo import haversine_expr, km_between
from sports_api.queries_page import turn_page
from sports_api.schedule import next_weekend
from sports_api.textutil import search_name

__all__ = ["decode_cursor", "encode_cursor", "km_between"]


@dataclass
class EventFilters:
    """Query parameters for the event list."""

    event_type: tuple[str, ...] = ()
    sub_discipline: str = ""
    region: str = ""
    district: tuple[str, ...] = ()
    municipality: str = ""
    near_lat: float | None = None
    near_lon: float | None = None
    radius_km: int | None = None
    distance_bucket: tuple[str, ...] = ()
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
    circuit: str = ""
    has_gpx: bool | None = None
    has_regulamento: bool | None = None
    has_results_link: bool | None = None
    price_max_eur: float | None = None
    youth: bool | None = None
    q: str = ""
    ids: tuple[uuid.UUID, ...] = ()
    updated_since: datetime | None = None
    sort: str = "date"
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
    return turn_page(session, _filtered(filters, now), filters, origin(filters))


Stmt = Select[Event]


def _filtered(filters: EventFilters, now: datetime) -> Stmt:
    """Filtered."""
    stmt = select(Event)
    stmt = _equals(stmt, filters)
    stmt = _sync_filters(stmt, filters)
    stmt = _dates(stmt, filters, now)
    stmt = _distance(stmt, filters)
    stmt = _near(stmt, filters)
    stmt = _flags(stmt, filters)
    return _enrollment(stmt, filters.enrollment_status, now)


def _equals(stmt: Stmt, filters: EventFilters) -> Stmt:
    """Equals."""
    if filters.event_type:
        stmt = stmt.where(Event.event_type.in_(filters.event_type))
    if filters.sub_discipline:
        stmt = stmt.where(Event.sub_discipline == filters.sub_discipline)
    if filters.region:
        stmt = stmt.where(Event.region == filters.region)
    if filters.district:
        stmt = stmt.where(Event.district.in_(filters.district))
    if filters.q:
        stmt = stmt.where(Event.search_text.contains(search_name(filters.q), autoescape=True))
    if filters.certification:
        stmt = stmt.where(Event.circuits_and_certifications.contains([filters.certification]))
    if filters.circuit:
        stmt = stmt.where(Event.circuits.contains([filters.circuit]))
    return stmt


def _sync_filters(stmt: Stmt, filters: EventFilters) -> Stmt:
    """Batch and incremental sync filters."""
    if filters.ids:
        merged = select(EventAlias.event_id).where(EventAlias.old_id.in_(filters.ids))
        stmt = stmt.where(or_(Event.id.in_(filters.ids), Event.id.in_(merged)))
    if filters.updated_since is not None:
        stmt = stmt.where(Event.updated_at >= filters.updated_since)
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
    """Dates. A race of several days counts until its last day."""
    if filters.date_from is not None:
        stmt = stmt.where(_last_day() >= filters.date_from)
    if filters.date_to is not None:
        stmt = stmt.where(Event.start_date <= filters.date_to)
    if filters.year is not None:
        stmt = stmt.where(extract("year", Event.start_date) == filters.year)
    if filters.month is not None:
        stmt = stmt.where(extract("month", Event.start_date) == filters.month)
    if filters.weekend:
        saturday, sunday = next_weekend(now)
        stmt = stmt.where(_last_day() >= saturday, Event.start_date <= sunday)
    return stmt


def _last_day() -> ColumnElement[date]:
    """Last day of a race. Most races have one day only."""
    return func.coalesce(Event.end_date, Event.start_date)


def _distance(stmt: Stmt, filters: EventFilters) -> Stmt:
    """Distance filters apply to one row, not a different row each."""
    clauses: list[ColumnElement[bool]] = []
    if filters.distance_bucket:
        clauses.append(RaceDistance.distance_bucket.in_(filters.distance_bucket))
    if filters.min_distance_km is not None:
        clauses.append(RaceDistance.distance_km >= filters.min_distance_km)
    if filters.max_distance_km is not None:
        clauses.append(RaceDistance.distance_km <= filters.max_distance_km)
    if filters.min_elevation_m is not None:
        clauses.append(RaceDistance.elevation_gain_m >= filters.min_elevation_m)
    if not clauses:
        return stmt
    return stmt.where(distance_exists(and_(*clauses)))


def origin(filters: EventFilters) -> tuple[float, float] | None:
    """Return the search point from coordinates or a municipality name.

    Args:
        filters: Request filters.

    Returns:
        Latitude and longitude, or None when neither was given.
    """
    if filters.near_lat is not None and filters.near_lon is not None:
        return filters.near_lat, filters.near_lon
    if not filters.municipality:
        return None
    place = lookup(filters.municipality)
    if place is None:
        return None
    return place.latitude, place.longitude


def _near(stmt: Stmt, filters: EventFilters) -> Stmt:
    """Near."""
    if filters.municipality and filters.near_lat is None and filters.radius_km is None:
        place = lookup(filters.municipality)
        name = place.name if place is not None else filters.municipality
        stmt = stmt.where(
            func.unaccent(func.lower(Event.municipality)) == func.unaccent(func.lower(name))
        )
    point = origin(filters)
    if point is None or filters.radius_km is None:
        return stmt
    distance = haversine_expr(point[0], point[1])
    return stmt.where(
        Event.latitude.is_not(None),
        Event.longitude.is_not(None),
        distance <= filters.radius_km,
    )


def _flags(stmt: Stmt, filters: EventFilters) -> Stmt:
    """Flags."""
    if filters.has_gpx is not None:
        has_gpx = distance_exists(RaceDistance.gpx_url != "")
        stmt = stmt.where(has_gpx if filters.has_gpx else ~has_gpx)
    if filters.has_regulamento is not None:
        stmt = stmt.where(
            Event.regulamento_url != "" if filters.has_regulamento else Event.regulamento_url == ""
        )
    if filters.has_results_link is not None:
        stmt = stmt.where(_results_link() if filters.has_results_link else ~_results_link())
    return _flag_price_youth(stmt, filters)


def _flag_price_youth(stmt: Stmt, filters: EventFilters) -> Stmt:
    """Filter by maximum price and youth flag."""
    if filters.price_max_eur is not None:
        cents = round(filters.price_max_eur * 100)
        stmt = stmt.where(Event.price_min_cents.is_not(None), Event.price_min_cents <= cents)
    if filters.youth is not None:
        stmt = stmt.where(Event.is_youth.is_(filters.youth))
    return stmt


def _results_link() -> ColumnElement[bool]:
    """Results link."""
    on_distance = distance_exists(RaceDistance.results_url != "")
    return (Event.results_url != "") | on_distance


def _enrollment(stmt: Stmt, status: str, now: datetime) -> Stmt:
    """Enrollment."""
    return apply_enrollment_filter(stmt, status, now)
