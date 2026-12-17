"""Municipality centroids derived from CAOP 2025.

Fonte: Direção-Geral do Território (DGT). The mainland outlines were read from
``https://ogcapi.dgterritorio.gov.pt/collections/municipios`` on 2026-12-17
(CAOP 2025, CC BY 4.0). This table stores the computed centroid of each
polygon, not the outline. The Azores and Madeira are not in that collection.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

from sports_api.textutil import normalize_name

_PATH = Path(__file__).with_name("data") / "concelhos.csv"
_CACHE: list[dict[str, "Place"]] = []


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
        Matching places, ordered by name.
    """
    key = normalize_name(query)
    if not key:
        return []
    found = [place for name, place in _rows().items() if key in name]
    found.sort(key=lambda place: place.name)
    return found[: max(1, min(limit, 20))]


def lookup(municipality: str) -> Place | None:
    """Return the centroid for a municipality name.

    Args:
        municipality: Name as published by a calendar. Accents are folded.

    Returns:
        The matching place, or None.
    """
    key = normalize_name(municipality)
    if not key:
        return None
    return _rows().get(key)


def _rows() -> dict[str, Place]:
    """Rows."""
    if _CACHE:
        return _CACHE[0]
    found: dict[str, Place] = {}
    with _PATH.open(encoding="utf-8", newline="") as handle:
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
