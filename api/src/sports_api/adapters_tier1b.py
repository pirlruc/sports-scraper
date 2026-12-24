"""Tier 1B opt-in adapters (gated behind SCRAPER_PRIVATE_NONCOMMERCIAL=true)."""

from sports_api.adapters_html import detail_from_html, html_card_drafts
from sports_api.adapters_types import AdapterNotImplementedError, CalendarAdapter, EventDraft
from sports_api.httpclient import FetchResult


class GatedTier1BAdapter(CalendarAdapter):
    """Base adapter that skips when ``SCRAPER_PRIVATE_NONCOMMERCIAL`` is false."""

    def __init__(self, *, enabled: bool = False) -> None:
        """Store opt-in flag.

        Args:
            enabled: True only when ``SCRAPER_PRIVATE_NONCOMMERCIAL=true``.
        """
        self.enabled = enabled

    def require_enabled(self) -> None:
        """Stop when the source is gated off.

        Raises:
            AdapterNotImplementedError: The operator did not opt in.
        """
        if not self.enabled:
            raise AdapterNotImplementedError(self.source_id)


class AcorrerAdapter(GatedTier1BAdapter):
    """Acorrer factual metadata adapter (opt-in Tier 1B)."""

    source_id = "acorrer"
    entry_urls = ("https://acorrer.pt/eventos",)
    card_selector = ".event-card, article, .card"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse Acorrer event cards when Tier 1B is enabled.

        Args:
            page: Fetched calendar HTML.

        Returns:
            List of draft events.
        """
        self.require_enabled()
        return html_card_drafts(
            page.body, self.source_id, page.url, (".event-card", "article", ".card")
        )

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one Acorrer detail page.

        Args:
            page: Fetched event page.

        Returns:
            Draft event or ``None``.
        """
        self.require_enabled()
        return detail_from_html(page, self.source_id)
