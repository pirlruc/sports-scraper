"""Where keyless discovery starts: its own races, and the sites that events link to."""

import re
from datetime import date
from urllib.parse import urldefrag, urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters_types import HTMLParser
from sports_api.discovery_page import SOURCE_ID
from sports_api.discovery_store import LINK_COLUMNS
from sports_api.discovery_urls import Rules, bare_host, canonical_url, refusal
from sports_api.httpclient import FetchResult
from sports_api.modalities import sounds_like_running
from sports_api.models import Event, EventSource
from sports_api.textutil import normalize_name
from sports_api.urls import absolute_url

_MAX_HOMES = 60
_LINKS_PER_HOME = 5
_YEAR = re.compile(r"(?<!\d)20\d{2}(?!\d)")


def own_pages(session: Session, today: date, cap: int) -> list[str]:
    """Return the pages of future races that only discovery found, oldest read first.

    Args:
        session: Open database session.
        today: Earliest race day.
        cap: Most pages to return.

    Returns:
        Absolute addresses.
    """
    stmt = (
        select(EventSource.source_url)
        .join(Event)
        .where(EventSource.source_id == SOURCE_ID, Event.start_date >= today)
        .order_by(Event.last_seen_at)
        .limit(cap)
    )
    return list(session.scalars(stmt))


def organizer_homes(session: Session, rules: Rules, today: date) -> list[str]:
    """Return the home pages of the sites that future events link to.

    Args:
        session: Open database session.
        rules: Covered hosts and the opt-in.
        today: Earliest race day.

    Returns:
        Addresses of home pages, the most linked first.
    """
    count: dict[str, int] = {}
    for column in LINK_COLUMNS:
        stmt = select(column).where(column != "", Event.start_date >= today)
        for url in session.scalars(stmt):
            if not refusal(url, rules):
                home = f"{urlsplit(url).scheme}://{urlsplit(url).netloc}/"
                count[home] = count.get(home, 0) + 1
    return sorted(count, key=lambda home: (-count[home], home))[:_MAX_HOMES]


def race_links(page: FetchResult, today: date) -> list[str]:
    """Return the links of a home page that look like a race of the same site.

    Args:
        page: Home page.
        today: Links that name an earlier year are left out.

    Returns:
        At most five addresses.
    """
    host = bare_host(page.url)
    found: dict[str, str] = {}
    for node in HTMLParser(page.body).css("a[href]"):
        url = urldefrag(absolute_url(page.url, node.attributes.get("href") or "")).url
        words = normalize_name(f"{node.text(strip=True)} {urlsplit(url).path}")
        if bare_host(url) == host and _is_coming_race(words, today):
            found.setdefault(canonical_url(url), url)
    found.pop(canonical_url(page.url), None)
    return list(found.values())[:_LINKS_PER_HOME]


def _is_coming_race(words: str, today: date) -> bool:
    """Return whether a link names a race, and no past year."""
    years = [int(found.group()) for found in _YEAR.finditer(words)]
    return sounds_like_running(words) and (not years or max(years) >= today.year)
