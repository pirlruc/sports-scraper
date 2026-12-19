"""The municipality on a page of an unknown site."""

import re

from sports_api.gazetteer import Place, lookup
from sports_api.places import find_municipality
from sports_api.textutil import normalize_name

_LABEL = re.compile(
    r"^(?:local(?:idade)?|concelho|municipio|cidade|onde)"
    r"(?: d[aeo]s? (?:prova|evento|corrida|partida))?\s*(?::\s*(?P<value>.*))?$"
)
_WORD = r"[A-ZÀ-Þ][\w'\u2019]*"
_IN_NAME = re.compile(
    rf"(?:\b(?:[Dd][aeo]s?|[Ee]m|[Nn][ao]s?)\s+|[-\u2013\u2014,|(]\s*)"
    rf"({_WORD}(?:\s+(?:d[aeo]s?\s+)?{_WORD}){{0,4}})"
)
# Municipalities that are also ordinary words or surnames.
_COMMON = frozenset(
    {
        "almeida",
        "batalha",
        "corvo",
        "guarda",
        "horta",
        "mira",
        "moura",
        "nordeste",
        "povoacao",
        "velas",
    }
)


def labelled_place(lines: list[str]) -> Place | None:
    """Read the place after ``Local:`` or ``Concelho:``.

    Args:
        lines: Visible text, one entry per line.

    Returns:
        The municipality, or None.
    """
    for line, following in zip(lines, [*lines[1:], ""], strict=True):
        label = _LABEL.match(normalize_name(line))
        if label is None:
            continue
        place = find_municipality(label["value"] or following)
        if place is not None:
            return place
    return None


def place_in_name(name: str) -> Place | None:
    """Find the municipality in a race name such as ``Corrida de Vila do Conde``.

    The place follows a joining word or a separator and starts with a capital.

    Args:
        name: Race name as published.

    Returns:
        The longest match, or None.
    """
    for match in _IN_NAME.finditer(name):
        words = match[1].split()
        for size in range(len(words), 0, -1):
            text = " ".join(words[:size])
            place = lookup(text)
            if place is not None and normalize_name(text) not in _COMMON:
                return place
    return None
