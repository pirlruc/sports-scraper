"""Source adapters. JSON and JSON-LD are preferred over HTML."""

import logging
from pathlib import Path

from sports_api.adapters_aaalgarve import AlgarveAdapter
from sports_api.adapters_aamadeira import MadeiraAdapter
from sports_api.adapters_aaporto import PortoAdapter
from sports_api.adapters_adac import CoimbraAdapter
from sports_api.adapters_aminhacorrida import AMinhaCorridaAdapter
from sports_api.adapters_bomsite import RecordePessoalAdapter, TrilhoPerdidoAdapter
from sports_api.adapters_dates import parse_pt_date
from sports_api.adapters_discovery import DiscoveryAdapter
from sports_api.adapters_eventon import PortugalRunningAdapter
from sports_api.adapters_html import (
    build_distances,
    detail_from_html,
    region_from_text,
)
from sports_api.adapters_ical import ical_events
from sports_api.adapters_islands import IslandsAdapter
from sports_api.adapters_jsonld import jsonld_events
from sports_api.adapters_lap2go import Lap2GoAdapter
from sports_api.adapters_maratonaclube import MaratonaClubeAdapter
from sports_api.adapters_portals import All4RunningAdapter, FpAtletismoAdapter
from sports_api.adapters_runporto import RunportoAdapter
from sports_api.adapters_tier1b import AcorrerAdapter
from sports_api.adapters_types import (
    SOURCE_IDS,
    Adapter,
    AdapterNotImplementedError,
    CalendarAdapter,
    DistanceDraft,
    EventDraft,
    HTMLParser,
    SkipAdapter,
    WindowDraft,
)
from sports_api.adapters_werun import WerunAdapter
from sports_api.adapters_xistarca import XistarcaAdapter
from sports_api.httpclient import FetchResult
from sports_api.modalities import classify_event
from sports_api.textutil import normalize_name

__all__ = [
    "SOURCE_IDS",
    "AMinhaCorridaAdapter",
    "AcorrerAdapter",
    "Adapter",
    "AdapterNotImplementedError",
    "AtrpAdapter",
    "AlgarveAdapter",
    "All4RunningAdapter",
    "CoimbraAdapter",
    "MadeiraAdapter",
    "MaratonaClubeAdapter",
    "PortoAdapter",
    "RunportoAdapter",
    "WerunAdapter",
    "CalendarAdapter",
    "DiscoveryAdapter",
    "DistanceDraft",
    "EventDraft",
    "FpAtletismoAdapter",
    "HTMLParser",
    "IslandsAdapter",
    "Lap2GoAdapter",
    "PortugalRunningAdapter",
    "RacefinderAdapter",
    "RecordePessoalAdapter",
    "SkipAdapter",
    "StopAndGoAdapter",
    "TrilhoPerdidoAdapter",
    "WindowDraft",
    "XistarcaAdapter",
    "build_registry",
    "is_adapter_disabled",
]

_LOG = logging.getLogger(__name__)


class AtrpAdapter(CalendarAdapter):
    """ATRP calendar. iCal is preferred, then JSON-LD, then an article list."""

    source_id = "atrp"
    entry_urls = ("https://atrp.pt/provas/?ical=1",)
    card_selector = "article.race"

    def next_pages(self, page: FetchResult) -> list[str]:
        """Return the calendar page when the feed has no content.

        Without events the feed is a 200 response of zero bytes, which could also
        be a fault. The calendar page says which one it is.

        Args:
            page: Feed or calendar page.

        Returns:
            The calendar page, or nothing.
        """
        return [] if page.body.strip() else ["https://atrp.pt/provas/"]

    def is_empty_calendar(self, page: FetchResult) -> bool:
        """Return whether the feed says that nothing is planned.

        The calendar page shows a notice when it has no events.

        Args:
            page: Calendar feed.

        Returns:
            True when the federation has published nothing.
        """
        if b"BEGIN:VCALENDAR" in page.body:
            return b"BEGIN:VEVENT" not in page.body
        return any(
            "nao existem eventos" in normalize_name(notice.text())
            for notice in HTMLParser(page.body).css(".tribe-events-c-messages__message--notice")
        )

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse an ATRP calendar page.

        Args:
            page: iCal, HTML, or a JSON document of events.

        Returns:
            Draft events.
        """
        events = ical_events(page.body, self.source_id, page.url)
        if events:
            return events
        events = jsonld_events(page.body, self.source_id, page.url)
        if events:
            return events
        events = _article_events(page.body, self.source_id, page.url)
        if not events and page.body.strip():
            _LOG.warning("atrp_zero_events", extra={"url": page.url})
        return events

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one ATRP event page.

        Args:
            page: iCal or HTML for a single event.

        Returns:
            The first draft on the page, when one exists.
        """
        found = self.discover(page)
        if found:
            return found[0]
        return detail_from_html(page, self.source_id)


