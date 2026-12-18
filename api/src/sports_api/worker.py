"""Scheduled ingestion. Each job name takes its own advisory lock."""

import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from sports_api.adapters import (
    PAGE_CAP,
    Adapter,
    AtrpAdapter,
    EventDraft,
    IslandsAdapter,
    build_registry,
    page_urls,
)
from sports_api.db import session_scope
from sports_api.httpclient import FetchResult, SafeClient
from sports_api.models import JobTick, SyncJob
from sports_api.pipeline import run_adapter, upsert_event
from sports_api.pipeline_status import mark_calendar
from sports_api.schedule import kind_is_due, lock_key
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
    """Queue the daily event sync when its schedule has elapsed.

    Args:
        session: Open database session.
        now: Current clock.
    """
    _enqueue_due(session, "events", now)
    _enqueue_due(session, "refresh", now)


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
    expire_stuck(session, now)
    jobs = session.scalars(select(SyncJob).where(SyncJob.status == "queued")).all()
    for job in jobs:
        job.status = "running"
        job.started_at = now
        _run_job(session, job, registry, fetcher, now)
        job.status = "done"
        job.finished_at = now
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
    session: Session, adapter: Adapter, fetcher: Fetcher, _now: datetime, kind: str
) -> None:
    """Run one."""
    if kind not in {"events", "refresh"}:
        return
    within_days = 60 if kind == "refresh" else None
    for url in _urls(adapter):
        page, error = _fetch(fetcher, url)
        run_adapter(session, adapter, page, error, within_days=within_days, now=_now)
        _enrich(session, adapter, fetcher, page, within_days, _now)


def _urls(adapter: Adapter) -> list[str]:
    """Urls."""
    if isinstance(adapter, IslandsAdapter):
        return adapter.urls()[:PAGE_CAP]
    known = {
        "atrp": "https://atrp.pt/provas/?ical=1",
        "stopandgo": "https://www.stopandgo.net/",
    }
    found = known.get(adapter.source_id)
    if found is None:
        return page_urls(f"https://example.invalid/{adapter.source_id}", 1)
    return page_urls(found, 1)


def _enrich(
    session: Session,
    adapter: Adapter,
    fetcher: Fetcher,
    page: FetchResult | None,
    within_days: int | None,
    now: datetime,
) -> None:
    """Fetch at most one detail page per listed event, up to the page cap."""
    if not isinstance(adapter, AtrpAdapter) or page is None:
        return
    fetched_count = 0
    for draft in adapter.discover(page):
        if fetched_count >= PAGE_CAP:
            return
        if _save_detail(session, adapter, fetcher, page, draft, within_days, now):
            fetched_count += 1


def _save_detail(
    session: Session,
    adapter: AtrpAdapter,
    fetcher: Fetcher,
    page: FetchResult,
    draft: EventDraft,
    within_days: int | None,
    now: datetime,
) -> bool:
    """Save detail."""
    url = draft.source_url
    if not url or url == page.url:
        return False
    fetched, error = _fetch(fetcher, url)
    if error is not None or fetched is None:
        return True
    richer = adapter.detail(fetched)
    if richer is None or not _in_window(richer, within_days, now):
        return True
    upsert_event(session, richer)
    return True


def _in_window(draft: EventDraft, within_days: int | None, now: datetime) -> bool:
    """In window."""
    if within_days is None:
        return True
    end = now.date() + timedelta(days=within_days)
    return now.date() <= draft.start_date <= end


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
    for kind in ("events", "refresh"):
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
        finished = _process_kind(session, registry, fetcher, now, kind)
        if kind == "events":
            mark_calendar(session, now)
        return finished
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
    expire_stuck(session, now)
    jobs = session.scalars(
        select(SyncJob).where(SyncJob.status == "queued", SyncJob.kind == kind)
    ).all()
    for job in jobs:
        job.status = "running"
        job.started_at = now
        _run_job(session, job, registry, fetcher, now)
        job.status = "done"
        job.finished_at = now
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
