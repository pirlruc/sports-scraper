"""Enrollment-status SQL predicates shared by event list queries."""

from datetime import datetime

from sqlalchemy import exists
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Select

from sports_api.models import EnrollmentWindow, Event, RaceDistance
from sports_api.textutil import CLOSING_SOON, OPENING_SOON


def distance_exists(predicate: ColumnElement[bool]) -> ColumnElement[bool]:
    """Return an EXISTS predicate over ``RaceDistance`` for ``Event.id``.

    Args:
        predicate: Distance filter clause.

    Returns:
        EXISTS SQL expression.
    """
    return exists().where(RaceDistance.event_id == Event.id, predicate)


def sold_out_expr() -> ColumnElement[bool]:
    """Return SQL predicate matching ``derive_enrollment_status`` sold_out logic.

    Returns:
        SQL expression matching sold-out events.
    """
    has_active = distance_exists(RaceDistance.is_active.is_(True))
    has_open_spot = distance_exists(
        RaceDistance.is_active.is_(True)
        & (RaceDistance.spots_remaining.is_(None) | (RaceDistance.spots_remaining > 0))
    )
    return (Event.status == "sold_out") | (has_active & ~has_open_spot)


def apply_enrollment_filter(stmt: Select[Event], status: str, now: datetime) -> Select[Event]:
    """Apply enrollment-status filtering to an event query.

    Args:
        stmt: Event select statement.
        status: Requested enrollment status filter.
        now: Reference timestamp.

    Returns:
        Filtered select statement.
    """
    if status == "open":
        return stmt.where(
            Event.status.notin_(("cancelled", "completed")),
            ~sold_out_expr(),
            _open_window(now, None),
        )
    if status == "closing_soon":
        return stmt.where(
            Event.status.notin_(("cancelled", "completed")),
            ~sold_out_expr(),
            _open_window(now, now + CLOSING_SOON),
        )
    if status == "opening_soon":
        return stmt.where(_opens_soon(now))
    if status == "sold_out":
        return stmt.where(sold_out_expr())
    if status in {"cancelled", "completed", "upcoming", "closed"}:
        return stmt.where(Event.status == status)
    return stmt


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
