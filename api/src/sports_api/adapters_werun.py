"""WeRun and WeTiming calendar and event pages."""

from datetime import date

from sports_api.adapters_html import (
    HtmlNode,
    extract_doc_links,
    make_event_draft,
    node_lines,
    node_text,
    node_url,
)
from sports_api.adapters_races import races_from_lines
from sports_api.adapters_season import SeasonAdapter, upcoming_day
from sports_api.adapters_types import EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.modalities import is_other_sport


class WerunAdapter(SeasonAdapter):
    """WeRun and WeTiming events.

    Checked 2026-12-19: the site has no robots.txt, no TDM reservation, and no
    terms page. Event pages link a list of entrants, which is never followed.
    """

    source_id = "werun"
    entry_urls = ("https://werun.pt/eventos/",)
    card_selector = "#events-list .event-listing"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the event cards.

        Args:
            page: Calendar page.

        Returns:
            Draft events.
        """
        cards = HTMLParser(page.body).css(self.card_selector)
        return [draft for card in cards if (draft := self._card(card, page.url)) is not None]

    def _card(self, card: HtmlNode, page_url: str) -> EventDraft | None:
        """Parse one card."""
        title = " | ".join(part.strip() for part in node_text(card.css_first("h3")).split("|"))
        url = node_url(card.css_first("a[href]"), page_url)
        start = self._day(card)
        if not title or not url or start is None or is_other_sport(title):
            return None
        return make_event_draft(self.source_id, url, url, title, start, "")

    def _day(self, node: HtmlNode | HTMLParser) -> date | None:
        """Read the date badge, which has no year."""
        day = node_text(node.css_first(".event-date .day"))
        return upcoming_day(day, node_text(node.css_first(".event-date .month")), self.today())

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event page.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None without a date.
        """
        root = HTMLParser(page.body)
        start = self._day(root)
        title = node_text(root.css_first("title"))
        if start is None or not title:
            return None
        draft = make_event_draft(self.source_id, page.url, page.url, title, start, "")
        lines = node_lines(root.css_first(".main-content"))
        draft.distances = races_from_lines(lines, start, draft.sub_discipline)
        draft.municipality = node_text(root.css_first(".event-button .local"))
        draft.organizer_name = node_text(root.css_first(".organization strong"))[:200]
        draft.description = " ".join(lines)[:1500]
        links = extract_doc_links(root, page.url)
        draft.registration_url = links.get("registration_url", "")
        draft.regulamento_url = links.get("regulamento_url", "")
        draft.guia_do_atleta_url = links.get("guia_do_atleta_url", "")
        return draft
