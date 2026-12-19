"""Xistarca calendar and event pages."""

from datetime import date
from urllib.parse import urljoin

from sports_api.adapters_build import race_start, to_distance, with_phases
from sports_api.adapters_dates import parse_pt_date
from sports_api.adapters_html import HtmlNode, make_event_draft, node_text
from sports_api.adapters_lines import named_length, parse_clock_time
from sports_api.adapters_phases import Phase, link_phases, parse_euros
from sports_api.adapters_types import CalendarAdapter, DistanceDraft, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.textutil import normalize_name
from sports_api.urls import safe_http_url


class XistarcaAdapter(CalendarAdapter):
    """Xistarca events of the season.

    Checked 2026-12-19: robots.txt allows /eventos/, and no terms restrict
    reading. The calendar is one page. The WordPress API only has the date a
    post was published, not the race day, so it is not used.
    """

    source_id = "xistarca"
    entry_urls = ("https://xistarca.pt/eventos/",)
    card_selector = "article"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the event cards.

        Args:
            page: Calendar page.

        Returns:
            Draft events.
        """
        cards = HTMLParser(page.body).css("article")
        return [draft for card in cards if (draft := self._card(card, page.url)) is not None]

    def _card(self, card: HtmlNode, page_url: str) -> EventDraft | None:
        """Parse one card."""
        link = card.css_first("h3 a[href]")
        start = parse_pt_date(node_text(card.css_first("p")))
        if link is None or start is None:
            return None
        url = urljoin(page_url, link.attributes.get("href") or "")
        place = node_text(card.css_first("h3 + p"))
        draft = make_event_draft(
            self.source_id, url, url, node_text(link), start, "", municipality=place
        )
        lengths = [named_length(node_text(node), metres=True) for node in card.css("ul li")]
        draft.distances = [to_distance(item, draft.sub_discipline) for item in lengths if item]
        return draft

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event page.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None without a title or date.
        """
        root = HTMLParser(page.body)
        title = node_text(root.css_first("h1"))
        facts = _facts(root)
        start = parse_pt_date(" ".join(facts.get("data", [])))
        if not title or start is None:
            return None
        draft = make_event_draft(self.source_id, page.url, page.url, title, start, "")
        draft.municipality = (facts.get("local") or [""])[0]
        draft.description = node_text(root.css_first("#sobre"))[:1500]
        draft.registration_url, draft.regulamento_url = _links(root, page.url)
        races = _table_races(root, start, draft.sub_discipline)
        draft.distances = with_phases(races, _phases(root))
        draft.distances_complete = bool(races)
        return draft


def _facts(root: HTMLParser) -> dict[str, list[str]]:
    """Read the header list of date, place, and lengths."""
    found: dict[str, list[str]] = {}
    for term in root.css("dl dt"):
        value = term.next
        while value is not None and value.tag != "dd":
            value = value.next
        spans = value.css("span") if value is not None else []
        found.setdefault(normalize_name(node_text(term)), [node_text(span) for span in spans])
    return found


def _links(root: HTMLParser, page_url: str) -> tuple[str, str]:
    """Return the registration and regulamento links."""
    registration = regulamento = ""
    for node in root.css("main a[href], header a[href], section a[href]"):
        label = normalize_name(node_text(node))
        url = safe_http_url(urljoin(page_url, node.attributes.get("href") or ""))
        if label.startswith(("inscrev", "inscricoes", "fazer inscricao")):
            registration = registration or url
        elif "regulamento" in label:
            regulamento = regulamento or url
    return registration, regulamento


def _table_races(root: HTMLParser, day: date, sub: str) -> list[DistanceDraft]:
    """Read the table of races: name, length, and start."""
    rows = root.css("#provas table tbody tr")
    return [race for row in rows if (race := _table_race(row, day, sub)) is not None]


def _table_race(row: HtmlNode, day: date, sub: str) -> DistanceDraft | None:
    """Read one row. Age limits follow the name in their own spans."""
    head = row.css_first("th")
    cells = [node_text(cell) for cell in row.css("td")]
    if head is None or len(cells) < 2:
        return None
    item = named_length(f"{' '.join(head.text(deep=False).split())} - {cells[0]}")
    if item is None:
        return None
    race = to_distance(item, sub)
    clock = parse_clock_time(cells[1])
    race.start_datetime = race_start(day, clock) if clock else None
    return race


def _phases(root: HTMLParser) -> list[Phase]:
    """Read the price cards. Each has a race name and one row per phase."""
    merged: dict[tuple[str, date], Phase] = {}
    for card in root.css("#precos li"):
        race = normalize_name(node_text(card.css_first("h3")))
        for row in card.css("dl > div"):
            term = node_text(row.css_first("dt"))
            closes = parse_pt_date(term)
            cents = parse_euros(node_text(row.css_first("dd")))
            if closes is None or cents is None:
                continue
            phase = merged.setdefault((term, closes), Phase(term[:80], None, closes))
            phase.prices[race] = cents
    return link_phases(sorted(merged.values(), key=lambda phase: phase.closes))
