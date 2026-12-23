"""Build the municipality and parish tables from the official map of Portugal (CAOP).

Download the three archives named in ``SOURCES`` into one directory, then run:
``uv run python -m scripts.make_gazetteer DIRECTORY``. No GIS library is needed.
"""

import csv
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

import sqlalchemy as sa

from scripts.caop_geometry import GRIDS, Wkb, centroid, to_degrees
from sports_api.gazetteer import ALIASES
from sports_api.textutil import normalize_name

_BASE = "https://geo2.dgterritorio.gov.pt/caop/"
SOURCES = {
    "CAOP_Continente_2025-gpkg.zip": (
        "87cd67f4b1fbadf23d9324e6fb231ff05531e4db347af36ccc7c6cbabe3ecd1d"
    ),
    "CAOP_RAA_2025-gpkg.zip": "b0e3b4fe5544647eb4593e0222c6430fae7e50c97f953d8ceae10707c4df9dcf",
    "CAOP_RAM_2025-gpkg.zip": "ae568ca2006e91205601309ff46bc8ae0cc73236165f095f8aa99a5b9a17e5d6",
}
_DATA = Path(__file__).resolve().parents[1] / "src" / "sports_api" / "data"
# Two regions use these names, so the catalog writes the region after them.
_NAMES = {
    ("Lagoa", "azores"): "Lagoa (Açores)",
    ("Calheta de São Jorge", "azores"): "Calheta (Açores)",
    ("Calheta", "madeira"): "Calheta (Madeira)",
}
# The catalog wrote these districts this way before. The names are stored with events.
_DISTRICTS = {
    "Ilha de Porto Santo": "Ilha do Porto Santo",
    "Ilha da Graciosa": "Ilha Graciosa",
}
# Parishes whose name is a common word. A source that writes only this means something else.
_COMMON = {
    *("aldeia", "castelo", "cima", "cova", "cruz", "igreja", "lago"),
    *("monte", "parque", "ponte", "praia", "sado", "serra", "vila"),
}
_SHORTEST = 4
_UNION = re.compile(r"^uni[aã]o d[ae]s? freguesias? d[aeo]s?\s*", re.IGNORECASE)
_LIST = re.compile(r",\s*|\s+e\s+")

_REGIONS = {3763: "mainland", 5014: "azores", 5015: "azores", 5016: "madeira"}


def _packages(folder: Path, work: Path) -> Iterator[Path]:
    """Check each archive against its digest and unpack its GeoPackages."""
    for name, digest in SOURCES.items():
        archive = folder / name
        if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
            raise ValueError(f"{name} is not the expected file")
        with zipfile.ZipFile(archive) as bundle:
            for member in bundle.namelist():
                if member.endswith(".gpkg"):
                    yield Path(bundle.extract(member, work))


def _layer(link: sa.Connection, suffix: str) -> tuple[str, int]:
    """Return the table with that suffix and its EPSG code."""
    name: sa.ColumnClause[str] = sa.column("table_name", sa.String())
    epsg: sa.ColumnClause[int] = sa.column("srs_id", sa.Integer())
    contents = sa.table("gpkg_contents", name, epsg)
    query = sa.select(name, epsg).select_from(contents).where(name.endswith(suffix))
    table, code = link.execute(query).one()
    return table, code


def _text(name: str) -> sa.ColumnClause[str]:
    """Return a text column. A column belongs to one table, so each query makes its own."""
    return sa.column(name, sa.String())


