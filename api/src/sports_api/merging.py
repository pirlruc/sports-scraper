"""Merge a duplicate event into the one that is kept."""

import json
import uuid

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from sports_api.merging_children import merge_distances, merge_windows
from sports_api.merging_facts import fill_event
from sports_api.models import (
    EnrollmentWindow,
    Event,
    EventChange,
    EventSource,
    EventSubmission,
    SyncJob,
)
from sports_api.models_merge import EventAlias, MergeDismissal
from sports_api.pipeline import EDITION_GAP
from sports_api.pipeline_changes import now_utc, tracked
from sports_api.present import ApiError
from sports_api.suggestions import ordered
from sports_api.worker_lock import wait_for_the_worker


def merge_events(session: Session, keep_id: uuid.UUID, duplicate_id: uuid.UUID) -> Event:
    """Move everything of a duplicate to the kept event, and delete the duplicate.

    The old id and slug keep leading to the kept event. Its own id, slug, name, type, and
    dates stay. Doing the same merge again changes nothing.

    Args:
        session: Open database session. It is committed.
        keep_id: Event that stays.
        duplicate_id: Event that goes.

    Returns:
        The kept event.

    Raises:
        ApiError: An event does not exist, the two are different editions, a third event has
            the same name, day, and town, or the worker is reading a calendar.
    """
    if keep_id == duplicate_id:
        raise ApiError(400, "same_event", "an event cannot be merged into itself")
    wait_for_the_worker(session)
    rows = session.scalars(
        select(Event)
        .where(Event.id.in_((keep_id, duplicate_id)))
        .order_by(Event.id)
        .with_for_update()
    ).all()
    found = {row.id: row for row in rows}
    keep, gone = found.get(keep_id), found.get(duplicate_id)
    if keep is None:
        raise ApiError(404, "not_found", "event was not found")
    if gone is None:
        return _already_merged(session, keep, duplicate_id)
    _check(session, keep, gone)
    _merge(session, keep, gone)
    session.commit()
    return keep


def _already_merged(session: Session, keep: Event, duplicate_id: uuid.UUID) -> Event:
    """Accept a repeated merge, and refuse an id that never existed."""
    alias = session.get(EventAlias, duplicate_id)
    if alias is None or alias.event_id != keep.id:
        raise ApiError(404, "not_found", "event was not found")
    return keep


def _check(session: Session, keep: Event, gone: Event) -> None:
    """Refuse two editions, and a result that a third event already is."""
    if abs(keep.start_date - gone.start_date) >= EDITION_GAP:
        raise ApiError(409, "different_editions", "the events are editions of different years")
    town = keep.municipality or gone.municipality
    third = session.scalars(
        select(Event.id).where(
            Event.normalized_name == keep.normalized_name,
            Event.start_date == keep.start_date,
            Event.municipality == town,
            Event.id.not_in((keep.id, gone.id)),
        )
    ).first()
    if town and third is not None:
        raise ApiError(409, "duplicate_event", "a third event has this name, day, and town")


def _merge(session: Session, keep: Event, gone: Event) -> None:
    """Move the rows, delete the duplicate, and fill what the kept event lacks."""
    with tracked(session, keep):
        pairs = merge_distances(session, keep.id, gone.id)
        for model in (EventSource, EventChange):
            session.execute(update(model).where(model.event_id == gone.id).values(event_id=keep.id))
        for kept, dropped in pairs:
            merge_windows(session, keep.id, kept, EnrollmentWindow.race_distance_id == dropped)
        merge_windows(
            session,
            keep.id,
            None,
            EnrollmentWindow.event_id == gone.id,
            EnrollmentWindow.race_distance_id.is_(None),
        )
        _repoint(session, keep.id, gone.id)
        session.flush()
        session.execute(delete(Event).where(Event.id == gone.id))
        # The copy keeps its loaded values. Every other row is read again.
        session.expunge(gone)
        session.expire_all()
        session.add(EventAlias(old_id=gone.id, old_slug=gone.slug, event_id=keep.id))
        # After the delete: the town of the duplicate could collide with its own row before.
        fill_event(keep, gone)
        keep.source_count = _count_sources(session, keep.id)
    keep.updated_at = now_utc()
    session.add(
        EventChange(
            event_id=keep.id,
            change_type="merged",
            old_value=str(gone.id),
            new_value=merged_value(keep.id, pairs),
        )
    )


def merged_value(keep: uuid.UUID, pairs: list[tuple[uuid.UUID, uuid.UUID]]) -> str:
    """Describe the kept event and which kept distance stands for each distance that went.

    The text is a JSON object, `{"event_id": ..., "distances": {gone: kept}}`. A reader that
    wants only the kept event reads `event_id`.
    """
    moved = {str(gone): str(kept) for kept, gone in pairs}
    return json.dumps({"event_id": str(keep), "distances": moved}, sort_keys=True)


def _repoint(session: Session, keep: uuid.UUID, gone: uuid.UUID) -> None:
    """Lead the other references of a duplicate to the kept event."""
    session.execute(
        update(EventSubmission)
        .where(EventSubmission.approved_event_id == gone)
        .values(approved_event_id=keep)
    )
    session.execute(update(SyncJob).where(SyncJob.event_id == gone).values(event_id=keep))
    session.execute(update(EventAlias).where(EventAlias.event_id == gone).values(event_id=keep))
    pairs = session.scalars(
        select(MergeDismissal).where(
            or_(MergeDismissal.low_id == gone, MergeDismissal.high_id == gone)
        )
    ).all()
    for pair in pairs:
        other = pair.high_id if pair.low_id == gone else pair.low_id
        if other != keep:
            low, high = ordered(keep, other)
            session.merge(MergeDismissal(low_id=low, high_id=high))


def _count_sources(session: Session, event_id: uuid.UUID) -> int:
    """Count the sources of an event."""
    counted = session.scalar(
        select(func.count()).select_from(EventSource).where(EventSource.event_id == event_id)
    )
    return int(counted or 0)
