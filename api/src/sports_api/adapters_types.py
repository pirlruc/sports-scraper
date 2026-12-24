"""Shared adapter protocol, draft dataclasses, and source registry constants."""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Protocol

from selectolax import lexbor

from sports_api.httpclient import FetchResult

HTMLParser = lexbor.LexborHTMLParser
# Calendar pages and event pages read without settings.
PAGE_CAP = 20

DISCOVERY_ID = "search_discovery"
SOURCE_IDS = (
    "atrp",
    "islands",
    "lap2go",
    "trilhoperdido",
    "recordepessoal",
    "xistarca",
    "werun",
    "runporto",
    "maratonaclube",
    "aaporto",
    "aaalgarve",
    "adac",
    "aamadeira",
    "fpatletismo",
    "all4running",
    "portugal_running",
    "aminhacorrida",
    "acorrer",
    DISCOVERY_ID,
    "stopandgo",
    "racefinder",
)


class AdapterNotImplementedError(Exception):
    """The source is registered and does not yet have a parser."""


@dataclass
class WindowDraft:
    """One priced enrollment phase discovered for a distance."""

    phase_name: str
    # None when the source does not say. The first time it was seen is stored.
    opens_at: datetime | None
    closes_at: datetime
    price_cents: int
    federated_price_cents: int | None = None
    insurance_cents: int | None = None


@dataclass
class DistanceDraft:
    """One distance discovered from a source."""

    name: str
    distance_km: float
    sub_discipline: str
    elevation_gain_m: int | None = None
    elevation_loss_m: int | None = None
    max_altitude_m: int | None = None
    surface_type: str = "mixed"
    start_datetime: datetime | None = None
    cutoff_minutes: int | None = None
    aid_stations_count: int | None = None
    gpx_url: str = ""
    course_map_url: str = ""
    itra_points: int | None = None
    utmb_index_category: str = ""
    max_participants: int | None = None
    is_youth: bool = False
    min_age: int | None = None
    spots_remaining: int | None = None
    results_url: str = ""
    results_published_at: datetime | None = None
    price_cents: int | None = None
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    phase_name: str = "Regular"
    windows: list[WindowDraft] = field(default_factory=list)


@dataclass
class EventDraft:
    """An event before it is merged into the database."""

    source_id: str
    external_id: str
    source_url: str
    name: str
    start_date: date
    event_type: str
    sub_discipline: str
    region: str
    municipality: str = ""
    district: str = ""
    locality: str = ""
    end_date: date | None = None
    latitude: float | None = None
    longitude: float | None = None
    official_url: str = ""
    registration_url: str = ""
    regulamento_url: str = ""
    guia_do_atleta_url: str = ""
    news_url: str = ""
    results_url: str = ""
    results_published_at: datetime | None = None
    organizer_name: str = ""
    is_youth: bool = False
    certifications: list[str] = field(default_factory=list)
    circuits: list[str] = field(default_factory=list)
    description: str = ""
    distances: list[DistanceDraft] = field(default_factory=list)
    distances_complete: bool = False


class Adapter(Protocol):
    """A timing site or calendar."""

    source_id: str

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse an event list.

        Args:
            page: Fetched document.

        Returns:
            Draft events.
        """
        ...


class CalendarAdapter:
    """A source with calendar pages, and usually one page per event."""

    source_id: str = ""
    entry_urls: tuple[str, ...] = ()
    # Matches one event on a calendar page, parsed or not.
    card_selector: str = ""
    # False keeps the worker from making any request for the source.
    enabled: bool = True
    # False when the page of an event says nothing that its calendar does not.
    has_pages: bool = True

    def calendar_urls(self) -> list[str]:
        """Return the pages the crawl starts from.

        Returns:
            Absolute URLs.
        """
        return list(self.entry_urls)

    def next_pages(self, page: FetchResult) -> list[str]:
        """Return further calendar pages named by a fetched one.

        Args:
            page: Calendar page.

        Returns:
            Absolute URLs. Repeats are fine, the crawl reads each once.
        """
        del page
        return []

    def count_cards(self, page: FetchResult) -> int:
        """Count the events a calendar page shows, before parsing.

        Args:
            page: Calendar page.

        Returns:
            The number of cards.
        """
        return len(HTMLParser(page.body).css(self.card_selector)) if self.card_selector else 0

    def is_empty_calendar(self, page: FetchResult) -> bool:
        """Return whether the page is a valid calendar that has no events.

        Args:
            page: Calendar page.

        Returns:
            True when finding nothing is not a parser problem.
        """
        del page
        return False

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse a calendar page.

        Args:
            page: Fetched calendar.

        Returns:
            Draft events.
        """
        del page
        return []

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one event page.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None when the page is not an event.
        """
        return next(iter(self.discover(page)), None)


class SkipAdapter:
    """A registered source whose parser is not in this wave."""

    def __init__(self, source_id: str) -> None:
        """Remember the source id.

        Args:
            source_id: Registry key.
        """
        self.source_id = source_id

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Refuse to parse.

        Args:
            page: Unused document.

        Raises:
            AdapterNotImplementedError: Always.

        Returns:
            This method does not return.
        """
        raise AdapterNotImplementedError(self.source_id)
