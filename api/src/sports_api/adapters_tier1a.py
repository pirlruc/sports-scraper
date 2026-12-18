"""Tier 1A Portuguese running and trail running source adapters."""

from urllib.parse import urljoin

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from sports_api.adapters_html import (
    HtmlNode,
    detail_from_html,
    html_card_drafts,
    make_event_draft,
    parse_pt_date,
)
from sports_api.adapters_types import EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.urls import safe_http_url


class _WpRendered(BaseModel):
    """WordPress rendered text field."""

    model_config = ConfigDict(extra="ignore")
    rendered: str = ""


class _WpPost(BaseModel):
    """WordPress REST API event/post item."""

    model_config = ConfigDict(extra="ignore")
    id: int = 0
    link: str = ""
    date: str = ""
    title: _WpRendered = _WpRendered()
    excerpt: _WpRendered = _WpRendered()


_WP_LIST = TypeAdapter(list[_WpPost])


class _AspNetEventsMixin:
    """Shared event-list and detail parser for ASP.NET Portuguese timing portals."""

    source_id: str = ""

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse event cards from an ASP.NET timing calendar page.

        Args:
            page: Fetched calendar HTML.

        Returns:
            List of draft events.
        """
        return html_card_drafts(
            page.body,
            self.source_id,
            page.url,
            (
                ".event-card",
                ".race-card",
                "article",
                ".card",
                'a[href*="/evento/"]',
                "table tbody tr",
            ),
        )

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event detail page.

        Args:
            page: Fetched event page.

        Returns:
            Draft event or ``None``.
        """
        return detail_from_html(page, self.source_id)


class Lap2GoAdapter(_AspNetEventsMixin):
    """Lap2Go public calendar and event detail adapter."""

    source_id = "lap2go"


class TrilhoPerdidoAdapter(_AspNetEventsMixin):
    """Trilho Perdido public calendar and event detail adapter."""

    source_id = "trilhoperdido"


class RecordePessoalAdapter(_AspNetEventsMixin):
    """Recorde Pessoal public calendar and event detail adapter."""

    source_id = "recordepessoal"


class XistarcaAdapter:
    """Xistarca WordPress REST + HTML event adapter."""

    source_id = "xistarca"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse Xistarca WP REST JSON or HTML event cards.

        Args:
            page: Fetched JSON or HTML response.

        Returns:
            List of draft events.
        """
        wp_drafts = self._from_wp_json(page.body, page.url)
        if wp_drafts:
            return wp_drafts
        return html_card_drafts(
            page.body, self.source_id, page.url, ("article.event", "article", ".event-card")
        )

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one Xistarca event detail page.

        Args:
            page: Fetched event detail page.

        Returns:
            Draft event or ``None``.
        """
        return detail_from_html(page, self.source_id)

    def _from_wp_json(self, body: bytes, page_url: str) -> list[EventDraft]:
        """From wp json."""
        try:
            posts = _WP_LIST.validate_json(body)
        except ValidationError:
            return []
        drafts: list[EventDraft] = []
        for post in posts:
            start = parse_pt_date(post.date) or parse_pt_date(post.excerpt.rendered)
            title = post.title.rendered.strip()
            if not title or start is None:
                continue
            url = safe_http_url(post.link) or page_url
            drafts.append(
                make_event_draft(
                    self.source_id,
                    str(post.id or url),
                    url,
                    title,
                    start,
                    f"{title} {post.excerpt.rendered}",
                )
            )
        return drafts


class FpAtletismoAdapter:
    """Federação Portuguesa de Atletismo (FPA) TablePress calendar adapter."""

    source_id = "fpatletismo"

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
