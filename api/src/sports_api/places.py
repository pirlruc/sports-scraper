"""Turn the place a source writes into a municipality, district, and region."""

import re

from sports_api.adapters_types import EventDraft
from sports_api.gazetteer import Place, lookup
from sports_api.textutil import normalize_name

_SPLIT = re.compile(r"[,;/|·()\u2013\u2014]|\s-\s")
_PREFIX = re.compile(
    r"^(?:(?:concelho|municipio|cidade|vila|baia|estadio|pista|parque|centro|municipal)\s+)+"
    r"d[aeo]s?\s+"
)
_AZORES = re.compile(r"\b(?:acores|azores|sao miguel|sao jorge)\b")


def find_municipality(text: str) -> Place | None:
    """Find the municipality in a place such as ``Baltar, Paredes``.

    Args:
        text: Place as the source writes it.

    Returns:
        The first part that is a municipality, or None.
    """
    folded = normalize_name(text)
    # Lagoa and Calheta exist twice. The islands decide which one is meant.
    suffix = " acores" if _AZORES.search(folded) else ""
    for part in (folded, *_SPLIT.split(folded)):
        name = part.strip()
        place = (lookup(name + suffix) if suffix else None) or lookup(name)
        place = place or lookup(_PREFIX.sub("", name))
        if place is not None:
            return place
    return None


def region_of(district: str) -> str:
    """Return the region of a gazetteer district.

    Args:
        district: District or island name.

    Returns:
        ``madeira``, ``azores``, or ``mainland``.
    """
    if district in {"Ilha da Madeira", "Ilha do Porto Santo"}:
        return "madeira"
    return "azores" if district.startswith("Ilha") else "mainland"


def settle_place(draft: EventDraft) -> None:
    """Replace the source's place with the official municipality when it is known.

    Args:
        draft: Event whose municipality may be a locality, a list, or an alias.
    """
    place = find_municipality(draft.municipality)
    if place is None:
        return
    draft.municipality = place.name
    draft.district = place.district
    draft.region = region_of(place.district)
