"""Decide whether a tidied name is still the same name."""

import re

from sports_api.textutil import normalize_name

# All that is not part of a number such as 21 or 21,1.
_NOT_NUMBER = re.compile(r"[^\d.,:]|(?<!\d)[.,:]|[.,:](?!\d)")
_MARK = re.compile(r"[\W_]+")
_PART = re.compile(r"[,;/|()\u2013\u2014]|\s-\s|\bconcelho\b", re.IGNORECASE)
# Words that start the name of a venue, or of no place at all.
_NOT_VILLAGE = re.compile(
    r"(?:a designar|av|avenida|camara|campo|casa|centro|cidade|complexo|diversos|edificio|escola"
    r"|estadio|expo|hotel|jardim|junto|largo|local|marginal|mercado|municipio|parque|pavilhao"
    r"|piscinas?|portugal|pousada|praca|quinta|rua|sede|varios)\b"
)
_VILLAGE_LENGTH = 40
# Initials, or a name cut to its first letter. "S. Pedro" is how that name is written.
_SHORTENED = re.compile(r"[A-Z]{2,4}$|(?!S\.)[A-Z]\.")


def is_same_name(name: str, tidied: str) -> bool:
    """Return whether two names differ only in case, accents, spaces, and punctuation.

    Args:
        name: Name of the source.
        tidied: Another spelling of it.

    Returns:
        True when both have the same letters and the same numbers.
    """
    return _letters(name) == _letters(tidied) and _numbers(name) == _numbers(tidied)


def shown_name(name: str, tidied: str) -> str:
    """Return the name to show.

    Args:
        name: Name of the source or of the operator.
        tidied: A tidied spelling, or an empty text.

    Returns:
        The tidied one while it is the same name. A source can rename a race later.
    """
    return tidied if tidied and is_same_name(name, tidied) else name


def village(text: str, municipality: str) -> str:
    """Return the village at the start of a place such as ``Santa Cita (Tomar)``.

    Args:
        text: Place as a source or a model writes it.
        municipality: Town of the race.

    Returns:
        The village, or an empty text for a venue, an address, or the town itself.
    """
    first = " ".join(_PART.split(text, maxsplit=1)[0].split())
    folded = normalize_name(first)
    is_name = first[:1].isupper() and len(first) <= _VILLAGE_LENGTH
    other = _NOT_VILLAGE.match(folded) or _SHORTENED.match(first) or re.search(r"\d", first)
    if not is_name or other:
        return ""
    return "" if is_same_name(first, municipality) else first


def _letters(name: str) -> str:
    """Return the letters and digits of a name, folded."""
    return _MARK.sub("", normalize_name(name))


def _numbers(name: str) -> list[str]:
    """Return the numbers of a name. 1.5 and 15 have the same digits."""
    return _NOT_NUMBER.sub(" ", name).replace(",", ".").split()
