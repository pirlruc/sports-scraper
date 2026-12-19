"""Fetch one source: its calendar pages, detail pages, and linked documents."""

import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from urllib.parse import urlparse

from sqlalchemy import select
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
    is_adapter_disabled,
    page_urls,
)
from sports_api.httpclient import FetchResult, HttpStatusError, host_is_denied
from sports_api.llm import enrich_event_from_document
from sports_api.models import Event, EventSource
from sports_api.pipeline import run_adapter, upsert_event
from sports_api.settings import Settings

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


def refresh_event(
    session: Session,
    event_id: uuid.UUID,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
) -> None:
    """Refresh one event's known source URLs.

    Args:
        session: Open database session.
        event_id: Stored event.
        registry: Source adapters.
        fetcher: URL downloader.
    """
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
    """Return True when the URL host or a parent domain is denied."""
    return host_is_denied(urlparse(url).hostname or "")


def run_source(
    session: Session,
    adapter: Adapter,
    fetcher: Fetcher,
    now: datetime,
    kind: str,
    settings: Settings | None = None,
) -> None:
    """Fetch one source's calendar and its detail pages.

    Args:
        session: Open database session.
        adapter: Source adapter.
        fetcher: URL downloader.
        now: Clock.
        kind: ``events`` or ``refresh``.
        settings: Optional settings for document enrichment.
    """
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
    """Fetch a document. Anything but a 200 is an error, never a page to parse."""
    try:
        page = fetcher(url)
    except Exception as exc:
        return None, exc
    if page.status_code != 200:
        return None, HttpStatusError(f"{url}: HTTP {page.status_code}")
    return page, None
