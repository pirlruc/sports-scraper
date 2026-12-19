"""Fetch one source: its calendar pages, detail pages, and linked documents."""

import uuid
from dataclasses import replace
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters import Adapter, CalendarAdapter, EventDraft, is_adapter_disabled
from sports_api.adapters_types import PAGE_CAP
from sports_api.crawl_context import Crawl, Fetcher, fetch_page, url_is_denied
from sports_api.crawl_detail import read_details
from sports_api.httpclient import FetchResult, HttpStatusError
from sports_api.models import Event, EventSource
from sports_api.pipeline import close_run, ingest_page, open_run, stored_id, upsert_event
from sports_api.settings import Settings

__all__ = ["Fetcher", "RefreshError", "refresh_event", "run_source"]

# A refresh looks at races this many days ahead.
REFRESH_DAYS = 60


class RefreshError(Exception):
    """At least one source of an event could not be refreshed."""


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

    Raises:
        RefreshError: A source could not be read or stored. The others are kept.
    """
    sources = session.scalars(select(EventSource).where(EventSource.event_id == event_id)).all()
    failures: list[str] = []
    for src in sources:
        name = src.source_id
        try:
            _refresh_one_source(session, src, registry, fetcher)
            session.commit()
        except Exception as exc:
            session.rollback()
            failures.append(f"{name}: {exc}")
    if failures:
        raise RefreshError("; ".join(failures))


def _allowed_adapter(src: EventSource, registry: dict[str, Adapter]) -> Adapter | None:
    """Return the adapter of a source that has a link this project may read."""
    adapter = registry.get(src.source_id)
    if adapter is None or is_adapter_disabled(adapter):
        return None
    return adapter if src.source_url and not url_is_denied(src.source_url) else None


def _refresh_one_source(
    session: Session,
    src: EventSource,
    registry: dict[str, Adapter],
    fetcher: Fetcher,
) -> None:
    """Refresh one EventSource row when its adapter and host are allowed."""
    adapter = _allowed_adapter(src, registry)
    event = session.get(Event, src.event_id)
    if adapter is None or event is None:
        return
    page, error = fetch_page(fetcher, src.source_url)
    if page is None:
        raise error or HttpStatusError(f"{src.source_url}: no page")
    draft = _draft_for(adapter, page, src.external_id, event)
    if draft is not None:
        upsert_event(session, draft)


def _draft_for(
    adapter: Adapter, page: FetchResult, external_id: str, event: Event
) -> EventDraft | None:
    """Return the draft of one known event from its source page.

    The page may be a calendar that lists many events, so only the entry with
    the same identifier counts. Otherwise the page is read as an event page. It
    keeps the stored name and type, because its title is often a site header.
    """
    for listed in adapter.discover(page):
        if stored_id(listed.external_id) == external_id:
            return listed
    found = adapter.detail(page) if isinstance(adapter, CalendarAdapter) else None
    if found is None:
        return None
    return replace(
        found,
        external_id=external_id,
        name=event.name,
        event_type=event.event_type,
        sub_discipline=event.sub_discipline,
        is_youth=event.is_youth,
    )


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
        kind: ``refresh`` reads near events only. Any other kind reads the calendar.
        settings: Optional settings for document enrichment.
    """
    if is_adapter_disabled(adapter) or not isinstance(adapter, CalendarAdapter):
        return
    entries = adapter.calendar_urls()
    if not entries:
        return
    crawl = Crawl(session, adapter, fetcher, now, open_run(session, adapter.source_id), settings)
    session.commit()
    within_days = REFRESH_DAYS if kind == "refresh" else None
    listed, failure = _read_calendars(crawl, entries, within_days)
    read_details(crawl, listed)
    failure = "" if crawl.run.pages_fetched else failure or "no calendar page"
    close_run(crawl.run, failure, understood=crawl.understood)
    session.commit()


def _read_calendars(
    crawl: Crawl, entries: list[str], within_days: int | None
) -> tuple[list[EventDraft], str]:
    """Follow the calendar from page to page, up to the cap."""
    cap = crawl.settings.page_cap if crawl.settings is not None else PAGE_CAP
    waiting, seen = list(entries), set[str]()
    listed: list[EventDraft] = []
    failure = ""
    while waiting and len(seen) < cap:
        url = waiting.pop(0)
        if url in seen:
            continue
        seen.add(url)
        drafts, problem = _read_calendar(crawl, url, within_days, waiting)
        listed.extend(drafts)
        failure = failure or problem
        crawl.session.commit()
    return listed, failure


def _read_calendar(
    crawl: Crawl, url: str, within_days: int | None, waiting: list[str]
) -> tuple[list[EventDraft], str]:
    """Store the events of one calendar page. Return them and any failure."""
    if url_is_denied(url, crawl.settings):
        return [], f"{url}: host is denied"
    page, error = fetch_page(crawl.fetcher, url)
    if page is not None:
        try:
            with crawl.session.begin_nested():
                ingested = ingest_page(
                    crawl.session,
                    crawl.run,
                    crawl.adapter,
                    page,
                    within_days=within_days,
                    now=crawl.now,
                )
            waiting.extend(crawl.adapter.next_pages(page))
            crawl.understood = crawl.understood or ingested.understood
            return ingested.drafts, ""
        except Exception as exc:
            error = exc
    problem = error or HttpStatusError(f"{url}: no page")
    crawl.fail(url, problem)
    return [], str(problem)