class StopAndGoAdapter(SkipAdapter):
    """Stop and Go is excluded because its terms explicitly forbid scraping."""

    def __init__(self) -> None:
        """Register the source as a skip."""
        super().__init__("stopandgo")


class RacefinderAdapter(SkipAdapter):
    """Racefinder is excluded because its terms explicitly forbid scraping."""

    def __init__(self) -> None:
        """Register the source as a skip."""
        super().__init__("racefinder")


def is_adapter_disabled(adapter: Adapter) -> bool:
    """Return True when an adapter is excluded or gated off.

    Args:
        adapter: Registered source adapter.

    Returns:
        True when the worker must make zero HTTP requests for this adapter.
    """
    if isinstance(adapter, CalendarAdapter):
        return not adapter.enabled
    return isinstance(adapter, SkipAdapter)


def build_registry(
    islands_config: Path,
    *,
    private_noncommercial: bool = False,
    discovery: DiscoveryAdapter | None = None,
) -> dict[str, Adapter]:
    """Register every source id with Tier 1A enabled and Tier 1B gated.

    Args:
        islands_config: Path to the island watcher file.
        private_noncommercial: Enable Tier 1B opt-in adapters when True.
        discovery: Search discovery with its limits. It is off when absent.

    Returns:
        Adapters keyed by source id.
    """
    return {
        "atrp": AtrpAdapter(),
        "islands": IslandsAdapter(islands_config),
        "lap2go": Lap2GoAdapter(),
        "trilhoperdido": TrilhoPerdidoAdapter(),
        "recordepessoal": RecordePessoalAdapter(),
        "xistarca": XistarcaAdapter(),
        "werun": WerunAdapter(),
        "runporto": RunportoAdapter(),
        "maratonaclube": MaratonaClubeAdapter(),
        "aaporto": PortoAdapter(),
        "aaalgarve": AlgarveAdapter(),
        "adac": CoimbraAdapter(),
        "aamadeira": MadeiraAdapter(),
        "fpatletismo": FpAtletismoAdapter(enabled=private_noncommercial),
        "all4running": All4RunningAdapter(enabled=private_noncommercial),
        "portugal_running": PortugalRunningAdapter(enabled=private_noncommercial),
        "aminhacorrida": AMinhaCorridaAdapter(enabled=private_noncommercial),
        "acorrer": AcorrerAdapter(enabled=private_noncommercial),
        "search_discovery": discovery or DiscoveryAdapter(),
        "stopandgo": StopAndGoAdapter(),
        "racefinder": RacefinderAdapter(),
    }


def _article_events(body: bytes, source_id: str, page_url: str) -> list[EventDraft]:
    """Article events."""
    parser = HTMLParser(body)
    drafts: list[EventDraft] = []
    for node in parser.css("article.race"):
        name = node.css_first("h2")
        when = node.css_first("time")
        place = node.css_first(".municipality")
        if name is None or when is None:
            continue
        raw_when = when.attributes.get("datetime") or ""
        start = parse_pt_date(raw_when)
        if start is None:
            continue
        municipality = place.text(strip=True) if place is not None else ""
        title = name.text(strip=True)
        event_type, sub, is_youth = classify_event(title, sport_hint="trail")
        drafts.append(
            EventDraft(
                source_id=source_id,
                external_id=title,
                source_url=page_url,
                name=title,
                start_date=start,
                event_type=event_type,
                sub_discipline=sub,
                region=region_from_text(municipality),
                municipality=municipality,
                official_url=page_url,
                is_youth=is_youth,
                certifications=["ATRP"],
                distances=build_distances(title, "", sub),
            ),
        )
    return drafts
