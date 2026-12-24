"""Opt-in portals whose terms restrict reproduction (Tier 1B)."""

from collections.abc import Callable
from datetime import date

from sports_api.adapters_dates import parse_pt_date
from sports_api.adapters_html import (
    HtmlNode,
    extract_doc_links,
    make_event_draft,
    node_attr,
    node_text,
    node_url,
)
from sports_api.adapters_lines import NamedLength, named_length
from sports_api.adapters_races import to_distance
from sports_api.adapters_season import lisbon_today, upcoming_day
from sports_api.adapters_tier1b import GatedTier1BAdapter
from sports_api.adapters_types import DistanceDraft, EventDraft, HTMLParser
from sports_api.circuits import circuits_in
from sports_api.httpclient import FetchResult
from sports_api.modalities import is_other_sport
from sports_api.textutil import normalize_name, without_pending


class FpAtletismoAdapter(GatedTier1BAdapter):
    """National calendar of the Federação Portuguesa de Atletismo, one page per month.

    Checked 2026-12-19: robots.txt allows the calendar. The terms of the portal
    prohibit reproduction, so the source is for private use only.
    """

    source_id = "fpatletismo"
    entry_urls = ("https://portal.fpatletismo.pt/home/eventos",)
    card_selector = "[data-day-overflow] a[href*='/home/eventos/']"

    def next_pages(self, page: FetchResult) -> list[str]:
        """Return the next month that has events.

        Args:
            page: Calendar page.

        Returns:
            Absolute URLs.
        """
        button = HTMLParser(page.body).css_first("button[aria-label='Mês seguinte com eventos']")
        action = node_attr(button, "wire:click")
        month = action.removeprefix("showMonth('").removesuffix("')")
        return [f"{self.entry_urls[0]}?mes={month}"] if month and month != action else []

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the day cells. An event of several days is in each of them.

        Args:
            page: Calendar page.

        Returns:
            Draft events.
        """
        self.require_enabled()
        found: dict[str, EventDraft] = {}
        for cell in HTMLParser(page.body).css("[data-day-overflow]"):
            start = parse_pt_date(node_attr(cell, "data-day-overflow"))
            if start is None:
                continue
            for link in cell.css("a[href*='/home/eventos/']"):
                url = node_url(link, page.url)
                title = without_pending(node_text(link))
                if title and not is_other_sport(title):
                    draft = make_event_draft(self.source_id, url, url, title, start, "")
                    found.setdefault(url, draft).end_date = start
        return list(found.values())

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event page.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None without a title or date.
        """
        self.require_enabled()
        root = HTMLParser(page.body)
        title = without_pending(node_text(root.css_first("h1")))
        lines = [node_text(node) for node in root.css("p")]
        when = next((line for line in lines if parse_pt_date(line)), "")
        start = parse_pt_date(when)
        if not title or start is None:
            return None
        draft = make_event_draft(self.source_id, page.url, page.url, title, start, "")
        draft.municipality = [*when.split("·"), ""][1].strip()
        draft.organizer_name = _term(root, "organizacao")[:200]
        draft.circuits = _circuits(root)
        draft.distances = _tracks(root, draft.sub_discipline)
        links = {normalize_name(node_text(link)): node_url(link, "") for link in root.css("a")}
        draft.regulamento_url = links.get("regulamento", "")
        draft.official_url = links.get("site oficial", page.url)
        return draft


def _term(root: HTMLParser, name: str) -> str:
    """Return the value of a ``dt`` whose ``dd`` follows it in the same box."""
    for node in root.css("dl dt"):
        if normalize_name(node_text(node)) == name and node.parent is not None:
            return node_text(node.parent.css_first("dd"))
    return ""


def _circuits(root: HTMLParser) -> list[str]:
    """Read the links to the circuits of the federation for which the race counts."""
    tags = root.css("ul[aria-label='Sobre o evento'] a[href*='/home/circuitos/']")
    names = [circuits_in(f"Circuito de {node_text(tag)} da FPA") for tag in tags]
    return sorted({name for found in names for name in found})


def _tracks(root: HTMLParser, sub: str) -> list[DistanceDraft]:
    """Read the race tabs: a name, then a length."""
    races: list[DistanceDraft] = []
    for tab in root.css("button[id^='track-tab']"):
        labels = [node_text(span) for span in tab.css("span")]
        item = named_length(labels[-1], metres=True) if labels else None
        if item is not None:
            races.append(to_distance(NamedLength(labels[0][:80] or item.name, item.km), sub))
    return races


class All4RunningAdapter(GatedTier1BAdapter):
    """All4Running race guide.

    Checked 2026-12-19: robots.txt allows race pages. The terms prohibit
    reproduction, so the source is for private use only.
    """

    source_id = "all4running"
    entry_urls = ("https://www.all4running.pt/provas/todas-as-provas/",)
    card_selector = ".a4r-race-card"

    def __init__(self, *, enabled: bool = False, today: Callable[[], date] = lisbon_today) -> None:
        """Store the opt-in flag and the clock.

        Args:
            enabled: True only when ``SCRAPER_PRIVATE_NONCOMMERCIAL=true``.
            today: Returns the current day.
        """
        super().__init__(enabled=enabled)
        self.today = today

    def next_pages(self, page: FetchResult) -> list[str]:
        """Return the numbered pages below the list.

        Args:
            page: Calendar page.

        Returns:
            Absolute URLs.
        """
        links = HTMLParser(page.body).css("a[href*='/todas-as-provas/page/']")
        return [node_url(link, page.url) for link in links]

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the race cards.

        Args:
            page: Calendar page.

        Returns:
            Draft events.
        """
        self.require_enabled()
        cards = HTMLParser(page.body).css(self.card_selector)
        return [draft for card in cards if (draft := self._card(card, page.url)) is not None]

    def _card(self, card: HtmlNode, page_url: str) -> EventDraft | None:
        """Parse one card. The date has no year."""
        link = card.css_first(".a4r-race-card__title a[href]")
        day = node_text(card.css_first(".a4r-race-card__day"))
        start = upcoming_day(day, node_text(card.css_first(".a4r-race-card__month")), self.today())
        url = node_url(link, page_url)
        if not url or start is None or is_other_sport(node_text(link)):
            return None
        return make_event_draft(
            self.source_id,
            url,
            url,
            node_text(link),
            start,
            node_text(card.css_first(".a4r-race-card__type")),
            municipality=node_text(card.css_first(".a4r-race-card__location")),
        )

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one race page.

        Args:
            page: Fetched race page.

        Returns:
            The draft, or None without a title or date.
        """
        self.require_enabled()
        root = HTMLParser(page.body)
        title = node_text(root.css_first("h1"))
        boxes = {
            node_text(box.css_first("h4")): node_text(box.css_first("p"))
            for box in root.css(".brxe-icon-box")
        }
        start = parse_pt_date(boxes.get("Data", ""))
        if not title or start is None:
            return None
        draft = make_event_draft(self.source_id, page.url, page.url, title, start, "")
        draft.municipality = boxes.get("Local", "")
        items = [named_length(node_text(node)) for node in root.css(".distancia-badge")]
        draft.distances = [to_distance(item, draft.sub_discipline) for item in items if item]
        links = extract_doc_links(root, page.url)
        draft.registration_url = links.get("registration_url", "")
        return draft
