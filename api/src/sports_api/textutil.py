"""Name folding, money, distance buckets, and enrollment status."""

import re
import unicodedata
from datetime import datetime, timedelta
from decimal import Decimal

ROAD_RANGES: tuple[tuple[float, float, str], ...] = (
    (4.5, 5.5, "5k"),
    (9.5, 10.5, "10k"),
    (14.5, 15.5, "15k"),
    (21.0, 21.3, "half_marathon"),
    (42.0, 42.4, "marathon"),
)
TRAIL_DISCIPLINES = frozenset({"trail", "ultra_trail", "skyrunning"})
EVENT_TYPES = frozenset({"road", "trail", "walk", "cross_country", "track", "ocr"})
_KILOMETRES = re.compile(r"(\d+[.,]?\d*)\s*km", re.IGNORECASE)
_SMALL_WORDS = frozenset(
    ("a", "as", "ao", "aos", "da", "das", "de", "do", "dos", "e", "em", "na", "no", "o", "os")
)
_ROMAN = re.compile(r"[ivxl]+")
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_ORDINAL = re.compile(r"\b\d+[aªº]\b")
_PENDING = re.compile(r"^\s*homologa\S+\s+por\s+concluir\b\s*[-:–]?\s*", re.IGNORECASE)
_ABBREVIATION = re.compile(r"\bsta\.(?=\s|$)|\bs\.(?=\s|$)")
STORED_TERMINAL = frozenset({"cancelled", "completed"})
OPENING_SOON = timedelta(days=14)
CLOSING_SOON = timedelta(days=7)


def normalize_name(value: str) -> str:
    """Fold accents, case, and whitespace.

    Args:
        value: Display name or club text.

    Returns:
        A comparable token string.
    """
    decomposed = unicodedata.normalize("NFD", value)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return " ".join(stripped.casefold().split())


def without_pending(name: str) -> str:
    """Drop the note of the federation that a course is not certified yet.

    Args:
        name: Event name as published.

    Returns:
        The name without ``Homologação por concluir`` in front.
    """
    return _PENDING.sub("", name)


def tidy_name(name: str) -> str:
    """Turn a name written in capitals into title case.

    Args:
        name: Event name as published.

    Returns:
        The same name, or title case when nearly every letter is a capital.
        Words without a vowel and Roman numerals stay, as they are initials.
    """
    letters = [ch for ch in name if ch.isalpha()]
    if len(letters) < 8 or sum(ch.isupper() for ch in letters) < 0.8 * len(letters):
        return name
    words = name.split()
    return " ".join(_tidy_word(word, first=index == 0) for index, word in enumerate(words))


def _tidy_word(word: str, *, first: bool) -> str:
    """Lower one word, except initials and numerals."""
    folded = normalize_name(word)
    if folded in _SMALL_WORDS and not first:
        return word.lower()
    core = folded.strip("().,-'\"")
    if _ROMAN.fullmatch(core) or not any(ch in "aeiouy" for ch in core):
        return word
    return "-".join(part[:1].upper() + part[1:].lower() for part in word.split("-"))


def search_name(value: str) -> str:
    """Fold a search query and expand Portuguese abbreviations.

    Args:
        value: Text typed into the search box.

    Returns:
        A token string comparable with stored search text. ``s.`` becomes
        ``sao``, ``sta.`` becomes ``santa``, and ordinals are removed.
    """
    folded = _ABBREVIATION.sub(_expand_abbreviation, normalize_name(value))
    return " ".join(_ORDINAL.sub(" ", folded).split())


def _expand_abbreviation(match: re.Match[str]) -> str:
    """Expand abbreviation."""
    if match.group(0).startswith("sta"):
        return "santa"
    return "sao"


def kilometres_in(text: str) -> list[float]:
    """Return kilometre values written in the text.

    Args:
        text: A name or description.

    Returns:
        Distances in kilometres, in the order they appear.
    """
    return [float(match.group(1).replace(",", ".")) for match in _KILOMETRES.finditer(text)]


def slugify(text: str) -> str:
    """Turn a text into a lowercase URL part.

    Args:
        text: Any text.

    Returns:
        ASCII letters and digits joined by hyphens.
    """
    return re.sub(r"[^a-z0-9]+", "-", normalize_name(text)).strip("-")


def slug_for(name: str, year: int, municipality: str) -> str:
    """Build a stable URL slug.

    Args:
        name: Event name.
        year: Edition year.
        municipality: Municipality label.

    Returns:
        A lowercase slug.
    """
    return slugify(f"{name} {year} {municipality}")


