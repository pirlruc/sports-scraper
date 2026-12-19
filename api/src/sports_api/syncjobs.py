"""Jobs that an operator asks for, and the lane of the worker that runs each kind."""

import uuid

from sqlalchemy.orm import Session

from sports_api.adapters_types import SOURCE_IDS
from sports_api.models import SyncJob
from sports_api.present import ApiError

# A lane takes one lock and has one schedule. Every public job kind is in a lane.
LANES: dict[str, tuple[str, ...]] = {
    "events": ("events", "full", "source"),
    "refresh": ("refresh",),
}
CALENDAR_KINDS = LANES["events"]


def queue_job(session: Session, kind: str, source_id: str, event_id: uuid.UUID | None) -> SyncJob:
    """Queue a job that the worker can run.

    Args:
        session: Open database session.
        kind: Job kind from the public list.
        source_id: Source to read, or blank for all of them.
        event_id: Event to read again, or None.

    Returns:
        The stored job.

    Raises:
        ApiError: The kind or the source does not exist, or ``source`` came without a source.
    """
    if not any(kind in kinds for kinds in LANES.values()):
        raise ApiError(400, "bad_kind", "kind must be full, source, events, or refresh")
    if source_id not in ("", *SOURCE_IDS) or (kind == "source" and source_id == ""):
        raise ApiError(400, "unknown_source", "source_id is not a known source")
    job = SyncJob(kind=kind, source_id=source_id, event_id=event_id, status="queued")
    session.add(job)
    session.commit()
    return job
