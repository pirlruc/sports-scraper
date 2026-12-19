"""Race pages in the sitemaps of calendars that are open to any reader."""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import urljoin, urlsplit

import defusedxml.ElementTree as ET
from defusedxml.common import DefusedXmlException
from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters_types import Adapter, CalendarAdapter
from sports_api.discovery_urls import bare_host
from sports_api.httpclient import FetchResult
from sports_api.httpclient_guard import host_needs_opt_in
from sports_api.models import EventSource

_CHILDREN = 3
_PER_SOURCE = 10
_STALE = timedelta(days=400)
_YEAR = re.compile(r"(?<!\d)20\d{2}(?!\d)")
_SITEMAP_LINE = re.compile(r"^\s*sitemap:\s*(\S+)", re.IGNORECASE | re.MULTILINE)
_RACE_MAP = re.compile(r"event|evento|prova|corrida|race", re.IGNORECASE)

Reader = Callable[[str], FetchResult | None]


@dataclass(frozen=True)
class _Entry:
    """One address of a sitemap."""

    url: str
    changed: str


def sitemap_pages(
    session: Session, registry: Mapping[str, Adapter], read: Reader, today: date
) -> dict[str, str]:
    """Return pages next to the race pages that each source already gave.

    Args:
        session: Open database session.
        registry: Source adapters.
        read: Fetches a page, or gives None.
        today: Clock day, to leave out old pages.

    Returns:
        Source id by address, the newest pages first.
    """
    pages: dict[str, str] = {}
    for source_id, adapter in registry.items():
        if not _is_open(adapter):
            continue
        folders = _race_folders(session, source_id)
        for start in sorted({urljoin(url, "/") for url in folders}):
            urls = _coming(_entries(read, start), folders, today)
            pages.update(dict.fromkeys(urls, source_id))
    return pages


def _coming(entries: list[_Entry], folders: set[str], today: date) -> list[str]:
    """Return the newest pages that lie in the race folders and are not old."""
    near = [item for item in entries if _folder(item.url) in folders and _is_recent(item, today)]
    near.sort(key=lambda item: item.changed, reverse=True)
    return [item.url for item in near[:_PER_SOURCE]]


def _is_open(adapter: Adapter) -> bool:
    """Return whether a calendar is on, open to any reader, and about one site."""
    if not isinstance(adapter, CalendarAdapter) or not adapter.enabled:
        return False
    return adapter.source_id != "islands" and not any(map(_is_gated, adapter.calendar_urls()))


def _is_gated(url: str) -> bool:
    """Return whether a calendar is for private use only."""
    return host_needs_opt_in(bare_host(url))


def _race_folders(session: Session, source_id: str) -> set[str]:
    """Return the folders that hold the race pages of a source, never the root."""
    urls = session.scalars(select(EventSource.source_url).where(EventSource.source_id == source_id))
    return {folder for url in urls if urlsplit(folder := _folder(url)).path not in {"", "/"}}


def _folder(url: str) -> str:
    """Return the address of the parent folder."""
    return url.rstrip("/").rpartition("/")[0] + "/"


def _is_recent(entry: _Entry, today: date) -> bool:
    """Leave out pages that name a past year or have not changed for a year."""
    years = [int(found.group()) for found in _YEAR.finditer(urlsplit(entry.url).path)]
    if years and max(years) < today.year:
        return False
    return not entry.changed or entry.changed[:10] >= (today - _STALE).isoformat()


def _entries(read: Reader, start: str) -> list[_Entry]:
    """Read the sitemaps of a site, and one level of sitemaps inside them."""
    top: list[_Entry] = []
    for url in _named_maps(read, start)[:_CHILDREN]:
        top.extend(_read_one(read, url, start))
    maps = [entry.url for entry in top if urlsplit(entry.url).path.endswith(".xml")]
    # An index lists posts, pages, and tags too. The map of the races goes first.
    maps.sort(key=lambda url: _RACE_MAP.search(url) is None)
    found = [entry for entry in top if entry.url not in maps]
    for url in maps[:_CHILDREN]:
        found.extend(_read_one(read, url, start))
    return found


def _named_maps(read: Reader, start: str) -> list[str]:
    """Return the sitemaps that robots.txt names, or the usual address."""
    robots = read(urljoin(start, "/robots.txt"))
    lines = robots.body.decode("utf-8", "replace") if robots is not None else ""
    named = [found[1] for found in _SITEMAP_LINE.finditer(lines)]
    return named or [urljoin(start, "/sitemap.xml")]


def _read_one(read: Reader, url: str, start: str) -> list[_Entry]:
    """Parse one sitemap of the same site."""
    page = read(url) if bare_host(url) == bare_host(start) else None
    if page is None:
        return []
    try:
        root = ET.fromstring(page.body)
    except (DefusedXmlException, SyntaxError, ValueError):
        return []
    found: list[_Entry] = []
    for item in root:
        texts = {child.tag.rpartition("}")[2]: (child.text or "").strip() for child in item}
        if texts.get("loc"):
            found.append(_Entry(texts["loc"], texts.get("lastmod", "")))
    return found
