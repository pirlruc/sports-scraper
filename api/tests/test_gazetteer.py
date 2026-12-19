"""Municipality centroid lookup."""

from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from sports_api.gazetteer import all_places, lookup, search
from sports_api.pipeline import upsert_event
from sports_api.schemas import MunicipalityOut
from sports_api.settings import Settings
from tests.callapi import call
from tests.test_api import _client
from tests.test_pipeline import _draft


def test_agueda_resolves() -> None:
    """An accent-folded mainland name returns its district and a point."""
    place = lookup("Águeda")
    assert place is not None
    assert place.district == "Aveiro"
    assert 40.4 < place.latitude < 40.8
    assert lookup("") is None
    assert lookup("Nao Existe") is None


def test_islands_and_aliases_resolve() -> None:
    """All 308 municipalities load and Azores/Madeira + aliases resolve."""
    assert len(all_places()) == 308
    azores = lookup("P. Delgada")
    assert azores is not None
    assert azores.name == "Ponta Delgada"
    madeira = lookup("Funchal")
    assert madeira is not None
    assert madeira.district == "Ilha da Madeira"
    gaia = lookup("V.N. Gaia")
    assert gaia is not None
    assert gaia.name == "Vila Nova de Gaia"


def test_a_blank_point_is_filled(session: Session) -> None:
    """A draft without coordinates takes the municipality centroid."""
    draft = _draft("atrp", "Sintra")
    event = upsert_event(session, draft)
    assert event.district == "Lisboa"
    assert event.latitude is not None
    assert 38.6 < event.latitude < 39.0
    assert event.coords_precision == "municipality"


def test_municipality_typeahead(settings: Settings) -> None:
    """The geo route returns the matching centroid and nothing for a blank query."""
    client = _client(settings)
    rows = TypeAdapter(list[MunicipalityOut]).validate_json(
        call(client, "GET", "/api/v1/geo/municipalities", params={"q": "agueda"}).content,
    )
    assert rows[0].district == "Aveiro"
    blank = TypeAdapter(list[MunicipalityOut]).validate_json(
        call(client, "GET", "/api/v1/geo/municipalities").content,
    )
    assert blank == []


def test_names_that_start_with_the_text_come_first() -> None:
    """Typing ``la`` offers Lagoa before Alandroal, which only contains it."""
    names = [place.name for place in search("la")]
    assert names[:2] == ["Lagoa", "Lagoa (Açores)"]
    assert "Alandroal" not in names[:5]
