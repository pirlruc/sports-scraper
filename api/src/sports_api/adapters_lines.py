"""Distances and start times written as lines of text."""

import re
import unicodedata
from dataclasses import dataclass

from sports_api.textutil import normalize_name

_BLOCK_END = re.compile(r"<(?:br|/p|/li|/div|/tr|/h[1-6]|/dt|/dd)\b[^>]*>", re.IGNORECASE)
# Marks a line end while the parser drops the tags.
LINE_MARK = "\u23ce"

_LENGTH = re.compile(
    r"(?P<before>.*?)(?<![\d.,+])(?P<value>\d{1,5}(?:[.,]\d{1,3})?)\s*"
    r"(?P<unit>kms?|k|quilometros|metros|milhas|mts|m)\b(?P<after>.*)",
)
_CLIMB = re.compile(
    r"(\d{2,5})\s*(?:m\s*)?(?:de\s+)?(?:d\s?\+|desnivel positivo)|d\s?\+\s*:?\s*(\d{2,5})"
)
_NOT_A_RACE = re.compile(
    r"abastecimento|altitude|estacionamento|a cada|por km|raio|distancia entre|tempo"
    r"|ultimos|primeiros|vencedor|categoria|escalao|escaloes|premio|cerimonia|mapa|percurso"
    r"|dorsal|reembolso|t-?shirt|camisola"
)
# ``20 km: Água Vitalis + Alimentação`` lists what a refreshment point offers at that
# kilometre. It is not a race.
_SUPPLY = re.compile(
    r"^\d{1,3}(?:[.,]\d+)?\s*km\s*:.*\b(?:agua|powerade|alimentacao|isotonico|gel|fruta)\b"
)
# Two blocks of the page that lost their line break: ``1 loopx42,195 km``.
_GLUED = re.compile(r"km\d|loopx")
# A name cut out of a sentence starts or ends with a joining word or a section number.
_FRAGMENT = re.compile(
    r"^(?:n[ao]s?|um|uma|com|para|pel[ao]s?|d[aeo]s?|ou|e|\d+\.\d+\.?)\s"
    r"|(?:^|\s)(?:e|ou|de|d[ao]s?|n[ao]s?|com|para|a|o|os|as)$"
)
_START = re.compile(
    r"^(?P<hour>\d{1,2})[h:](?P<minute>\d{2})\s*[-\u2013:]*\s*"
    r"(?:partida|inicio)\s+(?:d[aoe]s?\s+)?(?P<name>.+)$"
)
MAX_LINE = 90
_MILES = re.compile(r"\b\d+ milhas\b")
_MILE_KM = 1.609344
# The longest races in Portugal have 500 km.
_LONGEST_KM = 600
_MAX_NAME = 45


@dataclass(frozen=True)
class NamedLength:
    """One race written as a name and a length."""

    name: str
    km: float
    climb_m: int | None = None


def mark_lines(markup: str) -> str:
    """Put a mark where the browser would break the line.

    Args:
        markup: HTML source.

    Returns:
        The markup on one line, with a mark after every block.
    """
    return _BLOCK_END.sub(lambda found: found.group(0) + LINE_MARK, " ".join(markup.split()))


def split_lines(text: str) -> list[str]:
    """Split marked text into trimmed lines.

    Args:
        text: Text of markup that went through ``mark_lines``.

    Returns:
        The lines that are not empty, without list bullets.
    """
    visible = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    composed = unicodedata.normalize("NFC", visible)
    parts = (" ".join(part.split()).strip("•»* ") for part in composed.split(LINE_MARK))
    return [part for part in parts if part]


def named_lengths(lines: list[str]) -> list[NamedLength]:
    """Read races such as ``Trail Longo – 20 km`` from short lines.

    Args:
        lines: Page text, one entry per visible line.

    Returns:
        Races in page order, each once.
    """
    found: dict[tuple[str, float], NamedLength] = {}
    for line in lines:
        item = named_length(line)
        if item is not None:
            key = re.sub(r"[^a-z0-9]", "", normalize_name(item.name))
            found.setdefault((key, item.km), item)
    return list(found.values())


