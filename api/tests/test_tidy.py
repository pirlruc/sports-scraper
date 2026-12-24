"""A model may write a name better, and may not write another one."""

import pytest
from llmkit import FakeService, chat, llm_settings, read_into
from sqlalchemy.orm import Session
from test_pipeline import _draft

from sports_api.edits import edit_event
from sports_api.llm_merge import apply_llm_extraction
from sports_api.llm_schema import LlmExtractionOut
from sports_api.llm_wire import Json
from sports_api.pipeline import upsert_event
from sports_api.present import _event_summary
from sports_api.schema_edit import EventEdit
from sports_api.tidy import is_same_name, shown_name


@pytest.mark.parametrize(
    ("name", "tidied", "same"),
    [
        ("TRAIL DE SICO", "Trail de Sicó", True),
        ("3ªcorrida  da ponte", "3.ª Corrida da Ponte", True),
        ("Meia Maratona-21,1km", "Meia Maratona - 21.1 km", True),
        ("Trail 1,5 km", "Trail 15 km", False),
        ("Trail de Sicó", "Trail da Serra de Sicó", False),
        ("Trail de Sicó", "", False),
    ],
)
def test_the_same_name(name: str, tidied: str, same: bool) -> None:
    """Letters and numbers stay."""
    assert is_same_name(name, tidied) is same
    assert shown_name(name, tidied) == (tidied if same else name)


def _answer(**facts: object) -> LlmExtractionOut:
    """Return what a model said."""
    return LlmExtractionOut.model_validate(facts)


def test_a_tidied_name_shows_until_the_source_renames(session: Session) -> None:
    """The stored name still finds the event, so the next crawl does not flip it back."""
    draft = _draft("atrp")
    draft.name = "TRAIL DE SICO"
    event = upsert_event(session, draft)
    apply_llm_extraction(
        session,
        event,
        _answer(display_name="Trail de Sicó", locality="Santa Cita", circuits=["Taça A"]),
    )
    session.commit()
    again = upsert_event(session, draft)
    assert again.id == event.id
    assert (again.name, again.title, again.locality) == (
        "Trail de Sico",
        "Trail de Sicó",
        "Santa Cita",
    )
    assert _event_summary(session, again).name == "Trail de Sicó"
    assert "santa cita" in again.search_text and again.circuits == ["Taça A"]
    draft.name = "TRAIL DA SERRA"
    assert upsert_event(session, draft).title == "Trail da Serra"


def test_the_town_is_not_a_locality(session: Session) -> None:
    """Nor does a model replace one that is known."""
    event = upsert_event(session, _draft("atrp"))
    apply_llm_extraction(session, event, _answer(locality=event.municipality.upper()))
    assert event.locality == ""
    event.locality = "Aldeia"
    apply_llm_extraction(session, event, _answer(locality="Outra"))
    assert event.locality == "Aldeia"


def test_the_words_of_the_operator_win(session: Session) -> None:
    """A corrected name is shown as it was typed, and a locked one is not tidied again."""
    event = upsert_event(session, _draft("atrp"))
    event.display_name = event.name.title()
    session.commit()
    body = EventEdit.model_validate({"facts": {"name": "trail DA ponte", "locality": "Foz"}})
    out = edit_event(session, str(event.id), body)
    assert (event.title, event.display_name, out.facts.locality) == ("trail DA ponte", "", "Foz")
    assert {"name", "locality"} <= set(out.locked_fields)


def test_a_circuit_needs_its_name_in_the_page(session: Session) -> None:
    """A circuit that the page does not name is dropped, and so is a village without a quote."""
    event = upsert_event(session, _draft("atrp"))
    body = b"<html><body><p>Prova da Best Trail Series, em Santa Cita.</p></body></html>"
    answer: dict[str, Json] = {
        "display_name": event.name,
        "locality": "Santa Cita",
        "circuits": ["Best Trail Series", "Merrell Trail Running Series"],
        "distances": [],
        "evidence": [{"field": "circuits", "quote": "Prova da Best Trail Series"}],
    }
    service = FakeService(chat(answer))
    url = "https://example.test/p"
    assert read_into(session, event, url, body, llm_settings(), transport=service.transport)
    assert (event.circuits, event.locality) == (["Best Trail Series"], "")
