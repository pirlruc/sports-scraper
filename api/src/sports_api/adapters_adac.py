"""Calendar of the Coimbra athletics association."""

from sports_api.adapters_dates import parse_pt_date
from sports_api.adapters_html import (
    HtmlNode,
    make_event_draft,
    node_attr,
    node_lines,
    node_text,
    node_url,
)
from sports_api.adapters_types import CalendarAdapter, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.textutil import normalize_name


class CoimbraAdapter(CalendarAdapter):
    """Associação Distrital de Atletismo de Coimbra.

    Checked 2026-12-19: robots.txt allows everything. Other months need a form
    post, so only the months that the two pages show are read.
    """

    source_id = "adac"
    entry_urls = ("https://adac.pt/", "https://adac.pt/eventos-lista/")
    card_selector = ".boosted-elements-blog-main-styles:has(a[href*='/calendario/'])"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the event cards.

        Args:
            page: Home page or event list.

        Returns:
            Draft events.
        """
        cards = HTMLParser(page.body).css(".boosted-elements-blog-main-styles")
        return [draft for card in cards if (draft := self._card(card, page.url)) is not None]

    def _card(self, card: HtmlNode, page_url: str) -> EventDraft | None:
        """Parse one card. The place is labelled, or the last line of the list."""
        link = card.css_first("h2 a[href*='/calendario/'], h3 a[href*='/calendario/']")
        start = parse_pt_date(node_text(card))
        url = node_url(link, page_url)
        if not url or start is None:
            return None
        kind = node_text(card.css_first(".boosted-elements-blog-meta-item"))
        draft = make_event_draft(self.source_id, url, url, node_text(link), start, kind)
        draft.municipality = _coimbra_place(card)
        return draft

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event page.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None without a date.
        """
        root = HTMLParser(page.body)
        facts: dict[str, str] = {}
        for node in root.css(".calendario-custom-fields p"):
            label, _, value = node_text(node).partition(":")
            facts[normalize_name(label)] = value.strip()
        start = parse_pt_date(facts.get("inicio", ""))
        title = node_text(root.css_first("title"))
        if start is None or not title:
            return None
        draft = make_event_draft(self.source_id, page.url, page.url, title, start, "")
        draft.municipality = facts.get("concelho") or facts.get("local", "")
        draft.organizer_name = facts.get("organizacao", "")[:200]
        link = root.css_first(".calendario-custom-fields a[href^='http']")
        draft.registration_url = node_attr(link, "href")
        return draft


def _coimbra_place(card: HtmlNode) -> str:
    """Return the labelled place of a card, or the last line of its list."""
    for line in node_lines(card):
        _, found, place = line.partition("Local:")
        if found:
            return place.strip()
    rows = node_lines(card.css_first("p"))
    return rows[-1] if len(rows) > 1 else ""
