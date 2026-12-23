"""One place that decides what changed on an event, and tells the readers.

A writer takes a snapshot, changes the event, and calls ``record_event_changes``.
It writes the change feed and moves ``updated_at`` only when a published fact moved.
"""

import uuid
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, literal, or_, select, update
from sqlalchemy.orm import Session

from sports_api.event_snapshot import EventSnapshot, snapshot_event
from sports_api.locks import hold_locks
from sports_api.models import Event, EventChange

_LINKS = {
    "regulamento_url": "regulamento_added",
    "guia_do_atleta_url": "guia_added",
    "news_url": "news_posted",
}


def now_utc() -> datetime:
    """Return the time of a change.

    Returns:
        The current time in UTC.
    """
    return datetime.now(UTC)


@contextmanager
def tracked(session: Session, event: Event, *, by_operator: bool = False) -> Iterator[None]:
    """Record whatever the block changes on an event, and keep what an operator locked.

    The event is read again and locked first. An operator can edit during a crawl, and the
    crawl may have read the event before that.

    Args:
        session: Open database session.
        event: Stored event.
        by_operator: The operator writes, so locked values may change.

    Yields:
        Nothing. A block that raises records nothing.
    """
    session.refresh(event, with_for_update=True)
    before = snapshot_event(session, event)
    yield
    if not by_operator:
        hold_locks(session, event, before)
    record_event_changes(session, event, before)


def record_event_changes(session: Session, event: Event, before: EventSnapshot) -> None:
    """Write the change feed and move ``updated_at`` when a published fact changed.

    The ``now_utc()`` here is only the signal that the row changed. The database stamps
    ``updated_at`` and ``detected_at`` again at commit (migration a3c7e9f1b254), under an
    advisory lock, so a reader never passes a row that has not committed yet.

    Args:
        session: Open database session.
        event: Updated event.
        before: Snapshot taken before the update.
    """
    session.flush()
    after = snapshot_event(session, event)
    if after == before:
        return
    event.updated_at = now_utc()
    for kind, old, new in _changes(before, after):
        session.add(EventChange(event_id=event.id, change_type=kind, old_value=old, new_value=new))


def _changes(before: EventSnapshot, after: EventSnapshot) -> Iterator[tuple[str, str, str]]:
    """Yield the changes a follower of the race wants to know."""
    for key, kind in (("start_date", "date_changed"), ("status", "status_changed")):
        if before.event[key] != after.event[key]:
            yield kind, str(before.event[key]), str(after.event[key])
    for key, kind in _LINKS.items():
        if not before.event[key] and after.event[key]:
            yield kind, "", str(after.event[key])
    yield from _new_files(before, after)
    yield from _price_change(before, after)


def _new_files(before: EventSnapshot, after: EventSnapshot) -> Iterator[tuple[str, str, str]]:
    """Yield published results and tracks, which an event or one of its distances can have."""
    results = after.event["results_url"] or _first_new(before, after, "results_url")
    if results and not before.event["results_url"]:
        yield "results_published", "", str(results)
    gpx = _first_new(before, after, "gpx_url")
    if gpx:
        yield "gpx_added", "", gpx


def _first_new(before: EventSnapshot, after: EventSnapshot, key: str) -> str:
    """Return the first link that a distance did not have before."""
    for ident, row in after.distances.items():
        if row[key] and not before.distances.get(ident, {}).get(key):
            return str(row[key])
    return ""


def _price_change(before: EventSnapshot, after: EventSnapshot) -> Iterator[tuple[str, str, str]]:
    """Yield one change when any price moved, also one between the lowest and the highest."""
    old, new = _prices(before), _prices(after)
    if old == new:
        return
    spans = _span(before), _span(after)
    if spans[0] != spans[1]:
        yield "price_tier_updated", *spans
        return
    yield "price_tier_updated", _tiers(old.items() - new.items()), _tiers(new.items() - old.items())


type _Price = tuple[str, object, object, object]


def _prices(facts: EventSnapshot) -> dict[uuid.UUID, _Price]:
    """Return the phase and the amounts of each window."""
    return {
        ident: (
            str(row["phase_name"]),
            row["price_cents"],
            row["federated_price_cents"],
            row["insurance_cents"],
        )
        for ident, row in facts.windows.items()
    }


def _span(facts: EventSnapshot) -> str:
    """Return the lowest and highest price in cents."""
    return f"{facts.event['price_min_cents']}-{facts.event['price_max_cents']}"


def _tiers(changed: Iterable[tuple[uuid.UUID, _Price]]) -> str:
    """Name the phases that differ, with their price in cents."""
    return ", ".join(sorted(f"{price[0]}:{price[1]}" for _, price in changed))


def set_status(session: Session, status: str, condition: ColumnElement[bool], now: datetime) -> int:
    """Move every matching event to a status, and report each one.

    A status that an operator locked stays, except that a race ends on its day.

    Args:
        session: Open database session.
        status: New status.
        condition: Which events move. Events already there are left alone.
        now: Clock for ``updated_at``.

    Returns:
        How many events moved.
    """
    free = or_(literal(status == "completed"), ~Event.locked_fields.contains(["status"]))
    rows = session.execute(
        select(Event.id, Event.status).where(Event.status != status, condition, free)
    ).all()
    if not rows:
        return 0
    session.execute(
        update(Event)
        .where(Event.id.in_([ident for ident, _ in rows]))
        .values(status=status, updated_at=now)
    )
    session.add_all(
        EventChange(event_id=ident, change_type="status_changed", old_value=old, new_value=status)
        for ident, old in rows
    )
    return len(rows)
