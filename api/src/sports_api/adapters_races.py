"""Combine the parts of an event page into distances with prices and starts."""

import re
from dataclasses import replace
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from sports_api.adapters_lines import NamedLength, named_lengths, start_times
from sports_api.adapters_phases import Phase, price_phases
from sports_api.adapters_types import DistanceDraft, WindowDraft
from sports_api.modalities import classify_distance
from sports_api.textutil import normalize_name

LISBON = ZoneInfo("Europe/Lisbon")
_DAY_END = time(23, 59, 59)


def day_start(day: date) -> datetime:
    """Return midnight in Portugal at the start of a day.

    Args:
        day: Calendar day.

    Returns:
        A timezone-aware instant.
    """
    return datetime.combine(day, time(0, 0), LISBON)


def day_end(day: date) -> datetime:
    """Return the last second of a day in Portugal.

    Args:
        day: Calendar day.

    Returns:
        A timezone-aware instant.
    """
    return datetime.combine(day, _DAY_END, LISBON)


def race_start(day: date, clock: tuple[int, int]) -> datetime:
    """Return a start in Portuguese time.

    Args:
        day: Race day.
        clock: Hour and minute.

    Returns:
        A timezone-aware instant.
    """
    return datetime.combine(day, time(*clock), LISBON)


def races_from_lines(
    lines: list[str], day: date, sub: str, common: tuple[int, int] | None = None
) -> list[DistanceDraft]:
    """Read the races, starts, and price phases of a page written as prose.

    Args:
        lines: Page text, one entry per visible line.
        day: Race day.
        sub: Sub-discipline of the event.
        common: Start used when the text has none for a race.

    Returns:
        Distances with what the page says about each.
    """
    races = [to_distance(item, sub) for item in named_lengths(lines)]
    starts = start_times(lines)
    for race in races:
        clock = _for_race(race, starts) or common
        if clock is not None:
            race.start_datetime = race_start(day, clock)
    return with_phases(races, price_phases(lines, day))


def to_distance(item: NamedLength, sub: str) -> DistanceDraft:
    """Turn a named length into a distance.

    Args:
        item: Race name and length.
        sub: Sub-discipline of the event.

    Returns:
        A distance without prices.
    """
    return DistanceDraft(
        name=item.name,
        distance_km=item.km,
        sub_discipline=classify_distance(item.name, item.km, sub),
        elevation_gain_m=item.climb_m,
    )


def with_phases(races: list[DistanceDraft], phases: list[Phase]) -> list[DistanceDraft]:
    """Attach to every race the phases that price it.

    Args:
        races: Distances of one event.
        phases: Price phases of the same event.

    Returns:
        The same distances with their windows.
    """
    return [replace(race, windows=_windows(race, phases)) for race in races]


def _windows(race: DistanceDraft, phases: list[Phase]) -> list[WindowDraft]:
    """Build the windows of one race, numbering repeated labels."""
    windows: list[WindowDraft] = []
    for number, phase in enumerate(phases, start=1):
        cents = _for_race(race, phase.prices)
        if cents is None:
            continue
        taken = {window.phase_name for window in windows}
        label = phase.label or f"Fase {number}"
        windows.append(
            WindowDraft(
                phase_name=f"{label} ({number})"[:80] if label in taken else label,
                opens_at=day_start(phase.opens) if phase.opens else None,
                closes_at=day_end(phase.closes),
                price_cents=cents,
            )
        )
    return windows


def _for_race[T](race: DistanceDraft, values: dict[str, T]) -> T | None:
    """Pick the value named after a race, or the one that is for every race."""
    name = normalize_name(race.name)
    if name in values:
        return values[name]
    length = f"{race.distance_km:g}"
    best, best_score = "", 0
    for key in values:
        score = _likeness(name, length, key)
        if score > best_score:
            best, best_score = key, score
    return values.get(best)


def _likeness(name: str, length: str, key: str) -> int:
    """Score two race names. ``Trail Longo`` and ``Trail Curto`` score zero."""
    same_length = length in _numbers(key)
    ours, theirs = _words(name), _words(key)
    if not ours or not theirs:
        return int(same_length)
    if not (ours <= theirs or theirs <= ours):
        return 0
    return 2 * len(ours & theirs) + int(same_length)


def _words(text: str) -> set[str]:
    """Return the words of a folded race name, without lengths and units."""
    return {found.group() for found in re.finditer(r"[a-z]+", text)} - {"km", "k", "m"}


def _numbers(text: str) -> set[str]:
    """Return the numbers of a folded race name."""
    return {found.group().replace(",", ".") for found in re.finditer(r"\d+(?:[.,]\d+)?", text)}
