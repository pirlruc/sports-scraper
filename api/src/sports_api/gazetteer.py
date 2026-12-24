"""Municipality centroids for all 308 Portuguese municipalities.

Fonte: Direção-Geral do Território (DGT), CAOP 2025 (CC BY 4.0). ``data/gazetteer.json``
records the files, and ``scripts/make_gazetteer.py`` rebuilds the tables from them. Run it as
``python -m scripts.make_gazetteer``.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

from sports_api.textutil import normalize_name

_DATA = Path(__file__).with_name("data")
_CACHE: list[dict[str, "Place"]] = []
_PARISHES: dict[str, str] = {}
ALIASES: dict[str, str] = {
    "v n gaia": "vila nova de gaia",
    "v n de gaia": "vila nova de gaia",
    "vn gaia": "vila nova de gaia",
    "v n famalicao": "vila nova de famalicao",
    "v n de famalicao": "vila nova de famalicao",
    "v n cerveira": "vila nova de cerveira",
    "v n de cerveira": "vila nova de cerveira",
    "v n poiares": "vila nova de poiares",
    "v n barquinha": "vila nova da barquinha",
    "v n foz coa": "vila nova de foz coa",
    "st tirso": "santo tirso",
    "sta maria da feira": "santa maria da feira",
    "marco canaveses": "marco de canaveses",
    "c lobos": "camara de lobos",
    "r brava": "ribeira brava",
    "p delgada": "ponta delgada",
    "angra": "angra do heroismo",
    "praia da vitoria": "praia da vitoria",
    "viana": "viana do castelo",
    "figueira": "figueira da foz",
    "famalicao": "vila nova de famalicao",
    "vila das aves": "santo tirso",
    "vila real santo antonio": "vila real de santo antonio",
    "caldas": "caldas da rainha",
    "regua": "peso da regua",
    "proenca a nova": "proenca-a-nova",
    "madalena do pico": "madalena",
    "calheta": "calheta (madeira)",
    "calheta acores": "calheta (acores)",
    "calheta madeira": "calheta (madeira)",
    "lagoa acores": "lagoa (acores)",
}


@dataclass(frozen=True)
class Place:
    """One municipality centroid."""

    name: str
    district: str
    latitude: float
    longitude: float


def fill_missing(
    district: str,
    latitude: float | None,
    longitude: float | None,
    municipality: str,
) -> tuple[str, float | None, float | None]:
    """Fill a blank district or point from the municipality name.

    Args:
        district: District already stored. Empty means unknown.
        latitude: Latitude already stored.
        longitude: Longitude already stored.
        municipality: Name used for the lookup.

    Returns:
        District, latitude, and longitude, with gaps filled when the name matches.
    """
    if latitude is not None and longitude is not None and district:
        return district, latitude, longitude
    place = lookup(municipality)
    if place is None:
        return district, latitude, longitude
    if not district:
        district = place.district
    if latitude is None or longitude is None:
        return district, place.latitude, place.longitude
    return district, latitude, longitude


def search(query: str, limit: int = 20) -> list[Place]:
    """Return municipalities whose folded name contains the query.

    Args:
        query: Typeahead text.
        limit: Maximum rows. The cap is 20.

    Returns:
        Matching places. Names that start with the text come first, then by name.
    """
    key = normalize_name(query)
    if not key:
        return []
    found = [(name, place) for name, place in _rows().items() if key in name]
    found.sort(key=lambda row: (not row[0].startswith(key), row[1].name))
    return [place for _name, place in found[: max(1, min(limit, 20))]]


def lookup(municipality: str) -> Place | None:
    """Return the centroid for a municipality name or common alias.

    Args:
        municipality: Name as published by a calendar. Accents are folded.

    Returns:
        The matching place, or None.
    """
    key = " ".join(normalize_name(municipality).replace(".", " ").split())
    if not key:
        return None
    canonical = ALIASES.get(key, key)
    return _rows().get(canonical)


def lookup_parish(name: str) -> Place | None:
    """Return the municipality of a parish whose name is used only once.

    Args:
        name: Parish or former parish, such as ``Querença``.

    Returns:
        The municipality, or None.
    """
    if not _PARISHES:
        with (_DATA / "freguesias.csv").open(encoding="utf-8", newline="") as handle:
            for raw in csv.DictReader(handle):
                _PARISHES[normalize_name(raw["parish"])] = normalize_name(raw["municipality"])
    return _rows().get(_PARISHES.get(normalize_name(name), ""))


def all_places() -> list[Place]:
    """Return all loaded municipality centroids.

    Returns:
        All 308 municipality entries.
    """
    return list(_rows().values())


def _rows() -> dict[str, Place]:
    """Rows."""
    if _CACHE:
        return _CACHE[0]
    found: dict[str, Place] = {}
    with (_DATA / "concelhos.csv").open(encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(handle):
            place = Place(
                name=raw["name"],
                district=raw["district"],
                latitude=float(raw["latitude"]),
                longitude=float(raw["longitude"]),
            )
            found[normalize_name(place.name)] = place
    _CACHE.append(found)
    return found
