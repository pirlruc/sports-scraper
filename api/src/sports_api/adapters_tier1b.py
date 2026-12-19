"""Tier 1B opt-in adapters (gated behind SCRAPER_PRIVATE_NONCOMMERCIAL=true)."""

import defusedxml.ElementTree as ET
from defusedxml.common import DefusedXmlException

from sports_api.adapters_html import (
    detail_from_html,
    html_card_drafts,
    parse_pt_date,
    region_from_text,
)
from sports_api.adapters_types import AdapterNotImplementedError, CalendarAdapter, EventDraft
from sports_api.httpclient import FetchResult
from sports_api.modalities import classify_event
from sports_api.urls import safe_http_url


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


class PortugalRunningAdapter(GatedTier1BAdapter):
    """Portugal Running sitemap and calendar adapter (opt-in Tier 1B)."""

    source_id = "portugal_running"
    entry_urls = ("https://www.portugalrunning.com/eventos/",)
    card_selector = "article"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse sitemap XML or event cards when Tier 1B is enabled.

        Args:
            page: Fetched XML sitemap or HTML page.

        Returns:
            List of draft events.
        """
        self.require_enabled()
        drafts = html_card_drafts(
            page.body,
            self.source_id,
            page.url,
            ("article.event", ".tribe-events-calendar-list__event", "article"),
        )
        if drafts:
            return drafts
        return _sitemap_urls_to_drafts(page.body, self.source_id)

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one Portugal Running detail page.

        Args:
            page: Fetched event page.

        Returns:
            Draft event or ``None``.
        """
        self.require_enabled()
        return detail_from_html(page, self.source_id)


class AMinhaCorridaAdapter(GatedTier1BAdapter):
    """A Minha Corrida ``/calendario/`` adapter (opt-in Tier 1B)."""

    source_id = "aminhacorrida"
    entry_urls = ("https://aminhacorrida.pt/calendario/",)
    card_selector = ".evento, article"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse A Minha Corrida calendar HTML when Tier 1B is enabled.

        Args:
            page: Fetched calendar HTML.

        Returns:
            List of draft events.
        """
        self.require_enabled()
        return html_card_drafts(
            page.body,
            self.source_id,
            page.url,
            (".evento", "article", ".event-card", "table tbody tr"),
        )

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one A Minha Corrida detail page.

        Args:
            page: Fetched event page.

        Returns:
            Draft event or ``None``.
        """
        self.require_enabled()
        return detail_from_html(page, self.source_id)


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


def _sitemap_urls_to_drafts(body: bytes, source_id: str) -> list[EventDraft]:
    """Extract dated event stubs from a sitemap XML document."""
    try:
        root = ET.fromstring(body)
    except (DefusedXmlException, SyntaxError):
        return []
    drafts: list[EventDraft] = []
    for loc in root.iter():
        if not loc.tag.endswith("loc") or not loc.text:
            continue
        url = safe_http_url(loc.text.strip())
        if not url:
            continue
        start = parse_pt_date(url)
        if start is None:
            continue
        slug_title = url.rstrip("/").rsplit("/", 1)[-1].replace("-", " ").title()
        event_type, sub, is_youth = classify_event(slug_title)
        drafts.append(
            EventDraft(
                source_id=source_id,
                external_id=url,
                source_url=url,
                name=slug_title,
                start_date=start,
                event_type=event_type,
                sub_discipline=sub,
                region=region_from_text(slug_title),
                official_url=url,
                is_youth=is_youth,
            )
        )
    return drafts
