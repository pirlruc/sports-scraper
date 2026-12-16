"""Scheduled ingestion. Each job name takes its own advisory lock."""

import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from sports_api.adapters import (
    Adapter,
    AdapterNotImplementedError,
    IslandsAdapter,
    ResultDraft,
    build_registry,
)
from sports_api.db import session_scope
from sports_api.httpclient import FetchResult, SafeClient
from sports_api.models import Event, JobTick, RaceDistance, SyncJob
from sports_api.pipeline import run_adapter, store_results
from sports_api.schedule import event_needs_results, kind_is_due, lock_key
from sports_api.settings import Settings, load_settings, validate_settings

Fetcher = Callable[[str], FetchResult]


def try_lock(session: Session, kind: str) -> bool:
    """Take the advisory lock for one job name.

    Args:
        session: Open database session.
        kind: ``events`` or ``results``.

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
        kind: ``events`` or ``results``.
    """
    session.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": lock_key(kind)})


def enqueue_if_due(session: Session, now: datetime) -> None:
    """Queue event and result syncs when their schedule has elapsed.

    Args:
        session: Open database session.
        now: Current clock.
    """
    _enqueue_due(session, "events", now)
    _enqueue_due(session, "results", now)


def _enqueue_due(session: Session, kind: str, now: datetime) -> None:
    """Enqueue due."""
    tick = session.get(JobTick, kind)
    if tick is None:
        tick = JobTick(name=kind, last_started_at=None)
        session.add(tick)
    if not kind_is_due(kind, now, tick.last_started_at):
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
    if kind == "results":
        _run_results(session, adapter, fetcher, now)
        return
    for url in _urls(adapter):
        page, error = _fetch(fetcher, url)
        run_adapter(session, adapter, page, error)


def _run_results(session: Session, adapter: Adapter, fetcher: Fetcher, now: datetime) -> None:
    """Run results."""
    for event in _result_targets(session, adapter, now):
        _store_event_results(session, adapter, fetcher, event)


def _result_targets(session: Session, adapter: Adapter, now: datetime) -> list[Event]:
    """Result targets."""
    chosen: list[Event] = []
    for event in session.scalars(select(Event)).all():
        if _wants_results(event, adapter, now):
            chosen.append(event)
    return chosen


def _wants_results(event: Event, adapter: Adapter, now: datetime) -> bool:
    """Wants results."""
    if not event.results_url or not event_needs_results(event, now):
        return False
    return any(source.source_id == adapter.source_id for source in event.sources)


def _store_event_results(
    session: Session, adapter: Adapter, fetcher: Fetcher, event: Event
) -> None:
    """Store event results."""
    page, error = _fetch(fetcher, event.results_url)
    if error is not None or page is None:
        return
    rows = _parse_results(adapter, page)
    distance = session.scalars(
        select(RaceDistance).where(RaceDistance.event_id == event.id)
    ).first()
    if rows is None or distance is None:
        return
    store_results(session, event, distance, rows, event.results_url)


def _parse_results(adapter: Adapter, page: FetchResult) -> list[ResultDraft] | None:
    """Parse results."""
    try:
        return adapter.results(page)
    except (AdapterNotImplementedError, ValueError):
        return None


def _urls(adapter: Adapter) -> list[str]:
    """Urls."""
    if isinstance(adapter, IslandsAdapter):
        return adapter.urls()
    known = {
        "atrp": "https://atrp.pt/",
        "stopandgo": "https://www.stopandgo.net/",
    }
    found = known.get(adapter.source_id)
    if found is None:
        return [f"https://example.invalid/{adapter.source_id}"]
    return [found]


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
    if not settings.database_url:
        return 0
    registry = build_registry(_islands_path())
    finished = 0
    for kind in ("events", "results"):
        finished += _run_kind(session, fetcher, clock, registry, kind)
    return finished


def _run_kind(
    session: Session,
    fetcher: Fetcher,
    now: datetime,
    registry: dict[str, Adapter],
    kind: str,
) -> int:
    """Run kind."""
    if not try_lock(session, kind):
        return 0
    try:
        _enqueue_due(session, kind, now)
        return _process_kind(session, registry, fetcher, now, kind)
    finally:
        unlock(session, kind)


def _process_kind(
    session: Session,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
    now: datetime,
    kind: str,
) -> int:
    """Process kind."""
    jobs = session.scalars(
        select(SyncJob).where(SyncJob.status == "queued", SyncJob.kind == kind)
    ).all()
    for job in jobs:
        _run_job(session, job, registry, fetcher, now)
        job.status = "done"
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
