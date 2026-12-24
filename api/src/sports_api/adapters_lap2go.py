"""Lap2Go public calendar and event pages."""

from sports_api.adapters_dates import parse_pt_date
from sports_api.adapters_html import HtmlNode, make_event_draft, node_lines, node_text
from sports_api.adapters_lines import NamedLength, named_length
from sports_api.adapters_phases import Phase, parse_euros
from sports_api.adapters_races import to_distance, with_phases
from sports_api.adapters_types import CalendarAdapter, DistanceDraft, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.modalities import classify_event, is_other_sport, sounds_like_running
from sports_api.textutil import kilometres_in, normalize_name
from sports_api.urls import absolute_url


class Lap2GoAdapter(CalendarAdapter):
    """Lap2Go calendar and event pages.

    Checked 2026-12-19: robots.txt allows both, and the terms cover registered
    users only. The calendar is one page that also lists past and other sports.
    """

    source_id = "lap2go"
    entry_urls = ("https://lap2go.com/pt/event/list",)
    card_selector = "a.event-item"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the running and walking events of the calendar.

        Args:
            page: Calendar page.

        Returns:
            Draft events.
        """
        cards = HTMLParser(page.body).css(self.card_selector)
        return [draft for card in cards if (draft := self._card(card, page.url)) is not None]

    def _card(self, card: HtmlNode, page_url: str) -> EventDraft | None:
        """Parse one card. Every field is a data attribute."""
        fields = card.attributes
        title = " ".join((fields.get("data-name") or "").split())
        start = parse_pt_date(fields.get("data-day") or "")
        if start is None or not title or not _is_running(card, title):
            return None
        url = absolute_url(page_url, fields.get("href") or "")
        return make_event_draft(
            self.source_id, url, url, title, start, "", municipality=fields.get("data-city") or ""
        )

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event page.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None without a name or date.
        """
        root = HTMLParser(page.body)
        title = _prop(root, "name")
        start = parse_pt_date(_prop(root, "startDate"))
        if not title or start is None:
            return None
        about = _prop(root, "description")
        draft = make_event_draft(self.source_id, page.url, page.url, title, start, "")
        draft.end_date = parse_pt_date(_prop(root, "endDate"))
        draft.municipality = node_text(root.css_first(".evento-local [itemprop=name]"))
        draft.organizer_name = _prop(root, "performer")[:200]
        draft.description = about[:1500]
        draft.registration_url = _link(root, page.url, "inscricao")
        draft.regulamento_url = _link(root, page.url, "regulamento")
        draft.distances = _priced(root, _races(root, about, draft.sub_discipline))
        return draft


def _is_running(card: HtmlNode, title: str) -> bool:
    """Return whether the icons, or the name when there is only a ticket, say running."""
    if is_other_sport(title) or card.css_first(".type-btt, .type-swim") is not None:
        return False
    return card.css_first(".type-run, .type-walk") is not None or sounds_like_running(title)


def _prop(root: HTMLParser, name: str) -> str:
    """Read one microdata value of the event."""
    for node in root.css(f'.evento-single-details [itemprop="{name}"]'):
        value = node.attributes.get("content")
        if value:
            return " ".join(value.split())
    return ""


def _link(root: HTMLParser, page_url: str, word: str) -> str:
    """Return the event's own page whose address has the word."""
    node = root.css_first(f'a[href*="/{word}.html"]')
    return absolute_url(page_url, node.attributes.get("href") or "") if node is not None else ""


def _races(root: HTMLParser, about: str, sub: str) -> list[DistanceDraft]:
    """Name the races after the price table, and take lengths from names or the text."""
    names = list(dict.fromkeys(node_text(node) for node in root.css(".td-fpprova")))
    found = [item for name in names if (item := named_length(name)) is not None]
    return [to_distance(item, sub) for item in found or _from_text(names, about)]


def _from_text(names: list[str], about: str) -> list[NamedLength]:
    """Take lengths from the text. A single one belongs to the single main race."""
    lengths = list(dict.fromkeys(kilometres_in(about)))
    mains = [name for name in names if _is_main_race(name)]
    if len(lengths) == 1 and len(mains) == 1:
        return [NamedLength(mains[0].capitalize(), lengths[0])]
    return [NamedLength(f"{km:g} km", km) for km in lengths]


def _is_main_race(name: str) -> bool:
    """Return whether a price row is neither the walk nor a youth race."""
    event_type, _, is_youth = classify_event(name)
    return event_type != "walk" and not is_youth


def _priced(root: HTMLParser, races: list[DistanceDraft]) -> list[DistanceDraft]:
    """Attach the price table. It has one row per race and age group."""
    phases: dict[str, Phase] = {}
    for table in root.css("table#fpTable"):
        headers = [node_lines(node) for node in table.css("th.th-fpdates")]
        for row in table.css("tbody tr"):
            name = normalize_name(node_text(row.css_first(".td-fpprova")))
            for dates, cell in zip(headers, row.css(".td-fpvalor"), strict=False):
                _add_cell(phases, dates, name, node_text(cell))
    ordered = sorted(phases.values(), key=lambda phase: phase.closes)
    return with_phases(races, ordered)


def _add_cell(phases: dict[str, Phase], dates: list[str], name: str, price: str) -> None:
    """Add one price. Age groups share a phase, so the regular, highest price is kept."""
    days = [day for text in dates if (day := parse_pt_date(text)) is not None]
    cents = parse_euros(price)
    if len(days) != 2 or cents is None:
        return
    label = f"{days[0]:%d/%m/%Y} a {days[1]:%d/%m/%Y}"
    phase = phases.setdefault(label, Phase(label, days[0], days[1]))
    phase.prices[name] = max(cents, phase.prices.get(name, 0))
