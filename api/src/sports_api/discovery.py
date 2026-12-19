"""Search discovery: read unknown pages one by one and keep the races that hold up."""

import time
from collections import deque
from collections.abc import Mapping
from datetime import datetime
from itertools import count, zip_longest

from sqlalchemy.orm import Session

from sports_api.adapters_discovery import DiscoveryAdapter
from sports_api.adapters_types import Adapter
from sports_api.crawl_context import Crawl, fetch_page
from sports_api.discovery_judge import Candidate, Search, consider
from sports_api.discovery_page import SOURCE_ID
from sports_api.discovery_seeds import organizer_homes, own_pages, race_links
from sports_api.discovery_sitemaps import sitemap_pages
from sports_api.discovery_store import examined_digests, known_digests, purge
from sports_api.discovery_urls import Rules, own_hosts
from sports_api.httpclient import FetchResult
from sports_api.pipeline import close_run, open_run
from sports_api.search_lane import SearchLane
from sports_api.settings import Settings

_MAX_SECONDS = 3600.0


def run_discovery(
    session: Session,
    adapter: DiscoveryAdapter,
    registry: Mapping[str, Adapter],
    now: datetime,
    settings: Settings,
) -> None:
    """Look for races beyond the calendars, and read again those found before.

    Rejected addresses are counted by reason and never written down.

    Args:
        session: Open database session.
        adapter: The discovery source, with a downloader that stores nothing.
        registry: Source adapters.
        now: Clock.
        settings: Limits of one run.
    """
    if adapter.fetch is None:
        return
    crawl = Crawl(session, adapter, adapter.fetch, now, open_run(session, SOURCE_ID), settings)
    today = now.date()
    purge(session, now)
    rules = Rules(own_hosts(registry), settings.scraper_private_noncommercial)
    search = Search(
        crawl,
        registry,
        rules,
        adapter.minimum,
        known_digests(session),
        examined_digests(session, now),
    )
    session.commit()
    give_up_at = time.monotonic() + _MAX_SECONDS
    for url in own_pages(session, today, settings.detail_page_cap):
        consider(search, Candidate(url, "own"))
    if adapter.search is not None:
        search.may_remember = adapter.search.may_remember
    lane = SearchLane(
        session,
        adapter.search,
        crawl.run,
        settings.search_max_queries_per_day,
        search.known | search.skip,
    )
    _read_new(search, lane, search.attempts + settings.search_max_urls_per_run, give_up_at)
    failed = search.attempts and not crawl.run.pages_fetched
    close_run(crawl.run, "no page could be read" if failed else "")
    if lane.stopped and not failed:
        crawl.run.status = "warning"
        crawl.run.error_summary = f"search stopped: {lane.stopped}"
    session.commit()


def _read_new(search: Search, lane: SearchLane, most: int, give_up_at: float) -> None:
    """Read new addresses until the cap or the time is reached."""
    waiting = _candidates(search)
    for turn in count():
        over = search.attempts >= most or time.monotonic() > give_up_at
        candidate = None if over else _next(waiting, lane, turn)
        if candidate is None:
            return
        page = consider(search, candidate)
        if page is not None and candidate.lane == "home":
            links = race_links(page, search.crawl.now.date())
            waiting.extendleft(Candidate(url, "link") for url in reversed(links))


def _next(waiting: deque[Candidate], lane: SearchLane, turn: int) -> Candidate | None:
    """Return the next address. Search has every other turn, and the rest at the end."""
    found = lane.next_url() if turn % 2 or not waiting else ""
    if found:
        return Candidate(found, "search")
    return waiting.popleft() if waiting else None


def _candidates(search: Search) -> deque[Candidate]:
    """Take turns between the home pages and the sitemaps."""
    crawl, today = search.crawl, search.crawl.now.date()
    homes = [Candidate(url, "home") for url in organizer_homes(crawl.session, search.rules, today)]

    def read(url: str) -> FetchResult | None:
        """Fetch a robots file or a sitemap. It does not count as a page."""
        crawl.session.commit()
        return fetch_page(crawl.fetcher, url)[0]

    skip = search.known | search.skip
    pages = sitemap_pages(crawl.session, search.registry, read, today, skip)
    maps = [Candidate(url, "sitemap", source_id) for url, source_id in pages.items()]
    crawl.session.commit()
    return deque(item for pair in zip_longest(homes, maps) for item in pair if item is not None)
