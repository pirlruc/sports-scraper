"""Maratona Clube de Portugal races in Lisbon."""

from datetime import date
from urllib.parse import urlparse

from sports_api.adapters_dates import parse_pt_date
from sports_api.adapters_html import (
    HtmlNode,
    extract_doc_links,
    make_event_draft,
    node_attr,
    node_text,
    node_url,
)
from sports_api.adapters_lines import NamedLength, named_length, parse_clock_time
from sports_api.adapters_races import race_start, to_distance
from sports_api.adapters_types import CalendarAdapter, DistanceDraft, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult

_MCP_SECTIONS = ("prova", "corrida-marco", "corrida-mulher")


class MaratonaClubeAdapter(CalendarAdapter):
    """Maratona Clube de Portugal races, all held in Lisbon.

    Checked 2026-12-19: robots.txt allows everything but the admin area, and
    there is no TDM reservation. Every race page shows a slider with all the
    races of its weekend, so one page per weekend is enough.
    """

    source_id = "maratonaclube"
    entry_urls = ("https://maratonaclubedeportugal.com/",)
    card_selector = ".flexbox-slide"

    def next_pages(self, page: FetchResult) -> list[str]:
        """Return one race page per weekend named in the menu.

        Args:
            page: Any page of the site.

        Returns:
            Absolute URLs.
        """
        found: dict[str, str] = {}
        for link in HTMLParser(page.body).css("a[href]"):
            url = node_url(link, page.url)
            section = urlparse(url).path.strip("/").split("/")
            if len(section) == 2 and section[0] in _MCP_SECTIONS and "#" not in url:
                found.setdefault(section[0], url)
        return list(found.values()) if page.url.rstrip("/") == self.entry_urls[0].strip("/") else []

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the race slider.

        Args:
            page: Any page of the site.

        Returns:
            Draft events.
        """
        slides = HTMLParser(page.body).css(self.card_selector)
        return [draft for slide in slides if (draft := self._slide(slide)) is not None]

    def _slide(self, slide: HtmlNode) -> EventDraft | None:
        """Parse one race. The countdown holds the start."""
        title = node_text(slide.css_first(".title"))
        section, target = node_attr(slide, "data-slug"), node_attr(slide, "data-target")
        when = _countdown(slide)
        start = parse_pt_date(when)
        if start is None or not title or not target or section not in _MCP_SECTIONS:
            return None
        url = f"{self.entry_urls[0]}{section}/{target}/"
        draft = make_event_draft(self.source_id, url, url, title, start, "", municipality="Lisboa")
        draft.organizer_name = "Maratona Clube de Portugal"
        link = slide.css_first("a.booklink[data-linkpt]")
        draft.registration_url = node_attr(link, "data-linkpt")
        item = named_length(title)
        races = [to_distance(item, draft.sub_discipline)] if item else draft.distances
        draft.distances = _with_start(races, start, when)
        return draft

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one race page.

        Args:
            page: Fetched race page.

        Returns:
            The draft of this race, or None when the slider lacks it.
        """
        root = HTMLParser(page.body)
        for slide in root.css(self.card_selector):
            draft = self._slide(slide)
            if draft is None or draft.source_url.rstrip("/") != page.url.rstrip("/"):
                continue
            values = [node_text(node) for node in root.css(".icon-value")]
            length = next((item for text in values if (item := named_length(text))), None)
            if length is not None:
                race = to_distance(NamedLength(draft.name, length.km), draft.sub_discipline)
                draft.distances = _with_start([race], draft.start_date, _countdown(slide))
            links = extract_doc_links(root, page.url)
            draft.regulamento_url = links.get("regulamento_url", "")
            return draft
        return None


def _countdown(slide: HtmlNode) -> str:
    """Return the start of a race as ``09-10-2027 08:00``."""
    return node_attr(slide.css_first(".calculate"), "data-date")


def _with_start(races: list[DistanceDraft], day: date, when: str) -> list[DistanceDraft]:
    """Set the start from ``09-10-2027 08:00``."""
    clock = parse_clock_time(when.rpartition(" ")[2])
    for race in races:
        race.start_datetime = race_start(day, clock) if clock else None
    return races
