"""Scheduled ingestion. Each job name takes its own advisory lock."""

import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path

from sqlalchemy import select, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from sports_api.adapters import Adapter, DiscoveryAdapter, build_registry, is_adapter_disabled
from sports_api.crawl import Fetcher, refresh_event, run_source
from sports_api.db import make_engine, make_session_factory
from sports_api.discovery import run_discovery
from sports_api.discovery_store import cede_to_calendars
from sports_api.httpcache import cached_fetcher
from sports_api.httpclient import SafeClient
from sports_api.models import JobTick, ScrapeRun, SyncJob
from sports_api.pipeline_status import mark_calendar
from sports_api.schedule import Cadence, kind_is_due, lock_key
from sports_api.search_choice import search_provider
from sports_api.settings import Settings, load_settings, validate_settings
from sports_api.syncjobs import CALENDAR_KINDS, LANES

_LOG = logging.getLogger(__name__)


@contextmanager
def job_lock(session: Session, kind: str) -> Iterator[bool]:
    """Hold the advisory lock of one job on a connection of its own.

    The work session commits after each source, which can hand its connection
    back to the pool. A lock taken there would be lost, so it lives elsewhere.

    Args:
        session: Work session. Only its engine is used.
        kind: ``events`` or ``refresh``.

    Yields:
        True when the lock was acquired.
    """
    key = {"key": lock_key(kind)}
    with session.get_bind().engine.connect() as held:
        locked = bool(held.execute(text("SELECT pg_try_advisory_lock(:key)"), key).scalar())
        held.commit()
        try:
            yield locked
        finally:
            if locked:
                held.execute(text("SELECT pg_advisory_unlock(:key)"), key)
                held.commit()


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
    if kind == "discovery":
        session.add(SyncJob(kind="source", source_id="search_discovery", status="queued"))
    else:
        session.add(SyncJob(kind=kind, status="queued"))
    tick.last_started_at = now


_STUCK_AFTER = timedelta(hours=2)


def expire_stuck(session: Session, now: datetime) -> int:
    """Mark jobs and runs left running for more than two hours as errors.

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
    session.execute(
        update(ScrapeRun)
        .where(ScrapeRun.status == "running", ScrapeRun.started_at < cutoff)
        .values(status="failed", error_summary="stuck running", finished_at=now)
    )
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
    """Execute one SyncJob. Each source commits, so a failure keeps the earlier ones."""
    job.status = "running"
    job.started_at = now
    session.commit()
    failures: list[str] = []
    for step in _steps(session, job, registry, fetcher, now, settings):
        try:
            step()
            session.commit()
        except Exception as exc:
            session.rollback()
            _LOG.exception("sync step failed")
            failures.append(str(exc))
    job.status = "error" if failures else "done"
    job.error = "; ".join(failures)
    job.finished_at = datetime.now(UTC)
    session.commit()


def _steps(
    session: Session,
    job: SyncJob,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
    now: datetime,
    settings: Settings | None,
) -> list[Callable[[], None]]:
    """Split a job into steps that can fail on their own."""
    if job.kind not in {*CALENDAR_KINDS, "refresh"}:
        return []
    if job.event_id is not None:
        return [partial(refresh_event, session, job.event_id, registry, fetcher)]
    if job.source_id:
        adapter = registry.get(job.source_id)
        if adapter is None or is_adapter_disabled(adapter):
            return [partial(_refuse_source, job.source_id)]
        return [_read_step(session, adapter, registry, fetcher, now, job.kind, settings)]
    return [
        partial(run_source, session, adapter, fetcher, now, job.kind, settings)
        for adapter in registry.values()
    ]


def _read_step(
    session: Session,
    adapter: Adapter,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
    now: datetime,
    kind: str,
    settings: Settings | None,
) -> Callable[[], None]:
    """Return the step that reads one source. Search discovery has no calendar to read."""
    if isinstance(adapter, DiscoveryAdapter):
        return partial(run_discovery, session, adapter, registry, now, settings or Settings())
    return partial(run_source, session, adapter, fetcher, now, kind, settings)


def _refuse_source(source_id: str) -> None:
    """Fail a job for a source that is unknown or turned off, instead of reading all of them."""
    raise LookupError(f"source is not enabled: {source_id}")


def run_once(
    session: Session,
    settings: Settings,
    fetcher: Fetcher,
    now: datetime | None = None,
    plain: Fetcher | None = None,
) -> int:
    """Enqueue due work and process the queue under the advisory lock.

    Args:
        session: Open database session.
        settings: Used to locate the island watcher file.
        fetcher: URL downloader.
        now: Clock. Defaults to the current UTC time.
        plain: Downloader that stores nothing. Search discovery reads with it.

    Returns:
        Jobs finished. Zero when the lock is held elsewhere.
    """
    clock = now or datetime.now(UTC)
    if not settings.database_url:
        return 0
    registry = build_registry(
        _islands_path(),
        private_noncommercial=settings.scraper_private_noncommercial,
        discovery=DiscoveryAdapter(
            plain or fetcher,
            enabled=settings.search_max_urls_per_run > 0,
            minimum=settings.search_min_confidence,
            search=search_provider(settings),
        ),
    )
    finished = 0
    for kind in LANES:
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
    """Run one kind of job. Without the schedule, only jobs queued by hand run."""
    with job_lock(session, kind) as locked:
        if not locked:
            return 0
        cadence = _cadence(settings)
        if settings is None or settings.schedule_enabled:
            _enqueue_due(session, kind, now, cadence)
            if kind == "events" and not is_adapter_disabled(registry["search_discovery"]):
                _enqueue_due(session, "discovery", now, cadence)
        finished = _process_kind(session, registry, fetcher, now, kind, settings)
        if kind == "events":
            cede_to_calendars(session)
            mark_calendar(session, now, 2 * cadence.events + timedelta(days=1))
        session.commit()
        return finished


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
        select(SyncJob)
        .where(SyncJob.status == "queued", SyncJob.kind.in_(LANES[kind]))
        # Jobs of one tick share a time. The calendars go before discovery.
        .order_by(SyncJob.created_at, SyncJob.kind)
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
            run_once(session, settings, cached_fetcher(session, client), plain=client.fetch)
        except SQLAlchemyError:
            session.rollback()
            _LOG.exception("worker tick failed")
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
