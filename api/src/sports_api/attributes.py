"""Scoring and timing facts, read from the name or the text of a race."""

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from sports_api.circuits import circuits_in, names_circuit
from sports_api.textutil import normalize_name

_HEAD = re.compile(
    r"\b(campeonato|circuito)s? (?P<scope>naciona(?:l|is)|regiona(?:l|is)|distrita(?:l|is))\b"
)
_DISCIPLINES = (
    ("trail_ultra_endurance", re.compile(r"(?:trail ultra|ultra trail) endurance")),
    ("trail_ultra", re.compile(r"trail ultra|ultra trail")),
    ("trail", re.compile(r"trail")),
    ("half_marathon", re.compile(r"meia maratona")),
    ("marathon", re.compile(r"maratona")),
    ("cross_country", re.compile(r"corta mato")),
    ("road", re.compile(r"estrada")),
)
# The discipline follows soon after: "campeonato nacional absoluto de trail ultra".
_REACH = 45
_COUNTS = re.compile(r"\b(?:pontua\w*|contam? para|a contar para|integrad[ao]s?|integra)\b")
_SENTENCE = re.compile(r"[.;!?\n]+(?=\s|$)")
# Pages list a circuit on a line of its own.
_LINE = re.compile(r"[.;!?]+(?=\s|$)|\n+")
_NOT = re.compile(r"\bnao\b")

TIMING_COMPANIES = {
    "lap2go": "lap2go",
    "stopandgo": "stopandgo",
    "stop and go": "stopandgo",
    "stop go": "stopandgo",
    "xistarca": "xistarca",
    "trilho perdido": "trilhoperdido",
    "recorde pessoal": "recordepessoal",
}
_TIMING = re.compile(r"\bcronometra\w+.{0,80}")
_TIMING_HOSTS = {"lap2go.com": "lap2go", "stopandgo.net": "stopandgo", "xistarca.pt": "xistarca"}
_TIMING_SOURCES = frozenset({"lap2go", "stopandgo", "xistarca"})

_CHIP = re.compile(
    r"\bchips?\b.{0,40}\b(?:cronometr|tempo)|\b(?:cronometr|tempo)\w*.{0,60}\bchips?\b"
)
_NO_CHIP = re.compile(r"\bsem (?:recurso a )?chips?\b")
_PACER = r"(?:pacers?|marcador(?:es)? de ritmo|lebres)"
_PACERS = re.compile(rf"\b{_PACER}\b")
_NO_PACERS = re.compile(
    rf"\b(?:sem|nao (?:ha|havera|existem?|existirao|tem|tera|dispoe de)) (?:\w+ )?{_PACER}\b"
)
_MIN_AGE = re.compile(r"\bidade minima\D{0,60}?(\d{1,2})\b|\bmaiores de (\d{1,2})\b")
_TEXT_EDITION = re.compile(r"(?<!\w)(\d{1,3})\s*\.?\s*[ªa]\s*edicao\b")


@dataclass(frozen=True)
class TextFacts:
    """What a page or a regulamento says. None and blank mean that it does not say."""

    edition_number: int | None = None
    competitions: list[str] = field(default_factory=list)
    timing_provider: str = ""
    has_chip_timing: bool | None = None
    has_pacers: bool | None = None
    min_age: int | None = None
    circuits: list[str] = field(default_factory=list)


def competitions_in_name(name: str) -> list[str]:
    """Return the championships and circuits that a race name states.

    Args:
        name: Display name.

    Returns:
        Competition codes, sorted.
    """
    return sorted(_competitions(_spaced(name)))


def facts_in_text(text: str) -> TextFacts:
    """Read the facts that a text states.

    Args:
        text: Visible text of a page or a document.

    Returns:
        The facts. A fact the text does not state, or states in two ways, is left out.
    """
    folded = normalize_name(text)
    return TextFacts(
        edition_number=_only(_numbers(_TEXT_EDITION, folded)),
        competitions=_counting_competitions(text),
        circuits=_stated_circuits(text),
        timing_provider=_timing_company(folded),
        has_chip_timing=_yes_no(folded, _CHIP, _NO_CHIP),
        has_pacers=_yes_no(folded, _PACERS, _NO_PACERS),
        min_age=_only(_numbers(_MIN_AGE, folded)),
    )


def timing_of_source(source_id: str, results_url: str) -> str:
    """Return the timing company behind the results link or the source.

    Args:
        source_id: Source of the event.
        results_url: Link to the results, or blank.

    Returns:
        A company code, or an empty string.
    """
    host = (urlsplit(results_url).hostname or "").removeprefix("www.")
    if host in _TIMING_HOSTS:
        return _TIMING_HOSTS[host]
    return source_id if source_id in _TIMING_SOURCES else ""


def _spaced(text: str) -> str:
    """Fold a text and read hyphens as spaces, as in ``corta-mato``."""
    return " ".join(normalize_name(text).replace("-", " ").split())


def _competitions(folded: str) -> set[str]:
    """Return the codes of every competition named in a folded text."""
    codes: set[str] = set()
    for match in _HEAD.finditer(folded):
        championship = match.group(1) == "campeonato"
        if not str(match.group("scope")).startswith("naciona"):
            codes.add("regional_championship" if championship else "regional_circuit")
            continue
        code = _discipline(folded[match.end() : match.end() + _REACH])
        if championship and code:
            codes.add(f"fpa_national_{code}")
        elif code.startswith("trail"):
            codes.add(f"atrp_national_{code}")
    return codes


def _discipline(tail: str) -> str:
    """Return the discipline named first, and the longest of those at that place."""
    hits = [
        (match.start(), order, code)
        for order, (code, pattern) in enumerate(_DISCIPLINES)
        if (match := pattern.search(tail))
    ]
    return min(hits)[2] if hits else ""


def _counting_competitions(text: str) -> list[str]:
    """Return competitions of sentences that say the race counts for them."""
    codes: set[str] = set()
    for sentence in _SENTENCE.split(text):
        folded = _spaced(sentence)
        if _COUNTS.search(folded) and not _NOT.search(folded):
            codes |= _competitions(folded)
    return sorted(codes)


def _stated_circuits(text: str) -> list[str]:
    """Return the circuits of sentences that say what the race is part of."""
    names: set[str] = set()
    for sentence in _LINE.split(text):
        folded = _spaced(sentence)
        if (names_circuit(folded) or _COUNTS.search(folded)) and not _NOT.search(folded):
            names.update(circuits_in(sentence))
    return sorted(names)


def _timing_company(folded: str) -> str:
    """Return a known company named next to the timing. Other names are never kept."""
    for match in _TIMING.finditer(folded):
        said = " ".join(match.group().replace("&", " ").split())
        for label, code in TIMING_COMPANIES.items():
            if label in said:
                return code
    return ""


def _yes_no(folded: str, yes: re.Pattern[str], no: re.Pattern[str]) -> bool | None:
    """Return what the text states, with the negation first."""
    if no.search(folded):
        return False
    return True if yes.search(folded) else None


def _numbers(pattern: re.Pattern[str], folded: str) -> set[int]:
    """Return the distinct positive numbers a pattern captures."""
    groups = (text for match in pattern.finditer(folded) for text in match.groups())
    return {int(text) for text in groups if text} - {0}


def _only(values: set[int]) -> int | None:
    """Return the value when there is exactly one."""
    return next(iter(values)) if len(values) == 1 else None
