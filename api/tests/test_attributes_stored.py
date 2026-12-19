"""Scoring and timing facts on stored events."""

from datetime import date

from sqlalchemy.orm import Session

from sports_api.llm import enrich_event_from_document
from sports_api.llm_merge import apply_llm_extraction
from sports_api.llm_schema import LlmDistanceOut, LlmExtractionOut
from sports_api.models import Event
from sports_api.pipeline import upsert_event
from sports_api.settings import Settings
from tests.test_pipeline import _draft


def test_next_edition_on_the_same_page_resets_what_was_of_last_year(session: Session) -> None:
    """A source row that moves to the next year does not keep edition and scoring."""
    first = _draft("werun")
    first.name = "III Trail da Serra - Circuito Nacional de Trail"
    event = upsert_event(session, first)
    assert (event.edition_number, event.competitions) == (3, ["atrp_national_trail"])
    again = _draft("werun")
    again.name = "Trail da Serra"
    again.start_date = date(2027, 6, 13)
    event = upsert_event(session, again)
    assert event.start_date.year == 2027
    assert (event.edition_number, event.competitions) == (None, [])
    assert event.series_key == "trail da serra"


def _timed(session: Session) -> Event:
    """Store a children's race of a timing company and read its regulamento."""
    draft = _draft("xistarca")
    draft.distances[0].name = "Corrida Kids"
    event = upsert_event(session, draft)
    assert event.timing_provider == "xistarca"
    page = "<p>Cronometragem: Lap2Go, com chip. Maiores de 18. 7.ª edição. Sem pacers.</p>"
    settings = Settings(api_key="test-api-key-0123456789", llm_base_url="")
    assert enrich_event_from_document(
        session, event, "https://example.test/reg", page.encode(), settings
    )
    return event


def test_a_document_writes_what_it_states(session: Session) -> None:
    """The named company replaces the guess, and an adult age skips a youth race."""
    event = _timed(session)
    assert (event.timing_provider, event.edition_number) == ("lap2go", 7)
    assert (event.has_chip_timing, event.has_pacers) == (True, False)
    assert event.distances[0].is_youth is True
    assert event.distances[0].min_age is None


def test_the_model_only_fills_gaps(session: Session) -> None:
    """An answer of the model never replaces a fact that a rule read."""
    event = _timed(session)
    distance = LlmDistanceOut(name="Corrida Kids", distance_km=18, min_age=10)
    answer = LlmExtractionOut(edition_number=9, timing_provider="Fulano", distances=[distance])
    apply_llm_extraction(session, event, answer)
    assert (event.timing_provider, event.edition_number) == ("lap2go", 7)
    assert event.distances[0].min_age == 10
    assert LlmExtractionOut(timing_provider="Stop and Go").timing_provider == "stopandgo"
