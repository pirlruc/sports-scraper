"""Decide whether a tidied name is still the same name."""

import re

from sports_api.textutil import normalize_name

# All that is not part of a number such as 21 or 21,1.
_NOT_NUMBER = re.compile(r"[^\d.,:]|(?<!\d)[.,:]|[.,:](?!\d)")
_MARK = re.compile(r"[\W_]+")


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


def _letters(name: str) -> str:
    """Return the letters and digits of a name, folded."""
    return _MARK.sub("", normalize_name(name))


def _numbers(name: str) -> list[str]:
    """Return the numbers of a name. 1.5 and 15 have the same digits."""
    return _NOT_NUMBER.sub(" ", name).replace(",", ".").split()
