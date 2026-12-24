"""Turn the place a source writes into a municipality, district, and region."""

import re

from sports_api.adapters_types import EventDraft
from sports_api.gazetteer import Place, all_places, lookup, lookup_parish
from sports_api.textutil import normalize_name
from sports_api.tidy import village

_SPLIT = re.compile(r"[,;/|·()\u2013\u2014]|\s-\s")
_PREFIX = re.compile(
    r"^(?:(?:concelho|municipio|cidade|vila|baia|praia|estadio|pista|parque|centro|municipal)\s+)+"
    r"d[aeo]s?\s+"
)
# ``Lousa (Concelho de Loures)`` says which town it is.
_STATED = re.compile(r"\b(?:concelho|municipio) d[aeo]s? ([^,;()/|]+)")
# Lousa is a village of Loures. Without its accent, the town of Lousã has the same letters.
_LOUSA = re.compile(r"^\s*Lousa\s*$")
_LOUSA_OF = re.compile(r"^\s*Lousa\s*[,;(/|-](?!.*Coimbra)")
# ``Tapada Real de Mafra`` is a venue that ends in its town. A street is named after any town.
_STREET = re.compile(r"^(?:rua|avenida|av|estrada|largo|praca|travessa)\b")
_OF = re.compile(r"\sd[aeo]s?\s")
_AZORES = re.compile(r"\b(?:acores|azores|sao miguel|sao jorge)\b")


def find_municipality(text: str, region: str = "") -> Place | None:
    """Find the municipality in a place such as ``Baltar, Paredes``.

    Municipalities in any part of the text come before parishes, so ``Fátima, Ourém``
    and ``Ourém, Fátima`` give the same answer.

    Args:
        text: Place as the source writes it.
        region: Region of the event when the source is about one. Blank accepts any.

    Returns:
        The municipality, or None.
    """
    # ``Lousa, Loures`` names the town after the village.
    folded = normalize_name(_LOUSA_OF.sub("", text))
    # Lagoa and Calheta exist twice. The islands decide which one is meant.
    wanted = "azores" if _AZORES.search(folded) else region
    if _LOUSA.match(text):
        return lookup("loures")
    stated = [match.group(1).strip() for match in _STATED.finditer(folded)]
    parts = [*stated, folded.strip(), *_split(folded)]
    town = _first_town(parts, azores=wanted == "azores")
    if town is None:
        return _parish_town(parts, wanted) or _venue_town(folded, wanted)
    return town if stated else _parish_of_district(parts, town) or town


def _split(folded: str) -> list[str]:
    """Return the parts of a place."""
    return [part.strip() for part in _SPLIT.split(folded)]


def _first_town(parts: list[str], *, azores: bool) -> Place | None:
    """Return the first municipality named."""
    named = (_municipality(part, azores=azores) for part in parts)
    return next((place for place in named if place is not None), None)


def _parish_of_district(parts: list[str], capital: Place) -> Place | None:
    """Return the town of a village written with its district, as in ``Pataias, Leiria``.

    Leiria is a town and a district. A parish of another town decides that it is the district.
    """
    if not _names_district(capital):
        return None
    found = (_parish(part) for part in parts if lookup(part) is None)
    return next((town for town in found if town and town.district == capital.district), None)


def _names_district(town: Place) -> bool:
    """Return whether a town has the name of its district."""
    return normalize_name(town.name) == normalize_name(town.district)


def _parish(name: str) -> Place | None:
    """Look up a parish, with and without a prefix such as ``praia da``."""
    return lookup_parish(name) or lookup_parish(_PREFIX.sub("", name))


def _town_in_name(name: str, capital: Place) -> Place | None:
    """Return the town that a race is named after, when its place is only the district.

    ``São Silvestre de Sousel`` in ``Portalegre`` is a race of Sousel. A name with the
    capital in it stays there.
    """
    words = f" {normalize_name(re.sub(r'[^\w-]', ' ', name))} "
    if not _names_district(capital) or f" {normalize_name(capital.name)} " in words:
        return None
    towns = (place for place in all_places() if place.district == capital.district)
    named = [town for town in towns if f" {normalize_name(town.name)} " in words]
    return max(named, key=lambda town: len(town.name), default=None)


def _parish_town(parts: list[str], region: str) -> Place | None:
    """Return the municipality of the first parish named, within the region when there is one."""
    for part in parts:
        place = _parish(part)
        if place is not None and region in {"", region_of(place.district)}:
            return place
    return None


def _venue_town(folded: str, region: str) -> Place | None:
    """Return the municipality that ends the name of a venue, within the region if there is one."""
    if _STREET.match(folded):
        return None
    ends = (lookup(folded[found.end() :]) for found in _OF.finditer(folded))
    towns = (place for place in ends if place is not None)
    return next((town for town in towns if region in {"", region_of(town.district)}), None)


def _municipality(name: str, *, azores: bool) -> Place | None:
    """Look up one part of a place, with and without a prefix such as ``vila de``."""
    place = lookup(f"{name} acores") if azores else None
    return place or lookup(name) or lookup(_PREFIX.sub("", name))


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
    # "mainland" is also the default of a draft, so only the islands are evidence.
    region = draft.region if draft.region != "mainland" else ""
    place = find_municipality(draft.municipality, region)
    if place is None:
        return
    written = draft.municipality
    if _SPLIT.search(written) or lookup_parish(normalize_name(written)) or _LOUSA.match(written):
        draft.locality = village(written, place.name)
    if normalize_name(written) == normalize_name(place.name):
        place = _town_in_name(draft.name, place) or place
    draft.municipality = place.name
    draft.district = place.district
    draft.region = region_of(place.district)
