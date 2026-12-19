"""Events published as JSON-LD."""

from datetime import date
from html import unescape

from pydantic import ValidationError

from sports_api.adapters_html import build_distances, parse_pt_date, region_from_text
from sports_api.adapters_types import EventDraft, HTMLParser
from sports_api.modalities import classify_event, is_other_sport
from sports_api.sourcedocs_ld import _LD, SportsEventLd

_EVENT_TYPES = frozenset({"Event", "SportsEvent"})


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
    """Keep the events of sports in the catalog that have a name and a date."""
    drafts: list[EventDraft] = []
    for item in items:
        start = parse_pt_date(item.startDate[:10])
        name = _plain(item.name)
        if item.type_name not in _EVENT_TYPES or start is None or is_other_sport(name):
            continue
        if name:
            drafts.append(_event(item, name, start, source_id, page_url))
    return drafts


def _plain(text: str) -> str:
    """Return text without markup. WordPress escapes it once more than needed."""
    body = HTMLParser(unescape(text)).body
    return " ".join(body.text(separator=" ").split()) if body is not None else ""


def _event(
    item: SportsEventLd, name: str, start: date, source_id: str, page_url: str
) -> EventDraft:
    """Build one draft."""
    place, region = _place(item)
    description = _plain(item.description)
    is_atrp = source_id == "atrp"
    event_type, sub, is_youth = classify_event(
        name, description, item.sport or ("trail" if is_atrp else "")
    )
    latitude, longitude = _coordinates(item)
    return EventDraft(
        source_id=source_id,
        external_id=item.external_id or item.url or name,
        source_url=item.url or page_url,
        name=name,
        start_date=start,
        end_date=_last_day(item, start),
        event_type=event_type,
        sub_discipline=sub,
        region=region_from_text(f"{place} {region} {name}"),
        municipality=place,
        official_url=item.url or page_url,
        is_youth=is_youth,
        certifications=["ATRP"] if is_atrp else [],
        distances=build_distances(name, description, sub),
        latitude=latitude,
        longitude=longitude,
        description=description,
    )


def _last_day(item: SportsEventLd, start: date) -> date | None:
    """Return the end of an event of several days."""
    end = parse_pt_date(item.endDate[:10])
    return end if end is not None and end > start else None


def _place(item: SportsEventLd) -> tuple[str, str]:
    """Return the place and the region. The place name is used without an address."""
    if item.location is None:
        return "", ""
    address = item.location.address
    name = _plain(item.location.name)
    if address is None:
        return name, ""
    return _plain(address.addressLocality) or name, address.addressRegion


def _coordinates(item: SportsEventLd) -> tuple[float | None, float | None]:
    """Coordinates."""
    if item.location is None or item.location.geo is None:
        return None, None
    geo = item.location.geo
    if geo.latitude is None or geo.longitude is None:
        return None, None
    return float(geo.latitude), float(geo.longitude)
