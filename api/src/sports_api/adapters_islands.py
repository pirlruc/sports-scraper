"""Madeira and Azores: regional calendars, and sites of a single race."""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sports_api.adapters_dates import MONTHS, safe_date
from sports_api.adapters_html import (
    detail_from_html,
    html_card_drafts,
    make_event_draft,
    node_text,
)
from sports_api.adapters_jsonld import jsonld_events
from sports_api.adapters_types import CalendarAdapter, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.textutil import normalize_name

_ENGLISH = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}
_MONTH_NUMBERS = MONTHS | _ENGLISH
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
_RANGE = re.compile(
    rf"(?<!\d)({_DAY})(?:\s*(?:&|-|\u2013|and|e|a)\s*({_DAY}))?\s*(?:de\s+)?"
    r"([a-z]{3,10})\s*(?:de\s+)?(\d{4})(?!\d)"
)
_CARDS = ("article", ".event-card", ".race-card")


@dataclass(frozen=True)
class Watcher:
    """One configured site. A site of a single race also has its name and place."""

    url: str
    region: str = ""
    event: str = ""
    municipality: str = ""
    type: str = ""


def read_watchers(text: str) -> list[Watcher]:
    """Read the watcher file, a flat list of string fields.

    Args:
        text: YAML source.

    Returns:
        Watchers that have an address.
    """
    blocks: list[dict[str, str]] = []
    for line in text.splitlines():
        field = line.strip()
        if field.startswith("- "):
            blocks.append({})
            field = field[2:]
        key, found, value = field.partition(":")
        if blocks and found and not field.startswith("#"):
            blocks[-1][key] = value.strip()
    return [
        Watcher(
            block["url"],
            block.get("region", ""),
            block.get("event", ""),
            block.get("municipality", ""),
            block.get("type", ""),
        )
        for block in blocks
        if block.get("url")
    ]


def announced_days(text: str) -> tuple[date, date] | None:
    """Find the race day, such as ``24th & 25th April 2027``.

    A site repeats its race day, while the date of a news item appears once. Without
    a repeated date the latest wins, because openings and deadlines come before it.

    Args:
        text: Visible page text in Portuguese or English.

    Returns:
        First and last day, or None.
    """
    days = Counter(filter(None, map(_days_of, _RANGE.finditer(normalize_name(text)))))
    return max(days, key=lambda span: (days[span], span), default=None)


def _days_of(match: re.Match[str]) -> tuple[date, date] | None:
    """Return the first and last day of one written date, when it exists."""
    month = _MONTH_NUMBERS.get(match.group(3))
    if month is None:
        return None
    numbers = [int(re.sub(r"\D", "", part)) for part in match.groups()[:2] if part]
    first, last = (safe_date(int(match.group(4)), month, numbers[edge]) for edge in (0, -1))
    if first is None or last is None or first > last:
        return None
    return first, last


class IslandsAdapter(CalendarAdapter):
    """Watched sites for Madeira and the Azores."""

    source_id = "islands"

    def __init__(self, config_path: Path) -> None:
        """Remember the watcher file.

        Args:
            config_path: YAML file of regional sites.
        """
        self.config_path = config_path

    def _watchers(self) -> dict[str, Watcher]:
        """Return the configured sites by address."""
        found = read_watchers(self.config_path.read_text(encoding="utf-8"))
        return {watcher.url: watcher for watcher in found}

    def calendar_urls(self) -> list[str]:
        """Return the configured addresses.

        Returns:
            Absolute URLs.
        """
        return list(self._watchers())

    def count_cards(self, page: FetchResult) -> int:
        """Count the events on a page. A site of one race counts as one.

        Args:
            page: Watched page.

        Returns:
            The number of cards.
        """
        watcher = self._watchers().get(page.url)
        if watcher is not None and watcher.event:
            return 1
        return len(HTMLParser(page.body).css(", ".join(_CARDS)))

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the race of a single-race site, or the events of a calendar.

        Args:
            page: Watched page.

        Returns:
            Draft events.
        """
        watcher = self._watchers().get(page.url)
        if watcher is not None and watcher.event:
            draft = self._single(watcher, page)
            return [draft] if draft is not None else []
        drafts = jsonld_events(page.body, self.source_id, page.url)
        return drafts or html_card_drafts(page.body, self.source_id, page.url, _CARDS)

    def _single(self, watcher: Watcher, page: FetchResult) -> EventDraft | None:
        """Build the race of a site from the next date it announces."""
        days = announced_days(node_text(HTMLParser(page.body).body))
        if days is None:
            return None
        draft = make_event_draft(
            self.source_id,
            f"{watcher.url}:{days[0].year}",
            watcher.url,
            watcher.event,
            days[0],
            watcher.type,
            municipality=watcher.municipality,
        )
        draft.end_date = days[1] if days[1] > days[0] else None
        draft.region = watcher.region or draft.region
        return draft

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event page of a calendar.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None.
        """
        drafts = jsonld_events(page.body, self.source_id, page.url)
        return drafts[0] if drafts else detail_from_html(page, self.source_id)
