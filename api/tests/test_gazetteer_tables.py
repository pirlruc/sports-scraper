"""The municipality and parish tables and where they come from."""

import csv
import hashlib
from pathlib import Path

import pytest
from pydantic import BaseModel, ConfigDict

from sports_api import gazetteer
from sports_api.adapters_types import EventDraft
from sports_api.gazetteer import all_places, lookup, lookup_parish
from sports_api.places import find_municipality, region_of, settle_place
from tests.test_pipeline import _draft

_DATA = Path(gazetteer.__file__).with_name("data")
# South, north, west, and east of each island region.
_BOXES = {"azores": (36.9, 39.75, -31.3, -25.0), "madeira": (32.6, 33.15, -17.3, -16.2)}


class _Record(BaseModel):
    """The provenance file."""

    model_config = ConfigDict(extra="ignore")

    archives: dict[str, str]
    tables: dict[str, str]


def test_tables_match_their_record() -> None:
    """A table that was edited by hand does not match the record of the build."""
    record = _Record.model_validate_json((_DATA / "gazetteer.json").read_bytes())
    assert len(record.archives) == 3
    for name, digest in record.tables.items():
        assert hashlib.sha256((_DATA / name).read_bytes()).hexdigest() == digest, name


def _is_inside(row: dict[str, str]) -> bool:
    """Return whether a row has five decimals and lies in the box of its region."""
    south, north, west, east = _BOXES[region_of(row["district"])]
    inside = south < float(row["latitude"]) < north and west < float(row["longitude"]) < east
    return inside and len(row["latitude"].partition(".")[2]) == 5


def test_island_points_are_on_their_islands() -> None:
    """Every island municipality has a point of full precision inside its region."""
    with (_DATA / "concelhos.csv").open(encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["district"].startswith("Ilha")]
    assert len(rows) == 30
    outside = [row["name"] for row in rows if not _is_inside(row)]
    assert outside == []


def test_funchal_is_not_at_sea() -> None:
    """The islets far to the south do not pull the point off the island."""
    funchal = lookup("Funchal")
    assert funchal is not None
    assert round(funchal.latitude, 2) == 32.68


def test_every_parish_belongs_to_a_municipality() -> None:
    """No parish hides a municipality, and each one leads to a real one."""
    with (_DATA / "freguesias.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) > 2000
    towns = {place.name for place in all_places()}
    assert {row["municipality"] for row in rows} <= towns
    assert not {row["parish"] for row in rows} & towns


@pytest.mark.parametrize(
    ("text", "region", "expected"),
    [
        ("Querença", "", "Loulé"),
        ("Fátima, Ourém", "", "Ourém"),
        ("PDR - Ramalde", "", "Porto"),
        ("Famalicão", "", "Vila Nova de Famalicão"),
        ("Vila das Aves", "", "Santo Tirso"),
        ("Água de Pena", "madeira", "Machico"),
        ("Calheta", "azores", "Calheta (Açores)"),
        ("Querença", "madeira", ""),
        ("Querença, Açores", "", ""),
        ("Vila", "", ""),
        ("Rio Tinto", "", ""),
    ],
)
def test_a_parish_resolves_when_it_is_unique(text: str, region: str, expected: str) -> None:
    """A name used twice, a common word, or one of another region gives nothing."""
    place = find_municipality(text, region)
    assert (place.name if place else "") == expected


def test_a_source_about_madeira_settles_in_madeira() -> None:
    """The region of an island source decides, and the default of a draft does not."""
    draft: EventDraft = _draft("aamadeira", municipality="Caniço")
    draft.region = "madeira"
    settle_place(draft)
    assert (draft.municipality, draft.region) == ("Santa Cruz", "madeira")
    assert lookup_parish("Praia Inventada") is None
