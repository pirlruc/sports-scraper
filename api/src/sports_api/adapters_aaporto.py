"""Season table of the Porto athletics association."""

import re
from datetime import date

from sports_api.adapters_dates import safe_date
from sports_api.adapters_html import (
    HtmlNode,
    make_event_draft,
    node_text,
)
from sports_api.adapters_types import CalendarAdapter, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.modalities import is_other_sport

_TENTATIVE = re.compile(r"\?{2,}|\badiad[oa]\b", re.IGNORECASE)


_ABROAD = re.compile(r"\((?!POR\))[A-Z]{3}\)")


_NO_PLACE = re.compile(r"\ba des[a-z]+nar\b|\ba definir\b", re.IGNORECASE)


class PortoAdapter(CalendarAdapter):
    """Associação de Atletismo do Porto, one table per season.

    Checked 2026-12-19: robots.txt only blocks the PDF generator. The table has
    no event pages, so every race points at the calendar.
    """

    source_id = "aaporto"
    entry_urls = ("https://aaporto.pt/pagCalendario.php",)
    card_selector = "table.tblProg tbody tr td:nth-child(6)"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the season table.

        Args:
            page: Calendar page.

        Returns:
            Draft events in Portugal.
        """
        root = HTMLParser(page.body)
        year = _season_year(root)
        if not year:
            return []
        rows = root.css("table.tblProg tr")
        return [draft for row in rows if (draft := self._row(row, year, page.url)) is not None]

    def _row(self, row: HtmlNode, year: int, page_url: str) -> EventDraft | None:
        """Parse ``10/10 a 11/10 | name | place | organizer | type | info``."""
        cells = row.css("td")
        if len(cells) < 6:
            return None
        days = [_season_day(text, year) for text in node_text(cells[0]).split(" a ")]
        title, place = node_text(cells[1].css_first("b")), node_text(cells[2])
        start = days[0]
        if start is None or not _is_race(title) or _ABROAD.search(place):
            return None
        place = "" if _NO_PLACE.search(place) else place
        kind = node_text(cells[4])
        key = f"{title}:{start.isoformat()}"
        draft = make_event_draft(
            self.source_id, key, page_url, title, start, kind, municipality=place
        )
        draft.end_date = days[-1] if len(days) > 1 else None
        draft.organizer_name = node_text(cells[3]).strip("-")
        return draft


def _is_race(title: str) -> bool:
    """Return whether a row is a confirmed event of this catalog."""
    return bool(title) and not _TENTATIVE.search(title) and not is_other_sport(title)


def _season_year(root: HTMLParser) -> int:
    """Return the first year of the season shown, or 0 when the page does not say."""
    for node in root.css(".se_pc_epoca.ativa"):
        label = re.fullmatch(r"(\d{4})/\d{4}", node_text(node))
        if label is not None:
            return int(label.group(1))
    return 0


def _season_day(text: str, year: int) -> date | None:
    """Read ``10/10``. A season starts in October of its first year."""
    day, _, month = text.strip().partition("/")
    if not day.isdigit() or not month.isdigit():
        return None
    return safe_date(year if int(month) >= 10 else year + 1, int(month), int(day))
