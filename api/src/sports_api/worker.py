"""Scheduled ingestion. Each job name takes its own advisory lock."""

import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from sports_api.adapters import Adapter, build_registry
from sports_api.crawl import Fetcher, refresh_event, run_source
from sports_api.db import make_engine, make_session_factory
from sports_api.httpcache import cached_fetcher
from sports_api.httpclient import SafeClient
from sports_api.models import JobTick, SyncJob
from sports_api.pipeline_status import mark_calendar
from sports_api.schedule import Cadence, kind_is_due, lock_key
from sports_api.settings import Settings, load_settings, validate_settings


def try_lock(session: Session, kind: str) -> bool:
    """Take the advisory lock for one job name.

    Args:
        session: Open database session.
        kind: ``events`` or ``refresh``.

    Returns:
        True when this session acquired the lock.
    """
    locked = session.execute(
        text("SELECT pg_try_advisory_lock(:key)"), {"key": lock_key(kind)}
    ).scalar()
    return bool(locked)


def unlock(session: Session, kind: str) -> None:
    """Release the advisory lock for one job name.

    Args:
        session: The session that acquired the lock.
        kind: ``events`` or ``refresh``.
    """
    session.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": lock_key(kind)})


def enqueue_if_due(session: Session, now: datetime, cadence: Cadence | None = None) -> None:
    """Queue each scheduled job whose interval has elapsed.

    Args:
        session: Open database session.
        now: Current clock.
        cadence: Job intervals.
    """
    _enqueue_due(session, "events", now, cadence)
    _enqueue_due(session, "refresh", now, cadence)


def _enqueue_due(
    session: Session, kind: str, now: datetime, cadence: Cadence | None = None
) -> None:
    """Enqueue due."""
    tick = session.get(JobTick, kind)
    if tick is None:
        tick = JobTick(name=kind, last_started_at=None)
        session.add(tick)
    if not kind_is_due(kind, now, tick.last_started_at, cadence):
        return
    session.add(SyncJob(kind=kind, status="queued"))
    tick.last_started_at = now


_STUCK_AFTER = timedelta(hours=2)


def expire_stuck(session: Session, now: datetime) -> int:
    """Mark jobs left running for more than two hours as errors.

    Args:
        session: Open database session.
        now: Clock.

    Returns:
        How many jobs were expired.
    """
    cutoff = now - _STUCK_AFTER
    rows = session.scalars(
        select(SyncJob).where(
            SyncJob.status == "running",
            SyncJob.started_at.is_not(None),
            SyncJob.started_at < cutoff,
        )
    ).all()
    for job in rows:
        job.status = "error"
        job.error = "stuck running"
        job.finished_at = now
    return len(rows)


def process_queue(
    session: Session,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
    now: datetime,
    settings: Settings | None = None,
) -> int:
    """Run queued jobs.

    Args:
        session: Open database session.
        registry: Source adapters.
        fetcher: URL downloader.
        now: Clock.
        settings: Optional settings for LLM document enrichment.

    Returns:
        The number of jobs finished.
    """
    expire_stuck(session, now)
    jobs = session.scalars(select(SyncJob).where(SyncJob.status == "queued")).all()
    for job in jobs:
        _execute_job(session, job, registry, fetcher, now, settings)
    return len(jobs)


def _execute_job(
    session: Session,
    job: SyncJob,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
    now: datetime,
    settings: Settings | None = None,
) -> None:
    """Execute one SyncJob with error boundary."""
    job.status = "running"
    job.started_at = now
    session.flush()
    try:
        with session.begin_nested():
            _run_job(session, job, registry, fetcher, now, settings)
    except Exception as exc:
        job.status = "error"
        job.error = str(exc)
        job.finished_at = now
        session.flush()
        return
    job.status = "done"
    job.finished_at = now
    session.flush()


def _run_job(
    session: Session,
    job: SyncJob,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
    now: datetime,
    settings: Settings | None = None,
) -> None:
    """Run job."""
    if job.kind not in {"events", "refresh"}:
        return
    if job.event_id is not None:
        refresh_event(session, job.event_id, registry, fetcher)
        return
    chosen = (
        [registry[job.source_id]]
        if job.source_id and job.source_id in registry
        else list(registry.values())
    )
    for adapter in chosen:
        run_source(session, adapter, fetcher, now, job.kind, settings)


def run_once(
    session: Session, settings: Settings, fetcher: Fetcher, now: datetime | None = None
) -> int:
    """Enqueue due work and process the queue under the advisory lock.

    Args:
        session: Open database session.
        settings: Used to locate the island watcher file.
        fetcher: URL downloader.
        now: Clock. Defaults to the current UTC time.

    Returns:
        Jobs finished. Zero when the lock is held elsewhere.
    """
    clock = now or datetime.now(UTC)
    if not settings.database_url:
        return 0
    registry = build_registry(
        _islands_path(), private_noncommercial=settings.scraper_private_noncommercial
    )
    finished = 0
    for kind in ("events", "refresh"):
        finished += _run_kind(session, fetcher, clock, registry, kind, settings)
    return finished


def _run_kind(
    session: Session,
    fetcher: Fetcher,
    now: datetime,
    registry: dict[str, Adapter],
    kind: str,
    settings: Settings | None = None,
) -> int:
    """Run kind."""
    if not try_lock(session, kind):
        return 0
    try:
        _enqueue_due(session, kind, now, _cadence(settings))
        finished = _process_kind(session, registry, fetcher, now, kind, settings)
        if kind == "events":
            mark_calendar(session, now)
        return finished
    finally:
        unlock(session, kind)


def _cadence(settings: Settings | None) -> Cadence:
    """Read the job intervals from settings."""
    if settings is None:
        return Cadence()
    return Cadence(
        events=timedelta(hours=settings.sync_interval_hours),
        refresh=timedelta(hours=settings.refresh_interval_hours),
    )


def _process_kind(
    session: Session,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
    now: datetime,
    kind: str,
    settings: Settings | None = None,
) -> int:
    """Process kind."""
    expire_stuck(session, now)
    jobs = session.scalars(
        select(SyncJob).where(SyncJob.status == "queued", SyncJob.kind == kind)
    ).all()
    for job in jobs:
        _execute_job(session, job, registry, fetcher, now, settings)
    return len(jobs)


def run_forever(
    tick: Callable[[], None], sleep: Callable[[float], None], stop: Callable[[], bool]
) -> None:
    """Call the tick until stop is true.

    Args:
        tick: One worker iteration.
        sleep: Wait between ticks.
        stop: Returns true when the loop should end.
    """
    while not stop():
        tick()
        sleep(60)


def _islands_path() -> Path:
    """Islands path."""
    return Path(__file__).with_name("islands.yml")


def serve(
    settings: Settings,
    sleep: Callable[[float], None],
    stop: Callable[[], bool],
) -> None:
    """Run ticks until stop is true, reusing a single database engine.

    Args:
        settings: Process settings.
        sleep: Wait between ticks.
        stop: Returns true when the loop should end.
    """
    client = SafeClient(settings)
    engine = make_engine(settings)
    factory = make_session_factory(engine)

    def tick() -> None:
        """Tick."""
        session = factory()
        try:
            run_once(session, settings, cached_fetcher(session, client))
            session.commit()
        finally:
            session.close()

    try:
        run_forever(tick, sleep, stop)
    finally:
        engine.dispose()
        client.close()


def main() -> None:
    """Run the worker until the process is stopped."""
    settings = load_settings()
    validate_settings(settings)
    serve(settings, time.sleep, lambda: False)


if __name__ == "__main__":
    main()
