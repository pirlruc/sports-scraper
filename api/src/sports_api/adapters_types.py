"""Shared adapter protocol, draft dataclasses, and source registry constants."""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Protocol

from selectolax import lexbor

from sports_api.httpclient import FetchResult

HTMLParser = lexbor.LexborHTMLParser
PAGE_CAP = 30

SOURCE_IDS = (
    "atrp",
    "islands",
    "lap2go",
    "trilhoperdido",
    "recordepessoal",
    "xistarca",
    "fpatletismo",
    "portugal_running",
    "aminhacorrida",
    "acorrer",
    "stopandgo",
    "racefinder",
)


class AdapterNotImplementedError(Exception):
    """The source is registered and does not yet have a parser."""


@dataclass
class WindowDraft:
    """One priced enrollment phase discovered for a distance."""

    phase_name: str
    opens_at: datetime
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
