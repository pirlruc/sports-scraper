"""Calendar of the Madeira athletics association."""

from sports_api.adapters_html import (
    node_url,
)
from sports_api.adapters_jsonld import jsonld_events
from sports_api.adapters_types import CalendarAdapter, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult


class MadeiraAdapter(CalendarAdapter):
    """Associação de Atletismo da Região Autónoma da Madeira, one page per month.

    Checked 2026-12-19: robots.txt only blocks the admin area, and there is no
    TDM reservation.
    """

    source_id = "aamadeira"
    entry_urls = ("http://atletismodamadeira.pt/events/",)
    card_selector = ".type-tribe_events"

    def next_pages(self, page: FetchResult) -> list[str]:
        """Return the next month while the current one has events.

        Args:
            page: Calendar page.

        Returns:
            Absolute URLs.
        """
        link = HTMLParser(page.body).css_first("a[rel='next'][href]")
        if link is None or not self.discover(page):
            return []
        return [node_url(link, page.url)]

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the structured data of a month.

        Args:
            page: Calendar page.

        Returns:
            Draft events. All of them are in Madeira.
        """
        drafts = jsonld_events(page.body, self.source_id, page.url)
        for draft in drafts:
            draft.region = "madeira"
            draft.district = "Ilha da Madeira"
        return drafts
