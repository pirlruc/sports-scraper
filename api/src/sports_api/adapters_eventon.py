"""Portugal Running, a calendar built with EventON (Tier 1B)."""

import re
from datetime import UTC, date, datetime
from html import unescape

from sports_api.adapters_html import (
    HtmlNode,
    detail_from_html,
    extract_doc_links,
    make_event_draft,
    node_attr,
    node_text,
    node_url,
)
from sports_api.adapters_jsonld import jsonld_events, jsonld_offers
from sports_api.adapters_lines import named_lengths
from sports_api.adapters_races import to_distance
from sports_api.adapters_tier1b import GatedTier1BAdapter
from sports_api.adapters_types import EventDraft, HTMLParser
from sports_api.circuits import settle_circuits
from sports_api.httpclient import FetchResult
from sports_api.modalities import is_other_sport
from sports_api.sourcedocs_ld import OfferLd
from sports_api.textutil import normalize_name
from sports_api.urls import safe_http_url

_SITE = "https://www.portugalrunning.com"
_MONTHS = (
    *("janeiro", "fevereiro", "marco", "abril", "maio", "junho"),
    *("julho", "agosto", "setembro", "outubro", "novembro", "dezembro"),
)
# A hint for names that say no type. The first one that the card has wins.
_HINTS = (
    ("obstaculos", "obstaculos"),
    ("corta-mato", "corta-mato"),
    ("corrida", "corrida"),
    ("maratona", "corrida"),
    ("milha", "corrida"),
    ("trail", "trail"),
    ("caminhada", "caminhada"),
)
# ``Porto Trail Series (AAP)`` ends in the initials of the association.
_INITIALS = re.compile(r"\s*\(A[A-Za-z]+\)\s*$")


class PortugalRunningAdapter(GatedTier1BAdapter):
    """Portugal Running, one page per month and one per race.

    Checked 2026-12-24: robots.txt allows these pages. The prices in the structured
    data ignore the phases, so they are left out.
    """

    source_id = "portugal_running"
    entry_urls = (
        f"{_SITE}/calendario-de-corridas/",
        *(f"{_SITE}/corridas-{month}/" for month in _MONTHS),
    )
    card_selector = ".eventon_list_event[data-time]"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the cards of a calendar page.

        Args:
            page: Fetched calendar.

        Returns:
            Draft events. Other sports are left out.
        """
        self.require_enabled()
        cards = HTMLParser(page.body).css(self.card_selector)
        drafts = (_card_draft(card, self.source_id, page.url) for card in cards)
        return [draft for draft in drafts if draft is not None]

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event page.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None when the page is not an event.
        """
        self.require_enabled()
        draft = next(iter(jsonld_events(page.body, self.source_id, page.url)), None)
        if draft is None:
            return detail_from_html(page, self.source_id)
        links = extract_doc_links(HTMLParser(page.body), page.url)
        draft.regulamento_url = links.get("regulamento_url", "")
        _add_offers(draft, jsonld_offers(page.body))
        return draft


def _card_draft(card: HtmlNode, source_id: str, page_url: str) -> EventDraft | None:
    """Read one card. None without a name or a day, or outside the catalog."""
    title = node_text(card.css_first("[itemprop='name']"))
    days = _days(node_attr(card, "data-time"))
    hint = _hint(card)
    if not title or days is None or not hint or is_other_sport(title):
        return None
    url = node_url(card.css_first("a[href*='/eventos/']"), page_url)
    place = node_attr(card.css_first(".event_location_attrs"), "data-location_name")
    draft = make_event_draft(source_id, url, url, title, days[0], hint, municipality=place)
    draft.end_date = days[1] if days[1] > days[0] else None
    draft.circuits = settle_circuits([_circuit(name) for name in _terms(card, "event_type_5")])
    return draft


def _terms(card: HtmlNode, name: str) -> list[str]:
    """Return the labels that a card has in one of its lists."""
    return [node_attr(node, "data-v") for node in card.css(f"em[data-filter='{name}']")]


def _hint(card: HtmlNode) -> str:
    """Return the word that says what the races are. Empty for another sport or country."""
    if "Portugal" not in (_terms(card, "event_type_2") or ["Portugal"]):
        return ""
    # A race for children beside the others does not make the event one for children.
    folded = normalize_name(" ".join(_terms(card, "event_type"))).replace(" kids", "")
    return next((hint for word, hint in _HINTS if word in folded), "")


def _days(value: str) -> tuple[date, date] | None:
    """Read ``1801872000-1802044799``, the first and last second in UTC."""
    seconds = re.fullmatch(r"(\d{9,10})-(\d{9,10})", value)
    if seconds is None:
        return None
    first, last = (datetime.fromtimestamp(int(part), UTC).date() for part in seconds.groups())
    return first, last


def _circuit(label: str) -> str:
    """Write ``ATRP - Circuito`` in the order of the other names."""
    return "Circuito da ATRP" if label.startswith("ATRP") else _INITIALS.sub("", label)


def _add_offers(draft: EventDraft, offers: list[OfferLd]) -> None:
    """Take the races and the address to sign up from the offers."""
    races = [to_distance(item, draft.sub_discipline) for item in named_lengths(_names(offers))]
    draft.distances = races or draft.distances
    urls = (safe_http_url(offer.url) for offer in offers)
    draft.registration_url = next((url for url in urls if url and url != draft.source_url), "")


def _names(offers: list[OfferLd]) -> list[str]:
    """Return the names of the offers."""
    return [unescape(offer.name) for offer in offers]
