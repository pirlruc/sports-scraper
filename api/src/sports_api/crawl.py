"""Fetch one source: its calendar pages, detail pages, and linked documents."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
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
from sports_api.httpcache import due_first
from sports_api.httpclient import FetchResult, HttpStatusError, host_is_denied
from sports_api.llm import LlmBudgetError, LlmError, enrich_event_from_document
from sports_api.models import Event, EventSource
from sports_api.models_ops import ScrapeRun
from sports_api.pipeline import (
    add_run_error,
    close_run,
    ingest_page,
    open_run,
    upsert_event,
)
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


# A refresh looks at races this many days ahead.
REFRESH_DAYS = 60
# A race this close is read again daily, any other race weekly.
_NEAR_DAYS = 30
_NEAR_AGE = timedelta(hours=20)
_FAR_AGE = timedelta(days=7)


@dataclass
class Crawl:
    """What every step of one source scrape needs."""

    session: Session
    adapter: Adapter
    fetcher: Fetcher
    now: datetime
    run: ScrapeRun
    settings: Settings | None = None

    def fetch(self, url: str) -> FetchResult | None:
        """Fetch a linked page. A failure is recorded on the run.

        Args:
            url: Absolute URL.

        Returns:
            The page, or None when it cannot be read.
        """
        page, error = _fetch(self.fetcher, url)
        if error is not None:
            self.fail(url, error)
        return page

    def fail(self, where: str, error: Exception) -> None:
        """Record one failure on the run.

        Args:
            where: URL or identifier that failed.
            error: The failure.
        """
        text = str(error)
        add_run_error(self.session, self.run, text if where in text else f"{where}: {text}")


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
    if adapter is None or is_adapter_disabled(adapter) or not src.source_url:
        return
    if _host_denied(src.source_url):
        return
    page, error = _fetch(fetcher, src.source_url)
    if error is not None or page is None:
        return
    draft = _draft_for(adapter, page, src.external_id)
    if draft is not None:
        upsert_event(session, draft)


def _draft_for(adapter: Adapter, page: FetchResult, external_id: str) -> EventDraft | None:
    """Return the draft of one known event from its source page.

    The page may be a calendar that lists many events, so only the entry with
    the same identifier counts. Otherwise the page is read as an event page.
    """
    for listed in adapter.discover(page):
        if listed.external_id == external_id:
            return listed
    if not isinstance(adapter, _DETAIL_ADAPTERS):
        return None
    found = adapter.detail(page)
    return None if found is None else replace(found, external_id=external_id)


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
    """Fetch one source's calendar and its detail pages, committing as it goes.

    Args:
        session: Open database session.
        adapter: Source adapter.
        fetcher: URL downloader.
        now: Clock.
        kind: ``events`` or ``refresh``.
        settings: Optional settings for document enrichment.
    """
    if is_adapter_disabled(adapter):
        return
    crawl = Crawl(session, adapter, fetcher, now, open_run(session, adapter.source_id), settings)
    session.commit()
    within_days = REFRESH_DAYS if kind == "refresh" else None
    listed: list[EventDraft] = []
    failure = ""
    for url in _urls(adapter):
        drafts, problem = _read_calendar(crawl, url, within_days)
        listed.extend(drafts)
        failure = failure or problem
        session.commit()
    _read_details(crawl, listed)
    close_run(crawl.run, "" if crawl.run.pages_fetched else failure or "no calendar page")
    session.commit()


def _read_calendar(crawl: Crawl, url: str, within_days: int | None) -> tuple[list[EventDraft], str]:
    """Store the events of one calendar page. Return them and any failure."""
    if _host_denied(url):
        return [], f"{url}: host is denied"
    page, error = _fetch(crawl.fetcher, url)
    if page is not None:
        try:
            with crawl.session.begin_nested():
                drafts = ingest_page(
                    crawl.session,
                    crawl.run,
                    crawl.adapter,
                    page,
                    within_days=within_days,
                    now=crawl.now,
                )
            return drafts, ""
        except Exception as exc:
            error = exc
    problem = error or HttpStatusError(f"{url}: no page")
    crawl.fail(url, problem)
    return [], str(problem)


def _urls(adapter: Adapter) -> list[str]:
    """Urls."""
    if isinstance(adapter, IslandsAdapter):
        return adapter.urls()[:PAGE_CAP]
    found = _ENTRY_URLS.get(adapter.source_id)
    if found is None:
        return []
    return page_urls(found, 1)


def _read_details(crawl: Crawl, listed: list[EventDraft]) -> None:
    """Read the event pages that are due, oldest first, up to the cap."""
    if not isinstance(crawl.adapter, _DETAIL_ADAPTERS):
        return
    by_url = _detail_targets(crawl, listed)
    fresh_since = {url: _fresh_since(draft, crawl.now) for url, draft in by_url.items()}
    cap = crawl.settings.detail_page_cap if crawl.settings is not None else PAGE_CAP
    for url in due_first(crawl.session, list(by_url), fresh_since)[:cap]:
        page = crawl.fetch(url)
        if page is not None:
            _store_detail(crawl, page, by_url[url])
        crawl.session.commit()


def _detail_targets(crawl: Crawl, listed: list[EventDraft]) -> dict[str, EventDraft]:
    """Map each event page worth reading to its calendar entry."""
    calendars = set(_urls(crawl.adapter))
    return {
        draft.source_url: draft
        for draft in listed
        if draft.source_url not in calendars and _wants_detail(draft, crawl.now)
    }


def _wants_detail(draft: EventDraft, now: datetime) -> bool:
    """Return whether a listed event has a page worth reading. Past races do not."""
    return (
        bool(draft.source_url)
        and draft.start_date >= now.date()
        and not _host_denied(draft.source_url)
    )


def _fresh_since(draft: EventDraft, now: datetime) -> datetime:
    """Return the instant after which an earlier read of the page still counts."""
    near = draft.start_date <= now.date() + timedelta(days=_NEAR_DAYS)
    return now - (_NEAR_AGE if near else _FAR_AGE)


def _store_detail(crawl: Crawl, page: FetchResult, listed: EventDraft) -> None:
    """Merge one event page into its listed event, then read its documents."""
    if not isinstance(crawl.adapter, _DETAIL_ADAPTERS):
        return
    try:
        richer = crawl.adapter.detail(page)
        if richer is None:
            return
        with crawl.session.begin_nested():
            saved = upsert_event(crawl.session, merge_detail(listed, richer))
    except Exception as exc:
        crawl.fail(listed.source_url, exc)
        return
    if crawl.settings is not None:
        _enrich_event_docs(crawl, saved, page)


def merge_detail(listed: EventDraft, richer: EventDraft) -> EventDraft:
    """Combine a calendar entry with its event page.

    The calendar entry identifies the event. The page adds what the entry lacks.
    The page text is long, so it never decides the name, date, type, or youth flag.

    Args:
        listed: Draft from the calendar.
        richer: Draft from the event page.

    Returns:
        One draft under the calendar's identity.
    """
    return replace(
        richer,
        external_id=listed.external_id,
        source_url=listed.source_url,
        name=listed.name,
        start_date=listed.start_date,
        end_date=richer.end_date or listed.end_date,
        event_type=listed.event_type,
        sub_discipline=listed.sub_discipline,
        is_youth=listed.is_youth,
        region=listed.region if listed.municipality else richer.region,
        municipality=listed.municipality or richer.municipality,
        district=listed.district or richer.district,
        certifications=sorted({*listed.certifications, *richer.certifications}),
    )


def _enrich_event_docs(crawl: Crawl, event: Event, page: FetchResult) -> None:
    """Read the event page and its regulamento by rules and the optional LLM."""
    _enrich_one(crawl, event, page.url, page.body)
    reg_url = event.regulamento_url
    if reg_url and not _host_denied(reg_url):
        regulamento = crawl.fetch(reg_url)
        if regulamento is not None:
            _enrich_one(crawl, event, reg_url, regulamento.body)


def _enrich_one(crawl: Crawl, event: Event, url: str, body: bytes) -> None:
    """Read one document. A model failure keeps what the rules found."""
    if crawl.settings is None:
        return
    failure: Exception | None = None
    try:
        with crawl.session.begin_nested():
            try:
                enrich_event_from_document(crawl.session, event, url, body, crawl.settings)
            except LlmError as exc:
                failure = exc
    except Exception as exc:
        failure = exc
    if isinstance(failure, LlmBudgetError):
        add_run_error(crawl.session, crawl.run, str(failure))
    elif failure is not None:
        crawl.fail(url, failure)


def _fetch(fetcher: Fetcher, url: str) -> tuple[FetchResult | None, Exception | None]:
    """Fetch a document. Anything but a 200 is an error, never a page to parse."""
    try:
        page = fetcher(url)
    except Exception as exc:
        return None, exc
    if page.status_code != 200:
        return None, HttpStatusError(f"{url}: HTTP {page.status_code}")
    return page, None
