"""Enrollment-status SQL predicates shared by event list queries."""

from datetime import datetime

from sqlalchemy import exists, true
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Select

from sports_api.models import EnrollmentWindow, Event, RaceDistance
from sports_api.phases import is_offered
from sports_api.textutil import CLOSING_SOON, OPENING_SOON, STORED_TERMINAL


def distance_exists(predicate: ColumnElement[bool]) -> ColumnElement[bool]:
    """Return an EXISTS predicate over the active distances of ``Event.id``.

    A distance that the organizer withdrew is not shown, so it must not match either.

    Args:
        predicate: Distance filter clause.

    Returns:
        EXISTS SQL expression.
    """
    return exists().where(
        RaceDistance.event_id == Event.id, RaceDistance.is_active.is_(True), predicate
    )


def sold_out_expr() -> ColumnElement[bool]:
    """Return SQL predicate matching ``derive_enrollment_status`` sold_out logic.

    Returns:
        SQL expression matching sold-out events.
    """
    has_active = distance_exists(true())
    has_open_spot = distance_exists(
        RaceDistance.spots_remaining.is_(None) | (RaceDistance.spots_remaining > 0)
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
    if status in STORED_TERMINAL:
        return stmt.where(Event.status == status)
    clauses = _live_clauses(status, now)
    return stmt.where(_alive(), *clauses) if clauses else stmt


def _live_clauses(status: str, now: datetime) -> list[ColumnElement[bool]]:
    """Return the clauses of a status that follows from the windows and the spots left."""
    spots_left = ~sold_out_expr()
    closed_now = ~_open_window(now, None)
    if status == "sold_out":
        return [sold_out_expr()]
    if status == "open":
        return [spots_left, _open_window(now, None)]
    if status == "closing_soon":
        return [spots_left, _open_window(now, now + CLOSING_SOON)]
    if status == "opening_soon":
        return [spots_left, closed_now, _opens_soon(now)]
    if status in {"upcoming", "unconfirmed", "closed"}:
        return [Event.status == status, spots_left, closed_now, ~_opens_soon(now)]
    return []


def _alive() -> ColumnElement[bool]:
    """Keep races that were neither cancelled nor run."""
    return Event.status.notin_(sorted(STORED_TERMINAL))


def _open_window(now: datetime, closes_before: datetime | None) -> ColumnElement[bool]:
    """Open window."""
    clauses = [
        EnrollmentWindow.event_id == Event.id,
        EnrollmentWindow.opens_at <= now,
        EnrollmentWindow.closes_at > now,
        is_offered(),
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
        is_offered(),
    )
