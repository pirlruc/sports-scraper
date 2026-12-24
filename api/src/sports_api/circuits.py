"""Circuits, championships, and series that carry a name, in one spelling."""

import re
from collections.abc import Iterable

from sports_api.textutil import normalize_name

_SERIES = (
    ("Best Trail Series", re.compile(r"\bbest trail series\b")),
    ("Mafra Trail Running Series", re.compile(r"\bmafra trails? running\b")),
    ("Merrell Trail Running Series", re.compile(r"\bmerrell trail running\b|\bcircuito merrell\b")),
    ("TORYX eXperience", re.compile(r"\btory ?x\b")),
    ("UTMB World Series", re.compile(r"\butmb world series\b")),
)
# The names of the regional associations end in the name of their district or region.
_REGIONS = {
    "acores": "Açores",
    "algarve": "Algarve",
    "aveiro": "Aveiro",
    "beja": "Beja",
    "braga": "Braga",
    "braganca": "Bragança",
    "castelo branco": "Castelo Branco",
    "coimbra": "Coimbra",
    "evora": "Évora",
    "guarda": "Guarda",
    "leiria": "Leiria",
    "lisboa": "Lisboa",
    "madeira": "Madeira",
    "portalegre": "Portalegre",
    "porto": "Porto",
    "santarem": "Santarém",
    "setubal": "Setúbal",
    "viana do castelo": "Viana do Castelo",
    "vila real": "Vila Real",
    "viseu": "Viseu",
}
# Only the short names that no other association uses.
_SHORT = {
    "aal": "AA Lisboa",
    "adal": "AA Leiria",
    "atrp": "ATRP",
    "fpa": "FPA",
    "federacao portuguesa de atletismo": "FPA",
}
_OWNED = re.compile(
    r"\b(?P<kind>campeonato|circuito|taca|trofeu)\b(?P<about>[^.;:]{0,60}?)\b(?:d[aeo] )?(?:"
    r"(?:associacao (?:distrital |regional )?de atletismo|aa) (?:d[aeo]s? )?"
    rf"(?P<region>{'|'.join(_REGIONS)})|(?P<short>{'|'.join(_SHORT)}))\b"
)
_KINDS = {
    "campeonato": "Campeonato",
    "circuito": "Circuito",
    "taca": "Taça",
    "trofeu": "Troféu",
}
# The longest name comes first.
_ABOUT = (
    ("jovem", " Jovem"),
    ("trail ultra endurance", " de Trail Ultra Endurance"),
    ("trail ultra", " de Trail Ultra"),
    ("trail sprint", " de Trail Sprint"),
    ("trail", " de Trail"),
    ("montanha", " de Montanha"),
    ("corta mato", " de Corta-Mato"),
    ("estrada", " de Estrada"),
)
_A_CIRCUIT = re.compile(
    r"\b(?:campeonatos?|challenge|circuitos?|cup|ligas?|ranking|series|tacas?|tour|trofeus?)\b"
)
_SEASON = re.compile(r"[\s,(-]*\b20\d\d(?:\s*[/-]\s*(?:20)?\d\d)?\b\)?")


def circuits_in(text: str) -> list[str]:
    """Return the known circuits that a text names.

    Args:
        text: Name of a race, or one sentence.

    Returns:
        Their names in one spelling, sorted.
    """
    folded = " ".join(normalize_name(text).replace("-", " ").split())
    names = {name for name, pattern in _SERIES if pattern.search(folded)}
    return sorted(names | {_owned(match) for match in _OWNED.finditer(folded)})


def settle_circuits(names: list[str]) -> list[str]:
    """Give the circuits that a model copied from a text one spelling.

    Args:
        names: Names as the text writes them.

    Returns:
        Known names, and the others without their season. What names no circuit is left out.
    """
    settled: set[str] = set()
    for name in names:
        known = circuits_in(name)
        plain = " ".join(_SEASON.sub("", name).split()).strip(" :-")
        if known:
            settled.update(known)
        elif _A_CIRCUIT.search(normalize_name(plain)):
            settled.add(plain)
    return sorted(settled)


def typed_circuits(names: Iterable[str]) -> list[str]:
    """Give the circuits that an operator typed one spelling, and keep the unknown ones.

    Args:
        names: Names as the operator wrote them.

    Returns:
        Each name once, sorted.
    """
    settled: set[str] = set()
    for name in names:
        settled.update(circuits_in(name) or [" ".join(name.split())])
    return sorted(settled)


def names_circuit(folded: str) -> bool:
    """Return whether a folded sentence speaks about a circuit.

    Args:
        folded: Sentence without capitals and accents.

    Returns:
        True when it has a word such as ``circuito``.
    """
    return _A_CIRCUIT.search(folded) is not None


def _owned(match: re.Match[str]) -> str:
    """Write the circuit of an association, such as ``Circuito de Trail da AA Lisboa``."""
    region = match.group("region")
    owner = f"AA {_REGIONS[region]}" if region else _SHORT[match.group("short")]
    about = next((label for word, label in _ABOUT if word in match.group("about")), "")
    return f"{_KINDS[match.group('kind')]}{about} da {owner}"
