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
        The health payload. ``last_full_sync`` is the newest finished job that read every source.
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
            key: SourceHealthOut(
                last_success=_stamp(run),
                events_seen=run.events_seen,
                events_new=run.events_new,
                raw_cards_found=run.raw_cards_found,
                pages_fetched=run.pages_fetched,
            )
            for key, run in latest.items()
        },
    )


def _latest_success(session: Session) -> dict[str, ScrapeRun]:
    """Return the newest successful run per source using PostgreSQL DISTINCT ON."""
    stmt = (
        select(ScrapeRun)
        .where(ScrapeRun.status == "success")
        .distinct(ScrapeRun.source_id)
        .order_by(ScrapeRun.source_id, ScrapeRun.finished_at.desc().nullslast())
    )
    return {run.source_id: run for run in session.scalars(stmt).all()}


def _full_sync(session: Session) -> str | None:
    """Full sync."""
    job = session.scalars(
        select(SyncJob)
        .where(
            SyncJob.kind.in_(("events", "full")),
            SyncJob.source_id == "",
            SyncJob.status == "done",
        )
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
