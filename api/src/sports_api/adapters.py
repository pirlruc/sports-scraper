"""Source adapters. JSON and JSON-LD are preferred over HTML."""

import logging
from datetime import date, timedelta
from pathlib import Path

from pydantic import ValidationError

from sports_api.adapters_html import (
    build_distances,
    detail_from_html,
    html_card_drafts,
    region_from_text,
)
from sports_api.adapters_tier1a import (
    FpAtletismoAdapter,
    Lap2GoAdapter,
    RecordePessoalAdapter,
    TrilhoPerdidoAdapter,
    XistarcaAdapter,
)
from sports_api.adapters_tier1b import (
    AcorrerAdapter,
    AMinhaCorridaAdapter,
    PortugalRunningAdapter,
)
from sports_api.adapters_types import (
    PAGE_CAP,
    SOURCE_IDS,
    Adapter,
    AdapterNotImplementedError,
    DistanceDraft,
    EventDraft,
    HTMLParser,
    SkipAdapter,
    WindowDraft,
)
from sports_api.httpclient import FetchResult
from sports_api.modalities import classify_event
from sports_api.sourcedocs_ld import _LD, SportsEventLd

__all__ = [
    "PAGE_CAP",
    "SOURCE_IDS",
    "AMinhaCorridaAdapter",
    "AcorrerAdapter",
    "Adapter",
    "AdapterNotImplementedError",
    "AtrpAdapter",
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
    "page_urls",
]

_LOG = logging.getLogger(__name__)


class AtrpAdapter:
    """ATRP calendar. iCal is preferred, then JSON-LD, then an article list."""

    source_id = "atrp"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse an ATRP calendar page.

        Args:
            page: iCal, HTML, or a JSON document of events.

        Returns:
            Draft events.
        """
        events = _ical_events(page.body, self.source_id, page.url)
        if events:
            return events
        events = _jsonld_events(page.body, self.source_id, page.url)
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


class IslandsAdapter:
    """JSON-LD and HTML watchers for Madeira and the Azores."""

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
        """Parse JSON-LD or HTML cards from a regional calendar page.

        Args:
            page: HTML containing SportsEvent JSON-LD or event cards.

        Returns:
            Draft events.
        """
        drafts = _jsonld_events(page.body, self.source_id, page.url)
        if drafts:
            return drafts
        return html_card_drafts(
            page.body, self.source_id, page.url, ("article", ".event-card", ".race-card")
        )

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one regional event detail page.

        Args:
            page: Fetched event page.

        Returns:
            Draft event or ``None``.
        """
        drafts = _jsonld_events(page.body, self.source_id, page.url)
        if drafts:
            return drafts[0]
        return detail_from_html(page, self.source_id)


def page_urls(first: str, total: int) -> list[str]:
    """Build a paged list and stop at the hard cap.

    Args:
        first: URL of page 1.
        total: Pages the source claims to have.

    Returns:
        At most ``PAGE_CAP`` URLs.
    """
    count = min(max(total, 0), PAGE_CAP)
    if count == 0:
        return []
    urls = [first]
    for number in range(2, count + 1):
        join = "&" if "?" in first else "?"
        urls.append(f"{first}{join}page={number}")
    return urls


def is_adapter_disabled(adapter: Adapter) -> bool:
    """Return True when an adapter is excluded or gated off.

    Args:
        adapter: Registered source adapter.

    Returns:
        True when the worker must make zero HTTP requests for this adapter.
    """
    if isinstance(adapter, (SkipAdapter, StopAndGoAdapter, RacefinderAdapter)):
        return True
    if isinstance(adapter, (PortugalRunningAdapter, AMinhaCorridaAdapter, AcorrerAdapter)):
        return not adapter.enabled
    return False


