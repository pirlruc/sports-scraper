"""Runporto calendar of the year."""

import re

from sports_api.adapters_build import to_distance
from sports_api.adapters_dates import parse_pt_date
from sports_api.adapters_html import (
    make_event_draft,
    node_text,
    node_url,
)
from sports_api.adapters_lines import NamedLength, named_length
from sports_api.adapters_types import CalendarAdapter, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult

# ``25 de Setembro de 2027 - - 5km`` has an empty place.
_DASH = re.compile(r"\s-(?=\s)")
_RUNPORTO_CALENDAR = re.compile(r"/pt/novidades/calendario-de-provas-\d{4}/?$")


class RunportoAdapter(CalendarAdapter):
    """Runporto races of one year, listed on one page.

    Checked 2026-12-19: robots.txt only keeps diplomas private, and there is no
    TDM reservation. The event list has no dates, so it only leads to the
    calendar of the year.
    """

    source_id = "runporto"
    entry_urls = ("https://www.runporto.com/pt/eventos/",)

    def next_pages(self, page: FetchResult) -> list[str]:
        """Return the calendar pages named in the menu.

        Args:
            page: Event list or calendar.

        Returns:
            Absolute URLs.
        """
        links = HTMLParser(page.body).css("a[href]")
        urls = [node_url(link, page.url) for link in links]
        return list(dict.fromkeys(url for url in urls if _RUNPORTO_CALENDAR.search(url)))

    def count_cards(self, page: FetchResult) -> int:
        """Count the dated lines.

        Args:
            page: Calendar page.

        Returns:
            The number of races. The event list has none.
        """
        return len(_runporto_rows(page))

    def is_empty_calendar(self, page: FetchResult) -> bool:
        """Return whether the page only leads to the calendar.

        Args:
            page: Event list or calendar.

        Returns:
            True for the event list.
        """
        return not _RUNPORTO_CALENDAR.search(page.url) and bool(self.next_pages(page))

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse headings followed by ``7 de fevereiro de 2027 - Lousada - 10km/6km``.

        Args:
            page: Calendar page.

        Returns:
            Draft events.
        """
        rows = _runporto_rows(page)
        return [
            draft for name, line in rows if (draft := self._row(name, line, page.url)) is not None
        ]

    def _row(self, name: str, line: str, page_url: str) -> EventDraft | None:
        """Parse one race."""
        day, place, extra = ([part.strip() for part in _DASH.split(line)] + ["", ""])[:3]
        start = parse_pt_date(day)
        if start is None or not name:
            return None
        lengths = _lengths(extra)
        title = name if lengths or not extra else f"{name} - {extra}"
        key = f"{title}:{start.isoformat()}"
        draft = make_event_draft(
            self.source_id, key, page_url, title, start, "", municipality=place
        )
        draft.organizer_name = "Runporto"
        draft.distances = [to_distance(item, draft.sub_discipline) for item in lengths]
        return draft


def _lengths(text: str) -> list[NamedLength]:
    """Read ``10km/6km``."""
    return [item for part in text.split("/") if (item := named_length(part, metres=True))]


def _runporto_rows(page: FetchResult) -> list[tuple[str, str]]:
    """Pair every dated line with the heading above it."""
    if not _RUNPORTO_CALENDAR.search(page.url):
        return []
    rows: list[tuple[str, str]] = []
    heading = ""
    for node in HTMLParser(page.body).css("#main-content h2, #main-content li"):
        text = node_text(node)
        if node.tag == "h2":
            heading = text
        else:
            rows.append((heading, text))
    return rows
