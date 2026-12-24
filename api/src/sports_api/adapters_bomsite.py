"""Trilho Perdido and Recorde Pessoal. Both sites come from the same vendor."""

from urllib.parse import urljoin

from sports_api.adapters_dates import parse_pt_date, parse_pt_days
from sports_api.adapters_html import HtmlNode, make_event_draft, node_lines, node_text
from sports_api.adapters_lines import parse_clock_time
from sports_api.adapters_phases import listed_prices
from sports_api.adapters_races import races_from_lines, with_phases
from sports_api.adapters_types import CalendarAdapter, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.textutil import normalize_name
from sports_api.urls import safe_http_url

_NOT_KEPT = ("lista de inscritos", "listainscritos", "/info", "quero-inscrever-me")


class _BomsiteAdapter(CalendarAdapter):
    """Event pages with a fixed header and free text below it."""

    card_selector = ".eventos .evento"
    title_selector = ".eventoTitulo .titulosPaginasBold, h1 span"

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event page.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None without a title or date.
        """
        root = HTMLParser(page.body)
        title = node_text(root.css_first(self.title_selector))
        lines = node_lines(root.css_first(".cssTexto"))
        header = [node_text(node) for node in root.css(".dataEvento div")]
        days = parse_pt_days(" ".join(header)) or parse_pt_days(_after_heading(lines, "data"))
        if not title or days is None:
            return None
        start, end = days
        draft = make_event_draft(self.source_id, page.url, page.url, title, start, "")
        draft.end_date = end
        races = races_from_lines(lines, start, draft.sub_discipline, _clock(header))
        if not any(race.windows for race in races):
            deadline = parse_pt_date(_after_heading(lines, "data limite"))
            races = with_phases(races, listed_prices(lines, deadline, start))
        draft.distances = races
        draft.municipality = _place(root, lines)
        draft.organizer_name = _after_heading(lines, "organizacao")[:200]
        draft.description = " ".join(lines)[:1500]
        _add_links(draft, root, page.url)
        return draft


class TrilhoPerdidoAdapter(_BomsiteAdapter):
    """Trilho Perdido calendar and event pages.

    Checked 2026-12-19: robots.txt allows /eventos and /evento/, and the terms
    cover registrations only. The calendar also lists BTT.
    """

    source_id = "trilhoperdido"
    entry_urls = ("https://www.trilhoperdido.com/eventos",)

    def next_pages(self, page: FetchResult) -> list[str]:
        """Return the numbered pages below the list.

        Args:
            page: Calendar page.

        Returns:
            Absolute URLs.
        """
        numbers = [
            node.attributes.get("data-pagina") or ""
            for node in HTMLParser(page.body).css(".paginacao [data-pagina]")
        ]
        return [f"{self.entry_urls[0]}?pag={number}" for number in numbers if number.isdigit()]

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the event cards. Cycling events are left out.

        Args:
            page: Calendar page.

        Returns:
            Draft events.
        """
        cards = HTMLParser(page.body).css(self.card_selector)
        return [draft for card in cards if (draft := self._card(card, page.url)) is not None]

    def _card(self, card: HtmlNode, page_url: str) -> EventDraft | None:
        """Parse one card."""
        place = node_text(card.css_first(".localidade"))
        category = node_text(card.css_first(".categoria")).removesuffix(place).strip()
        start = parse_pt_date(node_text(card.css_first(".data")))
        title = node_text(card.css_first(".titulo"))
        link = card.css_first("a[href]")
        if start is None or not title or link is None or category in {"BTT", "Ciclismo"}:
            return None
        url = urljoin(page_url, link.attributes.get("href") or "")
        return make_event_draft(
            self.source_id, url, url, title, start, category, municipality=place
        )


class RecordePessoalAdapter(_BomsiteAdapter):
    """Recorde Pessoal calendar and event pages.

    Checked 2026-12-19: robots.txt allows /eventos and /evento/. The site also
    lists cycling, so only the two running categories are read.
    """

    source_id = "recordepessoal"
    card_selector = ".eventosContainer .evento"
    # ``pagina=-1`` is the site's own "ver todos" link.
    entry_urls = (
        "https://www.recordepessoal.pt/eventos?pagina=-1&cat=trail",
        "https://www.recordepessoal.pt/eventos?pagina=-1&cat=atletismo",
    )

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the event cards.

        Args:
            page: Calendar page of one category.

        Returns:
            Draft events.
        """
        hint = "trail" if "cat=trail" in page.url else ""
        cards = HTMLParser(page.body).css(self.card_selector)
        return [draft for card in cards if (draft := self._card(card, page.url, hint)) is not None]

    def _card(self, card: HtmlNode, page_url: str, hint: str) -> EventDraft | None:
        """Parse one card."""
        start = parse_pt_date(node_text(card.css_first(".data")))
        title = node_text(card.css_first(".titulo"))
        link = card.css_first("a.saibaMais[href]")
        if start is None or not title or link is None:
            return None
        url = urljoin(page_url, link.attributes.get("href") or "")
        place = node_text(card.css_first(".local"))
        return make_event_draft(self.source_id, url, url, title, start, hint, municipality=place)


def _clock(header: list[str]) -> tuple[int, int] | None:
    """Read ``15h30`` from the event header."""
    for text in header:
        clock = parse_clock_time(text)
        if clock is not None:
            return clock
    return None


def _place(root: HTMLParser, lines: list[str]) -> str:
    """Read the place from the header, else from the text."""
    header = [node_text(node) for node in root.css(".localEvento div")]
    return header[-1] if header else _after_heading(lines, "localidade")[:120]


def _after_heading(lines: list[str], heading: str) -> str:
    """Return the line below a heading, or the rest of the heading's own line."""
    for number, line in enumerate(lines):
        folded = normalize_name(line)
        if not folded.startswith(heading) or len(line) > 120:
            continue
        rest = line.partition(":")[2].strip()
        return rest or (lines[number + 1] if number + 1 < len(lines) else "")
    return ""


def _add_links(draft: EventDraft, root: HTMLParser, page_url: str) -> None:
    """Set the registration and regulamento links. Lists of entrants are never kept."""
    links = [
        (normalize_name(f"{node_text(node)} {url}"), url)
        for node in root.css("a[href]")
        if (url := safe_http_url(urljoin(page_url, node.attributes.get("href") or "")))
    ]
    kept = [(label, url) for label, url in links if not _has_any(label, _NOT_KEPT)]
    draft.registration_url = _first_link(kept, ("inscrever", "/inscricao/"))
    draft.regulamento_url = _first_link(kept, ("regulamento",))


def _has_any(text: str, words: tuple[str, ...]) -> bool:
    """Return whether the text has one of the words."""
    return any(word in text for word in words)


def _first_link(links: list[tuple[str, str]], words: tuple[str, ...]) -> str:
    """Return the first address whose label has one of the words."""
    return next((url for label, url in links if _has_any(label, words)), "")
