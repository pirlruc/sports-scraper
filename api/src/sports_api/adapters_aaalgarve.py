"""Timing site of the Algarve athletics association."""

from sports_api.adapters_dates import parse_pt_date
from sports_api.adapters_html import (
    HtmlNode,
    extract_doc_links,
    make_event_draft,
    node_lines,
    node_text,
    node_url,
)
from sports_api.adapters_lines import parse_clock_time
from sports_api.adapters_races import races_from_lines
from sports_api.adapters_types import CalendarAdapter, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.modalities import is_other_sport


class AlgarveAdapter(CalendarAdapter):
    """Associação de Atletismo do Algarve timing site.

    Checked 2026-12-19: robots.txt only blocks the admin area, and there is no
    TDM reservation. Event pages link a list of entrants, which is never followed.
    """

    source_id = "aaalgarve"
    entry_urls = ("https://www.crono.aaalgarve.org/eventos",)
    card_selector = "#EventosContainer .evento"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the event cards. Postponed races keep their old date, so they are left out.

        Args:
            page: Calendar page.

        Returns:
            Draft events.
        """
        cards = HTMLParser(page.body).css(self.card_selector)
        return [draft for card in cards if (draft := self._card(card, page.url)) is not None]

    def _card(self, card: HtmlNode, page_url: str) -> EventDraft | None:
        """Parse one card."""
        title = node_text(card.css_first(".titulo"))
        start = parse_pt_date(node_text(card.css_first(".data")))
        url = node_url(card.css_first("a[href]"), page_url)
        if (
            start is None
            or not url
            or not title
            or "adiad" in title.casefold()
            or is_other_sport(title)
        ):
            return None
        place = node_text(card.css_first(".local"))
        kind = node_text(card.css_first(".categoria"))
        return make_event_draft(self.source_id, url, url, title, start, kind, municipality=place)

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event page.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None without a title or date.
        """
        root = HTMLParser(page.body)
        title = node_text(root.css_first("h1.titulo"))
        start = parse_pt_date(node_text(root.css_first(".dataHora .data")))
        if not title or start is None:
            return None
        facts = [node_text(node) for node in root.css(".categoriaLocal span")]
        draft = make_event_draft(self.source_id, page.url, page.url, title, start, "")
        draft.municipality = facts[-1] if len(facts) > 1 else ""
        lines = node_lines(root.css_first(".detalheEvento"))
        clock = parse_clock_time(node_text(root.css_first(".dataHora .tempo")))
        draft.distances = races_from_lines(lines, start, draft.sub_discipline, clock)
        draft.description = " ".join(lines)[:1500]
        links = extract_doc_links(root.css_first(".paginaEvento") or root, page.url)
        draft.regulamento_url = links.get("regulamento_url", "")
        draft.registration_url = links.get("registration_url", "")
        return draft
