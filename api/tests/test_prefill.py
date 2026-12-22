"""A page of a race fills the submission form. Nothing is stored."""

import json
from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.present import ApiError
from sports_api.schema_submissions import SubmissionPrefillOut
from sports_api.schemas import ErrorOut
from sports_api.settings import Settings
from sports_api.submission_prefill import prefill_submission
from tests.analysiskit import Site
from tests.callapi import call
from tests.crawlkit import LLM
from tests.readjson import read_model
from tests.test_api import _client

TODAY = date(2027, 1, 10)
URL = "https://trilhos.example.pt/prova"
MODEL = LLM.model_copy(update={"llm_daily_budget": 5})
WRITTEN = b"""<html><body><h1>Trail de Vila do Conde</h1>
<p>Data: 14 de mar\xc3\xa7o de 2027</p><p>Trail Longo - 20 km</p>
<a href="/reg.pdf">Regulamento</a><p>Organiza\xc3\xa7\xc3\xa3o: Nome Fict\xc3\xadcio</p></body></html>"""
GAP = (
    "<html><body><h1>Corrida da Ponte 2027</h1><p>Corrida da Ponte no dia 14 de mar\u00e7o,"
    " partida em Faro junto ao rio.</p><p>Corrida - 10 km</p></body></html>"
).encode()

TOWNLESS = (
    "<html><body><h1>Grande Corrida de Ano Novo</h1><p>Data: 1 de mar\u00e7o de 2027</p>"
    "<p>Corrida - 10 km</p></body></html>"
).encode()
YEARLESS = (
    "<html><body><h1>Grande Corrida de Ano Novo</h1><p>No dia 1 de mar\u00e7o.</p>"
    "<p>Corrida - 10 km</p></body></html>"
).encode()


def _model(**answer: object) -> httpx.MockTransport:
    """Return a model that always answers with the same JSON."""
    content = {"choices": [{"message": {"content": json.dumps(answer)}}]}
    return httpx.MockTransport(lambda _request: httpx.Response(200, json=content))


def _read(
    session: Session, tmp_path: Path, body: bytes, settings: Settings = MODEL, **use: object
) -> SubmissionPrefillOut:
    """Read a page served by a fake site."""
    transport = use.get("transport")
    return prefill_submission(
        session,
        URL,
        settings,
        TODAY,
        client=Site(tmp_path, body),
        transport=transport if isinstance(transport, httpx.MockTransport) else None,
    )


def _refused(session: Session, tmp_path: Path, url: str = URL, **site: object) -> str:
    """Return the code of a refused reading."""
    body = site.get("body", WRITTEN)
    status = site.get("status", 200)
    assert isinstance(body, bytes) and isinstance(status, int)
    with pytest.raises(ApiError) as caught:
        prefill_submission(session, url, MODEL, TODAY, client=Site(tmp_path, body, status))
    return caught.value.code


def test_the_page_itself_fills_the_form(session: Session, tmp_path: Path) -> None:
    """The rules read the day, the town, and the links, and no person's name."""
    out = _read(session, tmp_path, WRITTEN)
    assert (out.name, out.start_date, out.municipality) == (
        "Trail de Vila do Conde",
        date(2027, 3, 14),
        "Vila do Conde",
    )
    assert (out.district, out.region, out.event_type) == ("Porto", "mainland", "trail")
    assert (out.regulamento_url, out.official_url, out.read_by) == (
        "https://trilhos.example.pt/reg.pdf",
        URL,
        "rules",
    )
    assert session.query(Event).count() == 0


def test_the_model_fills_a_gap_that_the_page_confirms(session: Session, tmp_path: Path) -> None:
    """The year is missing in the text, so the model is asked, and the page must agree."""
    said = _model(name="Corrida da Ponte", start_date="2027-03-14", municipality="Faro")
    out = _read(session, tmp_path, GAP, transport=said)
    assert (out.start_date, out.municipality, out.read_by) == (date(2027, 3, 14), "Faro", "model")
    past = _model(name="Corrida da Ponte", start_date="2026-03-14", municipality="Faro")
    with pytest.raises(ApiError) as caught:
        _read(session, tmp_path, GAP, transport=past)
    assert caught.value.code == "no_race"
    with pytest.raises(ApiError):
        _read(session, tmp_path, GAP, Settings(api_key="test-api-key-0123456789"))


def test_a_page_without_a_town_still_fills_the_rest(session: Session, tmp_path: Path) -> None:
    """The person picks the town, so the name and day are worth giving without one.

    The model must still name a town, as it must for discovery.
    """
    out = _read(session, tmp_path, TOWNLESS, Settings(api_key="test-api-key-0123456789"))
    assert (out.name, out.start_date, out.read_by) == (
        "Grande Corrida de Ano Novo",
        date(2027, 3, 1),
        "rules",
    )
    assert (out.municipality, out.district, out.region) == ("", "", "")
    said = _model(name="Grande Corrida de Ano Novo", start_date="2027-03-01")
    with pytest.raises(ApiError) as caught:
        _read(session, tmp_path, YEARLESS, transport=said)
    assert caught.value.code == "no_race"


def test_a_page_without_a_race_or_out_of_reach_is_refused(session: Session, tmp_path: Path) -> None:
    """Each failure has its own code, and nothing is stored."""
    assert _refused(session, tmp_path, body=b"<html><body><p>Bem-vindo</p></body></html>") == (
        "no_race"
    )
    assert _refused(session, tmp_path, status=404) == "page_unavailable"
    assert _refused(session, tmp_path, status=0) == "page_unavailable"
    assert _refused(session, tmp_path, url="ftp://example.pt/x") == "bad_url"
    assert _refused(session, tmp_path, url="  ") == "bad_url"


def test_the_route_checks_the_address_first(session: Session, settings: Settings) -> None:
    """A wrong address is refused before any fetch."""
    answer = call(_client(settings), "POST", "/api/v1/submissions/prefill", body={"url": "nope"})
    assert (answer.status_code, read_model(answer, ErrorOut).code) == (400, "bad_url")
