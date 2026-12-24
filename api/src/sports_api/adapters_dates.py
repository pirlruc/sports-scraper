"""Portuguese date, region, and distance parsing helpers for source adapters."""

import re
from datetime import date

from sports_api.adapters_types import DistanceDraft
from sports_api.modalities import classify_distance
from sports_api.textutil import kilometres_in, normalize_name

MONTHS = {
    "jan": 1,
    "janeiro": 1,
    "fev": 2,
    "fevereiro": 2,
    "mar": 3,
    "marco": 3,
    "abr": 4,
    "abril": 4,
    "mai": 5,
    "maio": 5,
    "jun": 6,
    "junho": 6,
    "jul": 7,
    "julho": 7,
    "ago": 8,
    "agosto": 8,
    "set": 9,
    "setembro": 9,
    "out": 10,
    "outubro": 10,
    "nov": 11,
    "novembro": 11,
    "dez": 12,
    "dezembro": 12,
}

_ISO_RE = re.compile(r"(?<!\d)(\d{4})[/-](\d{2})[/-](\d{2})(?!\d)")
_DMY_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b")
_MONTH = r"\s*(?:de\s+)?([a-z]{3,10})"
# ``29 e 30 de janeiro de 2027`` and ``30 de janeiro a 1 de fevereiro de 2027``.
_SPAN_RE = re.compile(
    rf"(?<!\d)(\d{{1,2}})(?:{_MONTH})??\s*(?:e|a|-|\u2013)\s*(\d{{1,2}}){_MONTH}"
    r"\s*(?:de\s+)?(\d{4})(?!\d)"
)
_LONGEST_RACE = 6
# Whole names only: the Açor is a mountain near Arganil, and São João da Madeira is near Porto.
# The place comes first in the text. Later on, Santana is one of many villages or a saint.
_MADEIRA = re.compile(r"^santana\b|(?<!sao joao da )\bmadeira\b|\bfunchal\b|\bporto moniz\b")
_AZORES = re.compile(r"\bacores\b|\bazores\b|\bacorian[oa]s?\b|\bponta delgada\b|\bangra\b")
_PT_RE = re.compile(r"(?<!\d)(\d{1,2})\s*(?:de\s+)?([a-z]{3,10})\s*(?:de\s+)?(\d{4})(?!\d)")


def parse_pt_date(raw: str) -> date | None:
    """Parse an ISO, slash-DMY, or Portuguese month-name date string.

    Args:
        raw: Candidate date text.

    Returns:
        Parsed ``date`` or ``None``.
    """
    iso = _ISO_RE.search(raw)
    if iso:
        return safe_date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
    dmy = _DMY_RE.search(raw)
    if dmy:
        return safe_date(int(dmy.group(3)), int(dmy.group(2)), int(dmy.group(1)))
    pt = _PT_RE.search(normalize_name(raw))
    if pt and pt.group(2) in MONTHS:
        return safe_date(int(pt.group(3)), MONTHS[pt.group(2)], int(pt.group(1)))
    return None


def parse_pt_days(raw: str) -> tuple[date, date] | None:
    """Parse the first and the last day of a race.

    Args:
        raw: Candidate date text.

    Returns:
        Both days, which are the same for a race of one day, or None.
    """
    span = _span(normalize_name(raw))
    if span is not None:
        return span
    day = parse_pt_date(raw)
    return None if day is None else (day, day)


def _span(folded: str) -> tuple[date, date] | None:
    """Read a span of a few days, written in words."""
    found = _SPAN_RE.search(folded)
    if found is None:
        return None
    first, first_month, last, last_month, year = found.groups()
    end = safe_date(int(year), MONTHS.get(last_month, 0), int(last))
    start = safe_date(int(year), MONTHS.get(first_month or last_month, 0), int(first))
    if start is None or end is None or not 0 <= (end - start).days <= _LONGEST_RACE:
        return None
    return start, end


def safe_date(year: int, month: int, day: int) -> date | None:
    """Build a date from numbers that may not form one.

    Args:
        year: Year.
        month: Month number.
        day: Day of the month.

    Returns:
        The date, or None.
    """
    try:
        return date(year, month, day)
    except ValueError:
        return None


def region_from_text(value: str) -> str:
    """Infer Portugal region from text.

    Args:
        value: Location or event text.

    Returns:
        ``"madeira"``, ``"azores"``, or ``"mainland"``.
    """
    folded = normalize_name(value)
    if _MADEIRA.search(folded):
        return "madeira"
    if _AZORES.search(folded):
        return "azores"
    return "mainland"


def build_distances(
    name: str, description: str, sub: str, gpx_url: str = ""
) -> list[DistanceDraft]:
    """Build distance drafts from text tokens.

    Args:
        name: Event title.
        description: Event prose.
        sub: Parent sub-discipline.
        gpx_url: Optional GPX link.

    Returns:
        Parsed distance drafts.
    """
    return [
        DistanceDraft(
            name=f"{km:g} km",
            distance_km=km,
            sub_discipline=classify_distance(name, km, sub),
            gpx_url=gpx_url,
        )
        for km in kilometres_in(f"{name} {description}")
    ]
