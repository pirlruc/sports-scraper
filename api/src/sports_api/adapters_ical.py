"""RFC 5545 calendars."""

import re
from datetime import date, timedelta

from sports_api.adapters_dates import safe_date
from sports_api.adapters_html import build_distances, region_from_text
from sports_api.adapters_types import EventDraft
from sports_api.modalities import classify_event

# RFC 5545, 3.3.11: a text writes these with a backslash, and a line end as ``\n``.
_ESCAPED = re.compile(r"\\([\\;,nN])")


def _unfold_ical(text: str) -> str:
    """Unfold RFC 5545 folded lines."""
    return text.replace("\r\n ", "").replace("\r\n\t", "").replace("\n ", "").replace("\n\t", "")


def ical_events(body: bytes, source_id: str, page_url: str) -> list[EventDraft]:
    """Parse the events of an iCal document.

    Args:
        body: Raw bytes.
        source_id: Registry key.
        page_url: Where the document came from.

    Returns:
        Draft events. Empty when the body is not iCal.
    """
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
        # A reminder inside the event comes after its own fields and has the same names.
        fields.setdefault(key.split(";", 1)[0], _unescaped(value).strip())
    return fields


def _unescaped(value: str) -> str:
    """Return a text as its author wrote it, on one line."""
    return _ESCAPED.sub(lambda mark: " " if mark[1] in "nN" else mark[1], value)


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
    return safe_date(int(head[0:4]), int(head[4:6]), int(head[6:8]))


def _place_pair(value: str) -> tuple[str, str]:
    """Return the town and the district. A longer address stays whole, for the place finder."""
    parts = [part.strip() for part in value.split(",") if part.strip()]
    if len(parts) == 2:
        return parts[0], parts[1]
    return ", ".join(parts), ""
