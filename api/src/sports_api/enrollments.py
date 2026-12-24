"""Enrollment deadlines filtered like the event list and paged by close time."""

import base64
import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.selectable import Select

from sports_api.models import EnrollmentWindow, Event, RaceDistance
from sports_api.phases import is_offered
from sports_api.present import _window_out
from sports_api.queries import EventFilters, _filtered
from sports_api.schemas import EnrollmentRowOut

Pair = tuple[Event, EnrollmentWindow]


def list_enrollments(
    session: Session,
    filters: EventFilters,
    now: datetime,
    *,
    include_closed: bool,
) -> tuple[list[EnrollmentRowOut], str | None, int]:
    """Return one page of enrollment windows.

    Args:
        session: Open database session.
        filters: Event filters, cursor, and limit.
        now: Clock for the default close cutoff.
        include_closed: When false, windows that already closed are omitted.

    Returns:
        The page, the next cursor, and the unpaged total.

    Raises:
        ValueError: The cursor is not a close time and a UUID.
    """
    matched = _matching(filters, now, include_closed=include_closed)
    total = int(session.scalar(select(func.count()).select_from(matched.subquery())) or 0)
    stmt = matched.order_by(EnrollmentWindow.closes_at, EnrollmentWindow.id)
    if filters.cursor:
        moment, ident = _decode(filters.cursor)
        stmt = stmt.where(
            (EnrollmentWindow.closes_at > moment)
            | ((EnrollmentWindow.closes_at == moment) & (EnrollmentWindow.id > ident)),
        )
    limit = min(max(filters.limit, 1), 200)
    rows = _pairs(session, stmt.limit(limit + 1))
    page = rows[:limit]
    cursor = None if len(rows) <= limit else _encode(page[-1][1])
    names = _distance_names(session, page)
    return [_row(event, window, names) for event, window in page], cursor, total


def enrollment_pairs(
    session: Session,
    filters: EventFilters,
    now: datetime,
    *,
    include_closed: bool,
) -> list[Pair]:
    """Return every matching window for a calendar export.

    Args:
        session: Open database session.
        filters: Event filters. Paging is ignored.
        now: Clock for the default close cutoff.
        include_closed: When false, windows that already closed are omitted.

    Returns:
        Event and window pairs ordered by close time.
    """
    stmt = _matching(filters, now, include_closed=include_closed)
    ordered = stmt.order_by(EnrollmentWindow.closes_at, EnrollmentWindow.id).limit(500)
    return _pairs(session, ordered)


def _pairs(session: Session, stmt: Select[Event, EnrollmentWindow]) -> list[Pair]:
    """Pairs."""
    found: list[Pair] = []
    for row in session.execute(stmt).all():
        event, window = row
        found.append((event, window))
    return found


def _matching(
    filters: EventFilters, now: datetime, *, include_closed: bool
) -> Select[Event, EnrollmentWindow]:
    """Matching."""
    matched = _filtered(filters, now).subquery()
    stmt = (
        select(Event, EnrollmentWindow)
        .join(EnrollmentWindow, EnrollmentWindow.event_id == Event.id)
        .where(Event.id.in_(select(matched.c.id)), is_offered())
    )
    if include_closed:
        return stmt
    if filters.enrollment_status != "cancelled":
        # Nobody can sign up for a cancelled race, so it has no deadline to meet.
        stmt = stmt.where(Event.status != "cancelled")
    return stmt.where(EnrollmentWindow.closes_at >= now)


def _distance_names(session: Session, page: list[Pair]) -> dict[uuid.UUID, str]:
    """Read the distance names of a page at once."""
    wanted = [window.race_distance_id for _event, window in page if window.race_distance_id]
    stmt = select(RaceDistance).where(RaceDistance.id.in_(wanted))
    return {row.id: row.title for row in session.scalars(stmt)}


def _row(event: Event, window: EnrollmentWindow, names: dict[uuid.UUID, str]) -> EnrollmentRowOut:
    """Row."""
    phase = _window_out(window)
    return EnrollmentRowOut(
        event_id=str(event.id),
        name=event.title,
        event_type=event.event_type,
        slug=event.slug,
        start_date=event.start_date.isoformat(),
        municipality=event.municipality,
        distance_name=names.get(window.race_distance_id, "") if window.race_distance_id else "",
        id=phase.id,
        race_distance_id=phase.race_distance_id,
        phase_name=phase.phase_name,
        opens_at=phase.opens_at,
        closes_at=phase.closes_at,
        price_eur=phase.price_eur,
    )


def _encode(window: EnrollmentWindow) -> str:
    """Encode."""
    raw = f"{window.closes_at.isoformat()}|{window.id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode(cursor: str) -> tuple[datetime, uuid.UUID]:
    """Decode."""
    raw = base64.urlsafe_b64decode(cursor.encode()).decode()
    moment, ident = raw.split("|", 1)
    return datetime.fromisoformat(moment), uuid.UUID(ident)
