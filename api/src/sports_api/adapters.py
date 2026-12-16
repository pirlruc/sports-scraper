"""Source adapters. JSON and JSON-LD are preferred over HTML."""

from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError
from selectolax import lexbor

from sports_api.httpclient import FetchResult
from sports_api.sourcedocs_ld import _LD, SportsEventLd
from sports_api.sourcedocs_sg import (
    _STOPANDGO_EVENTS,
    _STOPANDGO_RESULTS,
    StopAndGoDistanceDoc,
    StopAndGoEventDoc,
    StopAndGoResultDoc,
)

HTMLParser = lexbor.LexborHTMLParser

SOURCE_IDS = (
    "stopandgo",
    "lap2go",
    "acorrer",
    "xistarca",
    "atrp",
    "portugal_running",
    "racefinder",
    "islands",
)
# Fixture contract recorded 2026-12-13. Live pages are not stored.
# ATRP and StopAndGo are the two working parsers. The others skip until a fixture exists.


class AdapterNotImplementedError(Exception):
    """The source is registered and does not yet have a parser."""


@dataclass
class DistanceDraft:
    """One distance discovered from a source."""

    name: str
    distance_km: float
    sub_discipline: str
    elevation_gain_m: int | None = None
    elevation_loss_m: int | None = None
    gpx_url: str = ""
    itra_points: int | None = None
    utmb_index_category: str = ""
    spots_remaining: int | None = None
    price_cents: int | None = None
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    phase_name: str = "Regular"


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
    results_url: str = ""
    organizer_name: str = ""
    certifications: list[str] = field(default_factory=list)
    description: str = ""
    distances: list[DistanceDraft] = field(default_factory=list)


@dataclass
class ResultDraft:
    """One leaderboard row."""

    bib_number: str
    athlete_name: str
    status: str
    team_name: str = ""
    gender: str = ""
    age_category: str = ""
    overall_rank: int | None = None
    gender_rank: int | None = None
    category_rank: int | None = None
    finish_clock: str = ""
    distance_name: str = ""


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

    def results(self, page: FetchResult) -> list[ResultDraft]:
        """Parse a leaderboard.

        Args:
            page: Fetched document.

        Returns:
            Result rows.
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

    def results(self, page: FetchResult) -> list[ResultDraft]:
        """Refuse to parse results.

        Args:
            page: Unused document.

        Raises:
            AdapterNotImplementedError: Always.

        Returns:
            This method does not return.
        """
        raise AdapterNotImplementedError(page.url)


class AtrpAdapter:
    """ATRP calendar. JSON-LD SportsEvent, then a simple article list."""

    source_id = "atrp"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse an ATRP calendar page.

        Args:
            page: HTML or a JSON document of events.

        Returns:
            Draft events.
        """
        events = _jsonld_events(page.body, self.source_id, page.url)
        if events:
            return events
        return _article_events(page.body, self.source_id, page.url)

    def results(self, page: FetchResult) -> list[ResultDraft]:
        """ATRP does not publish chip times in this wave.

        Args:
            page: Unused document.

        Returns:
            An empty list.
        """
        _ = page.url
        return []


class StopAndGoAdapter:
    """StopAndGo JSON calendar and leaderboard."""

    source_id = "stopandgo"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse a StopAndGo event JSON document.

        Args:
            page: JSON body.

        Returns:
            Draft events.
        """
        payload = _STOPANDGO_EVENTS.validate_json(page.body)
        return [_stopandgo_event(item, page.url) for item in payload.events]

    def results(self, page: FetchResult) -> list[ResultDraft]:
        """Parse a StopAndGo leaderboard JSON document.

        Args:
            page: JSON body.

        Returns:
            Result rows.
        """
        payload = _STOPANDGO_RESULTS.validate_json(page.body)
        return [_stopandgo_result(item) for item in payload.results]


class IslandsAdapter:
    """Configurable JSON-LD watchers for Madeira and the Azores."""

    source_id = "islands"

    def __init__(self, config_path: Path) -> None:
        """Load watcher URLs.

        Args:
            config_path: YAML file of regional calendars.
        """
        self.config_path = config_path

    def urls(self) -> list[str]:
        """Return configured watcher URLs.

        Returns:
            Absolute URLs.
        """
        return _watcher_urls(self.config_path.read_text(encoding="utf-8"))

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse JSON-LD from a regional calendar page.

        Args:
            page: HTML containing SportsEvent JSON-LD.

        Returns:
            Draft events.
        """
        return _jsonld_events(page.body, self.source_id, page.url)

    def results(self, page: FetchResult) -> list[ResultDraft]:
        """Regional calendars do not include chip results here.

        Args:
            page: Unused document.

        Returns:
            An empty list.
        """
        _ = page.url
        return []


def build_registry(islands_config: Path) -> dict[str, Adapter]:
    """Register every source id.

    Args:
        islands_config: Path to the island watcher file.

    Returns:
        Adapters keyed by source id.
    """
    registry: dict[str, Adapter] = {
        "atrp": AtrpAdapter(),
        "stopandgo": StopAndGoAdapter(),
        "islands": IslandsAdapter(islands_config),
    }
    for source_id in SOURCE_IDS:
        if source_id not in registry:
            registry[source_id] = SkipAdapter(source_id)
    return registry


