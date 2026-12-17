"""Health totals for the explorer."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sports_api.models import Event, ScrapeRun, SyncJob
from sports_api.schema_health import HealthOut, SourceHealthOut


def health_report(session: Session) -> HealthOut:
    """Count events and the latest successful scrape of each source.

    Args:
        session: Open database session.

    Returns:
        The health payload. ``last_full_sync`` is the newest finished events job.
    """
    session.execute(select(1))
    latest = _latest_success(session)
    total = session.scalar(select(func.count()).select_from(Event))
    return HealthOut(
        database="ok",
        adapters={key: _stamp(run) for key, run in latest.items()},
        events_total=int(total or 0),
        last_full_sync=_full_sync(session),
        sources={
            key: SourceHealthOut(last_success=_stamp(run), events_seen=run.events_seen)
            for key, run in latest.items()
        },
    )


def _latest_success(session: Session) -> dict[str, ScrapeRun]:
    """Latest success."""
    runs = session.scalars(select(ScrapeRun).order_by(ScrapeRun.started_at.desc())).all()
    latest: dict[str, ScrapeRun] = {}
    for run in runs:
        if run.status == "success" and run.source_id not in latest:
            latest[run.source_id] = run
    return latest


def _full_sync(session: Session) -> str | None:
    """Full sync."""
    job = session.scalars(
        select(SyncJob)
        .where(SyncJob.kind == "events", SyncJob.status == "done")
        .order_by(SyncJob.finished_at.desc())
    ).first()
    if job is None or job.finished_at is None:
        return None
    return job.finished_at.isoformat()


def _stamp(run: ScrapeRun) -> str:
    """Stamp."""
    if run.finished_at is None:
        return ""
    return run.finished_at.isoformat()