def _municipalities(link: sa.Connection) -> list[tuple[str, str, str, str]]:
    """Return name, district, latitude, and longitude of each municipality."""
    table, epsg = _layer(link, "_municipios")
    shape: sa.ColumnClause[bytes] = sa.column("geom", sa.LargeBinary())
    town, area = _text("municipio"), _text("distrito_ilha")
    query = sa.select(shape, town, area).select_from(sa.table(table, shape, town, area))
    found: list[tuple[str, str, str, str]] = []
    for blob, name, district in link.execute(query):
        _area, east, north = max(centroid(ring) for ring in Wkb(blob).polygons())
        latitude, longitude = to_degrees(GRIDS[epsg], east, north)
        label = _NAMES.get((name, _REGIONS[epsg]), name)
        island = _DISTRICTS.get(district, district)
        found.append((label, island, f"{latitude:.5f}", f"{longitude:.5f}"))
    return found


def _parishes(link: sa.Connection) -> Iterator[tuple[str, str, str]]:
    """Yield each parish name with its municipality and district.

    A merged parish gives the names it is made of. Races still use them.
    """
    table, epsg = _layer(link, "_freguesias")
    name, town, area = _text("freguesia"), _text("municipio"), _text("distrito_ilha")
    query = sa.select(name, town, area).select_from(sa.table(table, name, town, area))
    for parish, municipality, district in link.execute(query):
        label = _NAMES.get((municipality, _REGIONS[epsg]), municipality)
        merged = _UNION.sub("", parish)
        for part in [parish] if merged == parish else _LIST.split(merged):
            yield part.strip(), label, _DISTRICTS.get(district, district)


def _taken_names(towns: list[tuple[str, str, str, str]]) -> set[str]:
    """Return folded names that mean a municipality, a district, an island, or no place."""
    names = {normalize_name(part) for town in towns for part in town[:2]}
    bare = {name.partition(" (")[0] for name in names}
    return bare | {re.sub(r"^ilha d[aeo]s? ", "", name) for name in bare} | set(ALIASES) | _COMMON


def _unique_parishes(
    rows: list[tuple[str, str, str]], towns: list[tuple[str, str, str, str]]
) -> list[tuple[str, str, str]]:
    """Keep names that mean one place only."""
    places: defaultdict[str, dict[tuple[str, str], str]] = defaultdict(dict)
    for parish, town, district in rows:
        places[normalize_name(parish)][(town, district)] = parish
    taken = _taken_names(towns)
    unique = [
        (parish, town, district)
        for name, found in places.items()
        if len(found) == 1 and len(name) >= _SHORTEST and name not in taken
        for (town, district), parish in found.items()
    ]
    return sorted(unique, key=lambda row: (normalize_name(row[0]), row[1]))


def _write(name: str, header: tuple[str, ...], rows: list[tuple[str, ...]]) -> str:
    """Write one table and return its digest."""
    path = _DATA / name
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(folder: Path) -> None:
    """Write both tables and the record of where they come from.

    Args:
        folder: Directory with the archives.
    """
    towns: list[tuple[str, str, str, str]] = []
    parishes: list[tuple[str, str, str]] = []
    with tempfile.TemporaryDirectory() as work:
        for package in _packages(folder, Path(work)):
            engine = sa.create_engine(f"sqlite:///{package}")
            with engine.connect() as link:
                towns.extend(_municipalities(link))
                parishes.extend(_parishes(link))
            engine.dispose()
    towns.sort(key=lambda row: (row[1].startswith("Ilha"), normalize_name(row[0])))
    unique = _unique_parishes(parishes, towns)
    record = {
        "source": "Direção-Geral do Território, CAOP 2025",
        "licence": "CC-BY-4.0",
        "method": "centroid of the largest polygon, GRS80, five decimals",
        "archives": {f"{_BASE}{name}": digest for name, digest in SOURCES.items()},
        "tables": {
            "concelhos.csv": _write(
                "concelhos.csv", ("name", "district", "latitude", "longitude"), [*towns]
            ),
            "freguesias.csv": _write(
                "freguesias.csv", ("parish", "municipality", "district"), [*unique]
            ),
        },
    }
    text = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    (_DATA / "gazetteer.json").write_text(text, encoding="utf-8")
    sys.stdout.write(f"{len(towns)} municipalities, {len(unique)} parishes\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
