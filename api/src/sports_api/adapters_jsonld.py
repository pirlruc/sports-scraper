"""Events published as JSON-LD."""

from datetime import date

from pydantic import ValidationError

from sports_api.adapters_html import build_distances, region_from_text
from sports_api.adapters_types import EventDraft, HTMLParser
from sports_api.modalities import classify_event
from sports_api.sourcedocs_ld import _LD, SportsEventLd


def jsonld_events(body: bytes, source_id: str, page_url: str) -> list[EventDraft]:
    """Parse the structured data of an HTML page.

    Args:
        body: Raw bytes.
        source_id: Registry key.
        page_url: Where the page came from.

    Returns:
        Draft events.
    """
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
