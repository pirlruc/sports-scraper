"""Fetch one source: its calendar pages, detail pages, and linked documents."""

import uuid
from dataclasses import replace
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters import Adapter, EventDraft, is_adapter_disabled
from sports_api.crawl_context import Crawl, Fetcher, fetch_page, url_is_denied
from sports_api.crawl_detail import read_details
from sports_api.crawl_sources import calendar_urls, read_event_page
from sports_api.httpclient import FetchResult, HttpStatusError
from sports_api.models import EventSource
from sports_api.pipeline import close_run, ingest_page, open_run, upsert_event
from sports_api.settings import Settings

__all__ = ["Fetcher", "refresh_event", "run_source"]

# A refresh looks at races this many days ahead.
REFRESH_DAYS = 60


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
    if url_is_denied(src.source_url):
        return
    page, error = fetch_page(fetcher, src.source_url)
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
    found = read_event_page(adapter, page)
    return None if found is None else replace(found, external_id=external_id)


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
    for url in calendar_urls(adapter):
        drafts, problem = _read_calendar(crawl, url, within_days)
        listed.extend(drafts)
        failure = failure or problem
        session.commit()
    read_details(crawl, listed)
    close_run(crawl.run, "" if crawl.run.pages_fetched else failure or "no calendar page")
    session.commit()


def _read_calendar(crawl: Crawl, url: str, within_days: int | None) -> tuple[list[EventDraft], str]:
    """Store the events of one calendar page. Return them and any failure."""
    if url_is_denied(url):
        return [], f"{url}: host is denied"
    page, error = fetch_page(crawl.fetcher, url)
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