def build_registry(
    islands_config: Path, *, private_noncommercial: bool = False
) -> dict[str, Adapter]:
    """Register every source id with Tier 1A enabled and Tier 1B gated.

    Args:
        islands_config: Path to the island watcher file.
        private_noncommercial: Enable Tier 1B opt-in adapters when True.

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
        "fpatletismo": FpAtletismoAdapter(),
        "portugal_running": PortugalRunningAdapter(enabled=private_noncommercial),
        "aminhacorrida": AMinhaCorridaAdapter(enabled=private_noncommercial),
        "acorrer": AcorrerAdapter(enabled=private_noncommercial),
        "stopandgo": StopAndGoAdapter(),
        "racefinder": RacefinderAdapter(),
    }


def _unfold_ical(text: str) -> str:
    """Unfold RFC 5545 folded lines."""
    return text.replace("\r\n ", "").replace("\r\n\t", "").replace("\n ", "").replace("\n\t", "")


def _ical_events(body: bytes, source_id: str, page_url: str) -> list[EventDraft]:
    """Ical events."""
    text = _unfold_ical(body.decode("utf-8", errors="replace"))
    if "BEGIN:VCALENDAR" not in text:
        return []
    drafts: list[EventDraft] = []
    for block in _vevent_blocks(text):
        draft = _ical_draft(_ical_fields(block), source_id, page_url)
        if draft is not None:
            drafts.append(draft)
    return drafts


def _vevent_blocks(text: str) -> list[str]:
    """Vevent blocks."""
    blocks: list[str] = []
    current: list[str] = []
    inside = False
    for line in text.splitlines():
        if line.startswith("BEGIN:VEVENT"):
            inside = True
            current = []
        elif line.startswith("END:VEVENT"):
            inside = False
            blocks.append("\n".join(current))
        elif inside:
            current.append(line)
    return blocks


def _ical_fields(block: str) -> dict[str, str]:
    """Ical fields."""
    fields: dict[str, str] = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.split(";", 1)[0]] = value.strip()
    return fields


def _ical_draft(fields: dict[str, str], source_id: str, page_url: str) -> EventDraft | None:
    """Ical draft."""
    name = fields.get("SUMMARY", "").strip()
    start = _ical_day(fields.get("DTSTART", ""))
    if not name or start is None:
        return None
    end_date = _ical_end_date(fields.get("DTEND", ""), start)
    municipality, district = _place_pair(fields.get("LOCATION", ""))
    link = fields.get("URL", page_url)
    event_type, sub, is_youth = classify_event(name, fields.get("DESCRIPTION", ""))
    return EventDraft(
        source_id=source_id,
        external_id=fields.get("UID", name),
        source_url=link,
        name=name,
        start_date=start,
        end_date=end_date,
        event_type=event_type,
        sub_discipline=sub,
        region=region_from_text(f"{municipality} {district} {name}"),
        municipality=municipality,
        district=district,
        official_url=link,
        is_youth=is_youth,
        certifications=["ATRP"],
        distances=build_distances(name, fields.get("DESCRIPTION", ""), sub),
    )


def _ical_end_date(raw_end: str, start: date) -> date | None:
    """Resolve inclusive end date from an RFC 5545 DTEND value."""
    parsed = _ical_day(raw_end)
    if parsed is None or parsed <= start:
        return None
    if "T" not in raw_end:
        candidate = parsed - timedelta(days=1)
        return candidate if candidate >= start else start
    return parsed


def _ical_day(value: str) -> date | None:
    """Ical day."""
    head = value.split("T", 1)[0]
    if len(head) != 8 or not head.isdigit():
        return None
    return date(int(head[0:4]), int(head[4:6]), int(head[6:8]))


def _place_pair(value: str) -> tuple[str, str]:
    """Place pair."""
    parts = [part.strip() for part in value.split(",") if part.strip()]
    if len(parts) >= 2:
        return parts[0], parts[1]
    if parts:
        return parts[0], ""
    return "", ""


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
    event_type, sub, is_youth = classify_event(item.name, item.description, item.sport or "")
    region = region_from_text(municipality + item.name)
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
        is_youth=is_youth,
        certifications=["ATRP"] if source_id == "atrp" else [],
        distances=build_distances(item.name, item.description, sub),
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


def _watcher_urls(text: str) -> list[str]:
    """Watcher urls."""
    found: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("url:"):
            found.append(stripped.split(":", 1)[1].strip())
    return found
