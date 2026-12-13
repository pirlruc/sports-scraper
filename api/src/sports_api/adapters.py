"""Source adapters. JSON and JSON-LD are preferred over HTML."""

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Protocol

import yaml
from selectolax import lexbor

from sports_api.httpclient import FetchResult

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
        raise AdapterNotImplementedError(self.source_id)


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
        del page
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
        payload = json.loads(page.body)
        drafts: list[EventDraft] = []
        for item in payload.get("events", []):
            drafts.append(_stopandgo_event(item, page.url))
        return drafts

    def results(self, page: FetchResult) -> list[ResultDraft]:
        """Parse a StopAndGo leaderboard JSON document.

        Args:
            page: JSON body.

        Returns:
            Result rows.
        """
        payload = json.loads(page.body)
        return [_stopandgo_result(item) for item in payload.get("results", [])]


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
        document = yaml.safe_load(self.config_path.read_text(encoding="utf-8"))
        return [str(item["url"]) for item in document.get("watchers", [])]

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
        del page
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
        drafts.extend(_events_from_json(json.loads(text), source_id, page_url))
    return drafts


def _events_from_json(payload: object, source_id: str, page_url: str) -> list[EventDraft]:
    """Events from json."""
    items = payload if isinstance(payload, list) else [payload]
    drafts: list[EventDraft] = []
    for item in items:
        if isinstance(item, dict) and item.get("@type") == "SportsEvent":
            drafts.append(_sports_event(item, source_id, page_url))
    return drafts


def _sports_event(item: dict[str, object], source_id: str, page_url: str) -> EventDraft:
    """Sports event."""
    location = item.get("location") if isinstance(item.get("location"), dict) else {}
    address = location.get("address") if isinstance(location, dict) else {}
    municipality = ""
    if isinstance(address, dict):
        municipality = str(address.get("addressLocality", ""))
    start = date.fromisoformat(str(item.get("startDate", ""))[:10])
    discipline = str(item.get("sport", "trail"))
    event_type = "trail_running" if "trail" in discipline.casefold() else "road_running"
    sub = "trail" if event_type == "trail_running" else "road"
    region = _region_from_text(municipality + str(item.get("name", "")))
    geo = location.get("geo") if isinstance(location, dict) else None
    latitude, longitude = _geo(geo)
    return EventDraft(
        source_id=source_id,
        external_id=str(item.get("@id", item.get("name", ""))),
        source_url=page_url,
        name=str(item.get("name", "")),
        start_date=start,
        event_type=event_type,
        sub_discipline=sub,
        region=region,
        municipality=municipality,
        official_url=str(item.get("url", page_url)),
        certifications=["ATRP"] if source_id == "atrp" else [],
        distances=[
            DistanceDraft(name=str(item.get("name", "")), distance_km=10, sub_discipline=sub)
        ],
        latitude=latitude,
        longitude=longitude,
        description=str(item.get("description", "")),
    )


def _geo(geo: object) -> tuple[float | None, float | None]:
    """Geo."""
    if not isinstance(geo, dict):
        return None, None
    lat = geo.get("latitude")
    lon = geo.get("longitude")
    if lat is None or lon is None:
        return None, None
    return float(str(lat)), float(str(lon))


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


def _stopandgo_event(item: dict[str, object], page_url: str) -> EventDraft:
    """Stopandgo event."""
    raw_distances = item.get("distances", [])
    distances = []
    if isinstance(raw_distances, list):
        for raw in raw_distances:
            if isinstance(raw, dict):
                distances.append(_stopandgo_distance(raw))
    sub = str(item.get("sub_discipline", "road"))
    return EventDraft(
        source_id="stopandgo",
        external_id=str(item.get("id", "")),
        source_url=str(item.get("url", page_url)),
        name=str(item.get("name", "")),
        start_date=date.fromisoformat(str(item.get("date", ""))[:10]),
        event_type=str(item.get("event_type", "road_running")),
        sub_discipline=sub,
        region=str(item.get("region", "mainland")),
        municipality=str(item.get("municipality", "")),
        district=str(item.get("district", "")),
        registration_url=str(item.get("registration_url", "")),
        regulamento_url=str(item.get("regulamento_url", "")),
        results_url=str(item.get("results_url", "")),
        organizer_name=str(item.get("organizer_name", "")),
        distances=distances,
        description=str(item.get("description", "")),
    )


def _stopandgo_distance(raw: dict[str, object]) -> DistanceDraft:
    """Stopandgo distance."""
    return DistanceDraft(
        name=str(raw.get("name", "")),
        distance_km=float(str(raw.get("km", 0))),
        sub_discipline=str(raw.get("sub_discipline", "road")),
        elevation_gain_m=_optional_int(raw.get("elevation_gain_m")),
        gpx_url=str(raw.get("gpx_url", "")),
        spots_remaining=_optional_int(raw.get("spots_remaining")),
        price_cents=_optional_int(raw.get("price_cents")),
        opens_at=_optional_datetime(raw.get("opens_at")),
        closes_at=_optional_datetime(raw.get("closes_at")),
        phase_name=str(raw.get("phase_name", "Regular")),
    )


def _optional_int(value: object) -> int | None:
    """Optional int."""
    if value is None or value == "":
        return None
    return int(str(value))


def _optional_datetime(value: object) -> datetime | None:
    """Optional datetime."""
    if value is None or value == "":
        return None
    return datetime.fromisoformat(str(value))


def _stopandgo_result(item: dict[str, object]) -> ResultDraft:
    """Stopandgo result."""
    return ResultDraft(
        bib_number=str(item.get("bib", "")),
        athlete_name=str(item.get("name", "")),
        status=str(item.get("status", "finished")),
        team_name=str(item.get("team", "")),
        gender=str(item.get("gender", "")),
        age_category=str(item.get("category", "")),
        overall_rank=_optional_int(item.get("rank")),
        finish_clock=str(item.get("time", "")),
        distance_name=str(item.get("distance", "")),
    )