def cents_to_eur(cents: int) -> str:
    """Format integer euro cents as a decimal string.

    Args:
        cents: Price in euro cents.

    Returns:
        A two-decimal euro amount.
    """
    quantized = (Decimal(cents) / Decimal(100)).quantize(Decimal("0.01"))
    return f"{quantized:.2f}"


def is_modality(value: str) -> bool:
    """Return whether the code is one of the stored event types.

    Args:
        value: Candidate event type.

    Returns:
        True when the code is a modality. Youth is a separate flag.
    """
    return value in EVENT_TYPES


def distance_bucket(sub_discipline: str, distance_km: float) -> str:
    """Map a distance onto a filter bucket.

    Args:
        sub_discipline: Race sub-discipline.
        distance_km: Distance in kilometres.

    Returns:
        A distance bucket code.
    """
    if sub_discipline == "vertical_km":
        return "vertical_km"
    if sub_discipline == "walk":
        return "walk"
    if sub_discipline in TRAIL_DISCIPLINES:
        return _trail_bucket(distance_km)
    return _road_bucket(distance_km)


def _trail_bucket(distance_km: float) -> str:
    """Trail bucket."""
    if distance_km < 20:
        return "short_trail"
    if distance_km < 42:
        return "long_trail"
    if distance_km < 100:
        return "ultra_trail"
    return "100k_plus"


def _road_bucket(distance_km: float) -> str:
    """Road bucket. Named ranges are inclusive; other distances under 10 km are under_10k."""
    for low, high, name in ROAD_RANGES:
        if low <= distance_km <= high:
            return name
    if distance_km < 10:
        return "under_10k"
    return "other_road"


def parse_clock(value: str) -> int:
    """Parse a finish clock into seconds.

    Args:
        value: `H:MM:SS` or `MM:SS`.

    Returns:
        Whole seconds.

    Raises:
        ValueError: The clock is not two or three fields.
    """
    parts = value.split(":")
    if len(parts) == 3:
        hours, minutes, seconds = (int(part) for part in parts)
        return hours * 3600 + minutes * 60 + seconds
    if len(parts) == 2:
        minutes, seconds = (int(part) for part in parts)
        return minutes * 60 + seconds
    raise ValueError(value)


def pace_sec_per_km(finish_seconds: int, distance_km: float) -> int | None:
    """Compute average pace.

    Args:
        finish_seconds: Finish time in seconds.
        distance_km: Course distance.

    Returns:
        Seconds per kilometre, or None when the distance is not positive.
    """
    if distance_km <= 0:
        return None
    return int(finish_seconds / distance_km)


def derive_enrollment_status(
    stored: str,
    windows: list[tuple[datetime, datetime]],
    spots: list[int | None],
    now: datetime,
) -> str:
    """Derive the enrollment filter status.

    Args:
        stored: Status saved on the event.
        windows: Open and close instants.
        spots: Remaining spots per distance. None means unknown.
        now: Clock used for the comparison.

    Returns:
        An enrollment status code.
    """
    if stored in STORED_TERMINAL:
        return stored
    if _sold_out(spots):
        return "sold_out"
    open_windows = [pair for pair in windows if pair[0] <= now < pair[1]]
    if open_windows:
        return _open_or_closing(open_windows, now)
    return _upcoming(stored, windows, now)


def signup_deadline(closes: list[datetime], status: str, now: datetime) -> datetime | None:
    """Return the last instant to sign up.

    Args:
        closes: Close instants of the phases.
        status: Enrollment status shown.
        now: Clock used for the comparison.

    Returns:
        The last close that is still to come. None when nobody can sign up, or no source says it.
    """
    if status in STORED_TERMINAL or status == "sold_out":
        return None
    return max((close for close in closes if close > now), default=None)


def _sold_out(spots: list[int | None]) -> bool:
    """Sold out."""
    known = [spot for spot in spots if spot is not None]
    return bool(known) and all(spot == 0 for spot in known)


def _upcoming(stored: str, windows: list[tuple[datetime, datetime]], now: datetime) -> str:
    """Upcoming."""
    horizon = now + OPENING_SOON
    if any(now < opens <= horizon for opens, _close in windows):
        return "opening_soon"
    if stored == "open":
        return "upcoming"
    return stored or "upcoming"


def _open_or_closing(open_windows: list[tuple[datetime, datetime]], now: datetime) -> str:
    """Open or closing."""
    soon = now + CLOSING_SOON
    if any(close <= soon for _opens, close in open_windows):
        return "closing_soon"
    return "open"
