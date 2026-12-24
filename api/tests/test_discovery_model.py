"""The language model fills a gap only when the page confirms it."""

import json
from datetime import date

import httpx
import pytest
from crawlkit import LLM
from discoverykit import CLUB, Web, club_race, discover
from sqlalchemy.orm import Session

from sports_api.discovery_model import read_with_model
from sports_api.models import Event

PAGE = "Corrida da Ponte no dia 14 de março, partida em Faro junto ao rio."
MODEL = LLM.model_copy(update={"llm_default_daily_budget": 5})


def _model(**answer: object) -> httpx.MockTransport:
    """Return a model that always answers with the same JSON."""
    content = {"choices": [{"message": {"content": json.dumps(answer)}}]}
    return httpx.MockTransport(lambda _request: httpx.Response(200, json=content))


@pytest.mark.parametrize(
    ("day", "town", "accepted"),
    [
        ("2027-03-14", "Faro", True),
        ("2027-03-15", "Faro", False),
        ("2027-04-14", "Faro", False),
        ("2027-03-14", "Beja", False),
        ("2027-03-14", "Ponte", False),
        (None, "Faro", False),
    ],
)
def test_the_page_must_state_what_the_model_says(
    session: Session, day: str | None, town: str, accepted: bool
) -> None:
    """An invented day or town is dropped, also when the page asks for it."""
    transport = _model(name="Corrida da Ponte", start_date=day, municipality=town)
    assert (read_with_model(session, PAGE, MODEL, transport) is not None) is accepted


def test_a_failed_or_odd_answer_changes_nothing(session: Session) -> None:
    """The verdict of the rules stays."""
    assert read_with_model(session, PAGE, LLM, _model()) is None
    assert read_with_model(session, PAGE, MODEL, _model(organizer="Nome")) is None
    unset = MODEL.model_copy(update={"llm_default_model": ""})
    assert read_with_model(session, PAGE, unset, _model()) is None


def test_a_gap_is_filled_and_counts_for_less(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two points for the model's facts, and four for what the page shows."""
    club_race(session, f"{CLUB}x")
    found = read_with_model(
        session,
        PAGE,
        MODEL,
        _model(name="Corrida da Ponte", start_date="2027-03-14", municipality="Faro"),
    )
    monkeypatch.setattr("sports_api.discovery_judge.read_with_model", lambda *_args: found)
    body = f"<h1>Corrida da Ponte 2027</h1><p>{PAGE}</p><p>Corrida - 10 km</p>"
    links = '<a href="/r">Regulamento</a><a href="/i">Inscrições</a>'
    web = Web({CLUB: body})
    assert discover(session, web, settings=MODEL).rejected == {"low_confidence": 1}
    club_race(session, "").registration_url = "https://outro.example.pt/x"
    session.commit()
    web.pages["https://outro.example.pt/"] = body + links
    run = discover(session, web, settings=MODEL)
    assert run.events_new == 1
    stored = session.query(Event).filter_by(municipality="Faro").one()
    assert (stored.start_date, stored.name) == (date(2027, 3, 14), "Corrida da Ponte")
