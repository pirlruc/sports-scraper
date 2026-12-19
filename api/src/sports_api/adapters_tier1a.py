"""Tier 1A Portuguese running and trail running source adapters."""

from urllib.parse import urljoin

from sports_api.adapters_html import (
    HtmlNode,
    detail_from_html,
    make_event_draft,
    parse_pt_date,
)
from sports_api.adapters_types import CalendarAdapter, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.urls import safe_http_url


class FpAtletismoAdapter(CalendarAdapter):
    """Federação Portuguesa de Atletismo (FPA) TablePress calendar adapter."""

    source_id = "fpatletismo"
    entry_urls = ("https://fpatletismo.pt/calendario/",)
    card_selector = "table tbody tr"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse FPA TablePress calendar rows.

        Args:
            page: Fetched calendar HTML.

        Returns:
            List of draft events.
        """
        parser = HTMLParser(page.body)
        rows = parser.css("table.tablepress tbody tr") or parser.css("table tbody tr")
        drafts: list[EventDraft] = []
        for row in rows:
            draft = self._row_to_draft(row, page.url)
            if draft is not None:
                drafts.append(draft)
        return drafts

    def _row_to_draft(self, row: HtmlNode, page_url: str) -> EventDraft | None:
        """Convert one TablePress row into an EventDraft."""
        cells = [cell.text(strip=True) for cell in row.css("td")]
        if len(cells) < 2:
            return None
        joined = " ".join(cells)
        start = parse_pt_date(joined)
        title = _row_title(cells)
        if not title or start is None:
            return None
        municipality = cells[2] if len(cells) >= 3 else ""
        return make_event_draft(
            self.source_id,
            f"{title}:{start.isoformat()}",
            _row_url(row, page_url),
            title,
            start,
            joined,
            municipality=municipality,
            certifications=["FPA"],
        )

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one FPA event detail page.

        Args:
            page: Fetched event page.

        Returns:
            Draft event or ``None``.
        """
        return detail_from_html(page, self.source_id)


def _row_title(cells: list[str]) -> str:
    """Pick the first non-date text cell as the event title."""
    return next((c for c in cells if len(c) > 3 and parse_pt_date(c) is None), "")


def _row_url(row: HtmlNode, page_url: str) -> str:
    """Extract a sanitized href from a table row, falling back to ``page_url``."""
    link = row.css_first("a[href]")
    if link is None:
        return page_url
    return safe_http_url(urljoin(page_url, link.attributes.get("href") or "")) or page_url
