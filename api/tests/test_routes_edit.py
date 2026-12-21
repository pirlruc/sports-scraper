"""The routes of the edit form."""

from sqlalchemy.orm import Session

from sports_api.schema_edit_out import CapabilitiesOut, EventEditOut
from sports_api.settings import Settings
from tests.callapi import call
from tests.editkit import crawled
from tests.readjson import read_model
from tests.test_api import _client

BASE = "/api/v1/admin/events"


def _key(settings: Settings) -> dict[str, str]:
    """Return the operator header."""
    return {"X-API-Key": settings.api_key}


def test_every_route_needs_the_key(session: Session, settings: Settings) -> None:
    """Without the operator key nothing is shown, changed, or analysed."""
    url, client = f"{BASE}/{crawled(session).slug}", _client(settings)
    assert call(client, "GET", url).status_code == 401
    assert call(client, "PATCH", url, body={}).status_code == 401
    assert call(client, "POST", f"{url}/analysis").status_code == 401
    assert call(client, "GET", "/api/v1/admin/capabilities").status_code == 401


def test_without_a_model_there_is_no_analysis(session: Session, settings: Settings) -> None:
    """The server says so before it reads anything."""
    url, client = f"{BASE}/{crawled(session).slug}/analysis", _client(settings)
    can = call(client, "GET", "/api/v1/admin/capabilities", headers=_key(settings))
    assert not read_model(can, CapabilitiesOut).analysis
    pdf = {**_key(settings), "Content-Type": "application/pdf"}
    refused = client.post(url, content=b"%PDF", headers=pdf)
    assert (refused.status_code, "analysis_off" in refused.text) == (409, True)
    assert client.post(url, headers=_key(settings)).status_code == 409


def test_an_event_is_read_and_corrected(session: Session, settings: Settings) -> None:
    """The slug works too, and an unknown field or code is refused."""
    url, client = f"{BASE}/{crawled(session).slug}", _client(settings)
    key = _key(settings)
    stored = read_model(call(client, "GET", url, headers=key), EventEditOut)
    assert stored.facts.name == "Corrida Ficticia"
    facts = {"name": "Outra", "sub_discipline": "ultra_trail"}
    changed = client.patch(url, json={"facts": facts}, headers=key)
    out = read_model(changed, EventEditOut)
    assert out.locked_fields == ["event_type", "name"]
    assert (out.facts.event_type, out.facts.sub_discipline) == ("road", "ultra_trail")
    assert client.patch(url, json={"facts": {"nome": "x"}}, headers=key).status_code == 422
    assert client.patch(url, json={"unlock": ["nome"]}, headers=key).status_code == 422
