"""Municipality centroid lookup."""

from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from sports_api.gazetteer import lookup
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


def test_a_blank_point_is_filled(session: Session) -> None:
    """A draft without coordinates takes the municipality centroid."""
    draft = _draft("atrp", "Sintra")
    event = upsert_event(session, draft)
    assert event.district == "Lisboa"
    assert event.latitude is not None
    assert 38.6 < event.latitude < 39.0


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
