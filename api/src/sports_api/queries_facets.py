"""Facet counts for the event explorer."""

from datetime import datetime

from sqlalchemy import extract, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Subquery

from sports_api.models import RaceDistance
from sports_api.queries import EventFilters, _filtered, count_events
from sports_api.schema_health import FacetCountOut, FacetsOut


def event_facets(session: Session, filters: EventFilters, now: datetime) -> FacetsOut:
    """Count the filtered events by the explorer dimensions.

    Args:
        session: Open database session.
        filters: The same filters as the event list. Paging is ignored.
        now: Clock for the weekend and enrollment status.

    Returns:
        Totals and one count per populated key.
    """
    matched = _filtered(filters, now).subquery()
    return FacetsOut(
        total=count_events(session, filters, now),
        missing_coordinates=_missing(session, matched),
        event_type=_group(session, matched.c.event_type),
        district=_group(session, matched.c.district),
        distance_bucket=_buckets(session, matched),
        month=_months(session, matched),
        region=_group(session, matched.c.region),
        circuit=_circuits(session, matched),
    )


def _group(session: Session, column: ColumnElement[str]) -> list[FacetCountOut]:
    """Group."""
    rows = session.execute(select(column, func.count()).group_by(column).order_by(column)).all()
    return [FacetCountOut(key=str(key), count=int(total)) for key, total in rows if key]


def _circuits(session: Session, matched: Subquery) -> list[FacetCountOut]:
    """Circuits. A race that counts for two is in both counts."""
    names = select(func.unnest(matched.c.circuits).label("name")).subquery()
    return _group(session, names.c.name)


def _months(session: Session, matched: Subquery) -> list[FacetCountOut]:
    """Months."""
    month = extract("month", matched.c.start_date)
    rows = session.execute(select(month, func.count()).group_by(month).order_by(month)).all()
    return [FacetCountOut(key=str(int(key)), count=int(total)) for key, total in rows]


def _buckets(session: Session, matched: Subquery) -> list[FacetCountOut]:
    """Buckets."""
    bucket = RaceDistance.distance_bucket
    counted = func.count(func.distinct(RaceDistance.event_id))
    rows = session.execute(
        select(bucket, counted)
        .where(RaceDistance.event_id.in_(select(matched.c.id)), RaceDistance.is_active.is_(True))
        .group_by(bucket)
        .order_by(bucket)
    ).all()
    return [FacetCountOut(key=str(key), count=int(total)) for key, total in rows if key]


def _missing(session: Session, matched: Subquery) -> int:
    """Missing."""
    counted = session.scalar(
        select(func.count())
        .select_from(matched)
        .where(or_(matched.c.latitude.is_(None), matched.c.longitude.is_(None)))
    )
    return int(counted or 0)
