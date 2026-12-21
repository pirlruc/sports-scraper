"""A fact that a model cannot quote from the document is dropped."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from sports_api.llm import enrich_event_from_document
from sports_api.llm_evidence import fold, is_quoted, keep_quoted
from sports_api.llm_wire import Json
from sports_api.pipeline import upsert_event
from tests.llmkit import FakeService, chat, llm_settings
from tests.test_pipeline import _draft

TEXT = "Partida:  no “Largo  da Feira” – às 10h. Inscrições: 10 € até 1 de maio."


def test_quotes_are_compared_without_case_spacing_or_typography() -> None:
    """A gap marked with three dots joins two parts, and each part must be found."""
    folded = fold(TEXT)
    assert is_quoted('PARTIDA: no "Largo da Feira" - às 10h', folded)
    assert is_quoted("Partida: … Inscrições: 10 €", folded)
    assert not is_quoted("Partida … com chip", folded)
    assert not is_quoted("às", folded)
    assert not is_quoted("", folded)
    assert not is_quoted(12, folded)


def test_only_quoted_facts_distances_and_phases_stay() -> None:
    """Facts outside the quoted list, such as a name, need no quote of their own."""
    answer: Json = {
        "start_place": "Largo da Feira",
        "has_chip_timing": True,
        "evidence": [
            {"field": "start_place", "quote": "no “Largo da Feira”"},
            {"field": "has_chip_timing", "quote": "chip"},
            {"field": {"not": "a name"}, "quote": "Largo da Feira"},
            "not an object",
        ],
        "distances": [
            {
                "name": "10 km",
                "evidence": "às 10h",
                "windows": [{"evidence": "10 € até 1 de maio"}, {"evidence": "5 €"}],
            },
            {"name": "Ultra", "evidence": "50 km"},
        ],
    }
    kept = keep_quoted(answer, TEXT)
    assert isinstance(kept, dict)
    assert set(kept) == {"start_place", "evidence", "distances"}
    assert kept["distances"] == [
        {"name": "10 km", "evidence": "às 10h", "windows": [{"evidence": "10 € até 1 de maio"}]}
    ]
    assert keep_quoted([1], TEXT) == [1]
    assert keep_quoted({"distances": "none"}, TEXT) == {"evidence": [], "distances": []}


def test_the_worker_asks_the_model_only_when_allowed(session: Session) -> None:
    """Without the switch, the rules still read the page and no call is made."""
    event = upsert_event(session, _draft("atrp"))
    body = b"<html><body><p>Partida no Largo da Feira.</p></body></html>"
    answer: dict[str, Json] = {
        "start_place": "Largo da Feira",
        "evidence": [{"field": "start_place", "quote": "Partida no Largo da Feira"}],
    }
    service = FakeService(chat(answer))
    now = datetime(2026, 6, 1, tzinfo=UTC)
    off = llm_settings().model_copy(update={"llm_worker": False})
    assert enrich_event_from_document(session, event, "https://a.test/r", body, off, now=now)
    assert (service.requests, event.start_place, event.extracted_by_model) == ([], "", "rules")
    on = llm_settings()
    assert enrich_event_from_document(
        session, event, "https://a.test/r", body, on, transport=service.transport, now=now
    )
    assert (len(service.requests), event.start_place) == (1, "Largo da Feira")
