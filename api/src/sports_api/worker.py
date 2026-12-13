"""Scheduled ingestion. One advisory lock covers a process tick."""

import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from sports_api.adapters import Adapter, build_registry
from sports_api.db import session_scope
from sports_api.httpclient import FetchResult, SafeClient
from sports_api.models import Event, JobTick, SyncJob
from sports_api.pipeline import results_are_stable, run_adapter
from sports_api.settings import Settings, load_settings, validate_settings

LOCK_KEY = 814001
Fetcher = Callable[[str], FetchResult]
EVENTS_EVERY = timedelta(hours=20)
RESULTS_EVERY = timedelta(minutes=50)


def try_lock(session: Session) -> bool:
    """Take the worker lock when no other session holds it.

    Args:
        session: Open database session.

    Returns:
        True when this session acquired the lock.
    """
    locked = session.execute(text("SELECT pg_try_advisory_lock(:key)"), {"key": LOCK_KEY}).scalar()
    return bool(locked)


def unlock(session: Session) -> None:
    """Release the worker lock.

    Args:
        session: The session that acquired the lock.
    """
    session.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": LOCK_KEY})


def enqueue_if_due(session: Session, now: datetime) -> None:
    """Queue event and result syncs when their interval has elapsed.

    Args:
        session: Open database session.
        now: Current clock.
    """
    _enqueue_due(session, "events", now, EVENTS_EVERY)
    _enqueue_due(session, "results", now, RESULTS_EVERY)


def _enqueue_due(session: Session, kind: str, now: datetime, interval: timedelta) -> None:
    """Enqueue due."""
    tick = session.get(JobTick, kind)
    if tick is None:
        tick = JobTick(name=kind, last_started_at=None)
        session.add(tick)
    if tick.last_started_at is not None and now - tick.last_started_at < interval:
        return
    session.add(SyncJob(kind=kind, status="queued"))
    tick.last_started_at = now


def process_queue(
    session: Session,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
    now: datetime,
) -> int:
    """Run queued jobs.

    Args:
        session: Open database session.
        registry: Source adapters.
        fetcher: URL downloader.
        now: Clock used for the results stability window.

    Returns:
        The number of jobs finished.
    """
    jobs = session.scalars(select(SyncJob).where(SyncJob.status == "queued")).all()
    for job in jobs:
        _run_job(session, job, registry, fetcher, now)
        job.status = "done"
    return len(jobs)


def _run_job(
    session: Session,
    job: SyncJob,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
    now: datetime,
) -> None:
    """Run job."""
    chosen = (
        [registry[job.source_id]]
        if job.source_id and job.source_id in registry
        else list(registry.values())
    )
    for adapter in chosen:
        _run_one(session, adapter, fetcher, now, job.kind)


def _run_one(
    session: Session, adapter: Adapter, fetcher: Fetcher, now: datetime, kind: str
) -> None:
    """Run one."""
    if kind == "results" and _results_idle(session, now):
        return
    for url in _urls(adapter):
        page, error = _fetch(fetcher, url)
        run_adapter(session, adapter, page, error)


def _results_idle(session: Session, now: datetime) -> bool:
    """Results idle."""
    events = session.scalars(select(Event)).all()
    if not events:
        return False
    return all(results_are_stable(event, now) for event in events)


def _urls(adapter: Adapter) -> list[str]:
    """Urls."""
    if adapter.source_id == "islands" and hasattr(adapter, "urls"):
        return list(adapter.urls())
    known = {
        "atrp": "https://atrp.pt/",
        "stopandgo": "https://www.stopandgo.net/",
    }
    return [known.get(adapter.source_id, f"https://example.invalid/{adapter.source_id}")]


def _fetch(fetcher: Fetcher, url: str) -> tuple[FetchResult | None, Exception | None]:
    """Fetch."""
    try:
        return fetcher(url), None
    except Exception as exc:
        return None, exc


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
    if not try_lock(session):
        return 0
    try:
        enqueue_if_due(session, clock)
        if not settings.database_url:
            return 0
        registry = build_registry(_islands_path())
        return process_queue(session, registry, fetcher, clock)
    finally:
        unlock(session)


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


def client_fetcher(client: SafeClient) -> Fetcher:
    """Adapt a safe client to the worker fetcher.

    Args:
        client: Address-checked HTTP client.

    Returns:
        A fetcher that reads the response body.
    """

    def fetch(url: str) -> FetchResult:
        """Fetch."""
        return client.fetch(url)

    return fetch


def _islands_path() -> Path:
    """Islands path."""
    return Path(__file__).with_name("islands.yml")


def serve(
    settings: Settings,
    sleep: Callable[[float], None],
    stop: Callable[[], bool],
) -> None:
    """Run ticks until stop is true.

    Args:
        settings: Process settings.
        sleep: Wait between ticks.
        stop: Returns true when the loop should end.
    """
    client = SafeClient(settings)

    def tick() -> None:
        """Tick."""
        with session_scope(settings) as session:
            run_once(session, settings, client_fetcher(client))
            session.commit()

    try:
        run_forever(tick, sleep, stop)
    finally:
        client.close()


def main() -> None:
    """Run the worker until the process is stopped."""
    settings = load_settings()
    validate_settings(settings)
    serve(settings, time.sleep, lambda: False)


if __name__ == "__main__":
    main()
