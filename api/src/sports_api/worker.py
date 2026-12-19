"""Scheduled ingestion. Each job name takes its own advisory lock."""

import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from sports_api.adapters import (
    PAGE_CAP,
    AcorrerAdapter,
    Adapter,
    AMinhaCorridaAdapter,
    AtrpAdapter,
    EventDraft,
    FpAtletismoAdapter,
    IslandsAdapter,
    Lap2GoAdapter,
    PortugalRunningAdapter,
    RecordePessoalAdapter,
    TrilhoPerdidoAdapter,
    XistarcaAdapter,
    build_registry,
    is_adapter_disabled,
    page_urls,
)
from sports_api.db import make_engine, make_session_factory
from sports_api.httpclient import DENY_HOSTS, FetchResult, SafeClient
from sports_api.llm import enrich_event_from_document
from sports_api.models import Event, EventSource, JobTick, SyncJob
from sports_api.pipeline import run_adapter, upsert_event
from sports_api.pipeline_status import mark_calendar
from sports_api.schedule import kind_is_due, lock_key
from sports_api.settings import Settings, load_settings, validate_settings

Fetcher = Callable[[str], FetchResult]

_DETAIL_ADAPTERS = (
    AtrpAdapter,
    IslandsAdapter,
    Lap2GoAdapter,
    TrilhoPerdidoAdapter,
    RecordePessoalAdapter,
    XistarcaAdapter,
    FpAtletismoAdapter,
    PortugalRunningAdapter,
    AMinhaCorridaAdapter,
    AcorrerAdapter,
)

_ENTRY_URLS: dict[str, str] = {
    "atrp": "https://atrp.pt/provas/?ical=1",
    "lap2go": "https://lap2go.com/pt/event/list",
    "trilhoperdido": "https://www.trilhoperdido.com/eventos",
    "recordepessoal": "https://www.recordepessoal.pt/eventos",
    "xistarca": "https://xistarca.pt/eventos/",
    "fpatletismo": "https://fpatletismo.pt/calendario/",
    "portugal_running": "https://www.portugalrunning.com/eventos/",
    "aminhacorrida": "https://aminhacorrida.pt/calendario/",
    "acorrer": "https://acorrer.pt/eventos",
}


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
        _refresh_event(session, job.event_id, registry, fetcher)
        return
    chosen = (
        [registry[job.source_id]]
        if job.source_id and job.source_id in registry
        else list(registry.values())
    )
    for adapter in chosen:
        _run_one(session, adapter, fetcher, now, job.kind, settings)


def _refresh_event(
    session: Session,
    event_id: uuid.UUID,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
) -> None:
    """Refresh one event's known source URLs."""
    sources = session.scalars(select(EventSource).where(EventSource.event_id == event_id)).all()
    for src in sources:
        _refresh_one_source(session, src, registry, fetcher)


def _refresh_one_source(
    session: Session,
    src: EventSource,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
) -> None:
    """Refresh one EventSource row when its adapter and host are allowed."""
    adapter = registry.get(src.source_id)
    if adapter is None or _adapter_disabled(adapter) or not src.source_url:
        return
    if _host_denied(src.source_url):
        return
    page, error = _fetch(fetcher, src.source_url)
    if error is not None or page is None:
        return
    drafts = adapter.discover(page)
    if drafts:
        upsert_event(session, drafts[0])


def _adapter_disabled(adapter: Adapter) -> bool:
    """Return True when an adapter must not perform HTTP fetches."""
    return is_adapter_disabled(adapter)


def _host_denied(url: str) -> bool:
    """Return True when the URL host is in ``DENY_HOSTS``."""
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    return host in DENY_HOSTS


def _run_one(
    session: Session,
    adapter: Adapter,
    fetcher: Fetcher,
    now: datetime,
    kind: str,
    settings: Settings | None = None,
) -> None:
    """Run one."""
    if _adapter_disabled(adapter):
        return
    within_days = 60 if kind == "refresh" else None
    for url in _urls(adapter):
        if _host_denied(url):
            continue
        page, error = _fetch(fetcher, url)
        run_adapter(session, adapter, page, error, within_days=within_days, now=now)
        if page is not None:
            _enrich(session, adapter, fetcher, page, within_days, now, settings)


def _urls(adapter: Adapter) -> list[str]:
    """Urls."""
    if isinstance(adapter, IslandsAdapter):
        return adapter.urls()[:PAGE_CAP]
    found = _ENTRY_URLS.get(adapter.source_id)
    if found is None:
        return []
    return page_urls(found, 1)


def _enrich(
    session: Session,
    adapter: Adapter,
    fetcher: Fetcher,
    page: FetchResult,
    within_days: int | None,
    now: datetime,
    settings: Settings | None = None,
) -> None:
    """Fetch at most one detail page per listed event inside the window."""
    if not isinstance(adapter, _DETAIL_ADAPTERS):
        return
    fetched_count = 0
    for draft in adapter.discover(page):
        if fetched_count >= PAGE_CAP:
            return
        if not _in_window(draft, within_days, now):
            continue
        if _save_detail(session, adapter, fetcher, page, draft, settings):
            fetched_count += 1


def _save_detail(
    session: Session,
    adapter: Adapter,
    fetcher: Fetcher,
    page: FetchResult,
    draft: EventDraft,
    settings: Settings | None = None,
) -> bool:
    """Save detail."""
    url = draft.source_url
    if not url or url == page.url or _host_denied(url) or not isinstance(adapter, _DETAIL_ADAPTERS):
        return False
    fetched, error = _fetch(fetcher, url)
    if error is not None or fetched is None:
        return True
    _upsert_detail_page(session, adapter, fetched, fetcher, settings)
    return True


def _upsert_detail_page(
    session: Session,
    adapter: Adapter,
    fetched: FetchResult,
    fetcher: Fetcher,
    settings: Settings | None,
) -> None:
    """Parse, upsert, and enrich one detail page without aborting the loop."""
    if not isinstance(adapter, _DETAIL_ADAPTERS):
        return
    try:
        richer = adapter.detail(fetched)
        if richer is not None:
            with session.begin_nested():
                saved = upsert_event(session, richer)
                if settings is not None:
                    _enrich_event_docs(session, saved, fetched.body, fetcher, settings)
    except Exception:
        return


def _enrich_event_docs(
    session: Session,
    event: Event,
    detail_body: bytes,
    fetcher: Fetcher,
    settings: Settings,
) -> None:
    """Run deterministic and optional LLM enrichment on detail and regulamento docs."""
    enrich_event_from_document(session, event, detail_body, settings)
    reg_url = event.regulamento_url
    if reg_url and not _host_denied(reg_url):
        reg_page, err = _fetch(fetcher, reg_url)
        if err is None and reg_page is not None:
            enrich_event_from_document(session, event, reg_page.body, settings)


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
        _enqueue_due(session, kind, now)
        finished = _process_kind(session, registry, fetcher, now, kind, settings)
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
            run_once(session, settings, client_fetcher(client))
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