def _jsonld_events(body: bytes, source_id: str, page_url: str) -> list[EventDraft]:
    """Jsonld events."""
    parser = HTMLParser(body)
    drafts: list[EventDraft] = []
    for node in parser.css('script[type="application/ld+json"]'):
        text = node.text(strip=True)
        if not text:
            continue
        drafts.extend(_events_from_ld(_parse_ld(text), source_id, page_url))
    return drafts


def _parse_ld(text: str) -> list[SportsEventLd]:
    """Parse ld."""
    try:
        parsed = _LD.validate_json(text)
    except ValidationError:
        return []
    if isinstance(parsed, list):
        return parsed
    return [parsed]


def _events_from_ld(items: list[SportsEventLd], source_id: str, page_url: str) -> list[EventDraft]:
    """Events from ld."""
    return [
        _sports_event(item, source_id, page_url)
        for item in items
        if item.type_name == "SportsEvent"
    ]


def _sports_event(item: SportsEventLd, source_id: str, page_url: str) -> EventDraft:
    """Sports event."""
    municipality = _locality(item)
    start = date.fromisoformat(item.startDate[:10])
    discipline = item.sport or "trail"
    event_type = "trail_running" if "trail" in discipline.casefold() else "road_running"
    sub = "trail" if event_type == "trail_running" else "road"
    region = _region_from_text(municipality + item.name)
    latitude, longitude = _coordinates(item)
    external = item.external_id or item.name
    return EventDraft(
        source_id=source_id,
        external_id=external,
        source_url=page_url,
        name=item.name,
        start_date=start,
        event_type=event_type,
        sub_discipline=sub,
        region=region,
        municipality=municipality,
        official_url=item.url or page_url,
        certifications=["ATRP"] if source_id == "atrp" else [],
        distances=[DistanceDraft(name=item.name, distance_km=10, sub_discipline=sub)],
        latitude=latitude,
        longitude=longitude,
        description=item.description,
    )


def _locality(item: SportsEventLd) -> str:
    """Locality."""
    if item.location is None or item.location.address is None:
        return ""
    return item.location.address.addressLocality


def _coordinates(item: SportsEventLd) -> tuple[float | None, float | None]:
    """Coordinates."""
    if item.location is None or item.location.geo is None:
        return None, None
    geo = item.location.geo
    if geo.latitude is None or geo.longitude is None:
        return None, None
    return float(geo.latitude), float(geo.longitude)


def _region_from_text(value: str) -> str:
    """Region from text."""
    folded = value.casefold()
    if "madeira" in folded or "santana" in folded or "porto moniz" in folded:
        return "madeira"
    if "açor" in folded or "acor" in folded or "ponta delgada" in folded:
        return "azores"
    return "mainland"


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
        start = date.fromisoformat(raw_when[:10])
        municipality = place.text(strip=True) if place is not None else ""
        drafts.append(
            EventDraft(
                source_id=source_id,
                external_id=name.text(strip=True),
                source_url=page_url,
                name=name.text(strip=True),
                start_date=start,
                event_type="trail_running",
                sub_discipline="trail",
                region=_region_from_text(municipality),
                municipality=municipality,
                official_url=page_url,
                certifications=["ATRP"],
                distances=[DistanceDraft(name="Trail", distance_km=21, sub_discipline="trail")],
            ),
        )
    return drafts


def _watcher_urls(text: str) -> list[str]:
    """Read watcher URLs from the islands file without a YAML loader."""
    found: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("url:"):
            found.append(line.split(":", 1)[1].strip())
    return found


def _stopandgo_event(item: StopAndGoEventDoc, page_url: str) -> EventDraft:
    """Stopandgo event."""
    return EventDraft(
        source_id="stopandgo",
        external_id=item.id,
        source_url=item.url or page_url,
        name=item.name,
        start_date=date.fromisoformat(item.date[:10]),
        event_type=item.event_type,
        sub_discipline=item.sub_discipline,
        region=item.region,
        municipality=item.municipality,
        district=item.district,
        registration_url=item.registration_url,
        regulamento_url=item.regulamento_url,
        results_url=item.results_url,
        organizer_name=item.organizer_name,
        distances=_stopandgo_distances(item.distances),
        description=item.description,
    )


def _stopandgo_distances(
    raw: list[StopAndGoDistanceDoc | int | str] | str | None,
) -> list[DistanceDraft]:
    """Stopandgo distances."""
    if not isinstance(raw, list):
        return []
    return [_stopandgo_distance(item) for item in raw if isinstance(item, StopAndGoDistanceDoc)]


def _stopandgo_distance(raw: StopAndGoDistanceDoc) -> DistanceDraft:
    """Stopandgo distance."""
    return DistanceDraft(
        name=raw.name,
        distance_km=raw.km,
        sub_discipline=raw.sub_discipline,
        elevation_gain_m=raw.elevation_gain_m,
        gpx_url=raw.gpx_url,
        spots_remaining=raw.spots_remaining,
        price_cents=raw.price_cents,
        opens_at=raw.opens_at,
        closes_at=raw.closes_at,
        phase_name=raw.phase_name,
    )


def _blank_int(value: int | str | None) -> int | None:
    """Blank int."""
    if isinstance(value, int):
        return value
    if value is None or value == "":
        return None
    return int(value)


def _stopandgo_result(item: StopAndGoResultDoc) -> ResultDraft:
    """Stopandgo result."""
    return ResultDraft(
        bib_number=item.bib,
        athlete_name=item.name,
        status=item.status,
        team_name=item.team,
        gender=item.gender,
        age_category=item.category,
        overall_rank=_blank_int(item.rank),
        finish_clock=item.time,
        distance_name=item.distance,
    )