def named_length(line: str, *, metres: bool = False) -> NamedLength | None:
    """Read one race from a line, or nothing when the line is prose.

    Args:
        line: One visible line.
        metres: Accept a bare ``500 m``. Only for text known to be a length.

    Returns:
        The race, or None.
    """
    folded = normalize_name(line)
    start = _START.match(folded)
    if start is not None:
        # ``17h30 - Partida Corrida 10km`` names the race after the start.
        line, folded = line[start.start("name") :], folded[start.start("name") :]
    match = _length_match(line, folded)
    if match is None:
        return None
    named = metres or bool(match.group("before").strip())
    km = _kilometres(match.group("value"), _unit(match), named)
    name = _race_name(line, match) if km is not None else None
    if km is None or name is None:
        return None
    return NamedLength(name or f"{km:g} km", km, _climb(match.group("after")))


def _climb(text: str) -> int | None:
    """Read the positive climb written after a length."""
    match = _CLIMB.search(text)
    return int(match.group(1) or match.group(2)) if match else None


def _length_match(line: str, folded: str) -> re.Match[str] | None:
    """Match a length, unless the line is long or about something else."""
    if len(line) > MAX_LINE or _NOT_A_RACE.search(folded) or "€" in folded:
        return None
    if _SUPPLY.search(folded) or _GLUED.search(folded):
        return None
    return _LENGTH.match(folded)


def _unit(match: re.Match[str]) -> str:
    """Return the unit of a length. ``100M (100 Milhas)`` has miles, not metres."""
    return "milhas" if _MILES.search(match.group("after")) else match.group("unit")


def _kilometres(value: str, unit: str, named: bool) -> float | None:
    """Convert to kilometres. Plain metres count only next to a race name."""
    if unit.startswith("k") or unit in {"quilometros", "milhas"}:
        km = float(value.replace(",", ".")) * (_MILE_KM if unit == "milhas" else 1)
    elif named or unit != "m":
        km = float(value.replace(".", "").replace(",", ".")) / 1000
    else:
        return None
    return round(km, 3) if 0.1 <= km <= _LONGEST_KM else None


def _race_name(line: str, match: re.Match[str]) -> str | None:
    """Take the name beside the length. None means the line is a sentence."""
    # Folding keeps the length of Portuguese text once composed, so offsets hold.
    before = line[: match.end("before")].strip(" -\u2013\u2014:(|/.")
    after = line[match.end("unit") :].strip(" -\u2013\u2014:)|/.")
    if _is_prose(before) or _FRAGMENT.search(normalize_name(after)):
        return None
    if before:
        return before
    # ``10 km Baía – 10 km`` repeats the length after the name.
    repeated = _LENGTH.match(normalize_name(after))
    if repeated is not None:
        after = after[: repeated.end("before")].strip(" -\u2013\u2014:(|/.")
    return after if len(after) <= _MAX_NAME and not _CLIMB.search(normalize_name(after)) else ""


def _is_prose(name: str) -> bool:
    """Return whether the text before a length is part of a sentence."""
    if len(name) > _MAX_NAME or ". " in name or ", " in name:
        return True
    return _FRAGMENT.search(normalize_name(name)) is not None


def parse_clock_time(text: str) -> tuple[int, int] | None:
    """Read a time such as ``15h30`` or ``08:30``.

    Args:
        text: The whole text must be the time.

    Returns:
        Hour and minute, or None.
    """
    match = re.fullmatch(r"([01]?\d|2[0-3])[h:]([0-5]\d)", text.strip())
    return None if match is None else (int(match.group(1)), int(match.group(2)))


def start_times(lines: list[str]) -> dict[str, tuple[int, int]]:
    """Read starts such as ``09h00 - Partida Trail Longo``.

    Args:
        lines: Page text, one entry per visible line.

    Returns:
        Hour and minute by folded race name.
    """
    found: dict[str, tuple[int, int]] = {}
    for line in lines:
        match = _START.match(normalize_name(line))
        if match is not None and int(match.group("hour")) < 24:
            found.setdefault(
                match.group("name"), (int(match.group("hour")), int(match.group("minute")))
            )
    return found
