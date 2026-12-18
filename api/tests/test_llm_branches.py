"""Additional branch coverage tests for LLM extraction, validation, and worker docs."""

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from sports_api.httpclient import FetchResult
from sports_api.llm import (
    enrich_event_from_document,
    extract_structured_from_text,
    reset_llm_budget,
)
from sports_api.llm_merge import apply_llm_extraction
from sports_api.llm_schema import LlmExtractionOut
from sports_api.models import RaceDistance
from sports_api.pipeline import upsert_event
from sports_api.settings import Settings
from sports_api.worker import _enrich_event_docs
from tests.test_pipeline import _draft


def _cfg(*, budget: int = 5) -> Settings:
    """Build LLM-enabled settings."""
    return Settings(
        api_key="test-api-key-0123456789",
        llm_base_url="https://llm.example.test/v1",
        llm_model="gpt-test",
        llm_api_key="secret",
        llm_daily_budget=budget,
    )


def test_llm_error_branches_and_empty_inputs(session: Session) -> None:
    """Handle invalid PDFs, HTTP errors, empty choices, budget exhaustion, and bad enums."""
    reset_llm_budget()
    event = upsert_event(session, _draft("atrp"))
    session.commit()
    cfg = _cfg(budget=5)

    assert enrich_event_from_document(session, event, b"", cfg) is False
    assert enrich_event_from_document(session, event, b"%PDF-broken", cfg, is_pdf=True) is False
    assert extract_structured_from_text("   ", cfg) is None

    def _err(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    def _empty(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b'{"choices":[]}')

    assert extract_structured_from_text("text", cfg, transport=httpx.MockTransport(_err)) is None
    assert extract_structured_from_text("text", cfg, transport=httpx.MockTransport(_empty)) is None
    assert extract_structured_from_text("text", _cfg(budget=0)) is None

    with pytest.raises(ValidationError):
        LlmExtractionOut.model_validate({"sub_discipline": "invalid"})
    with pytest.raises(ValidationError):
        LlmExtractionOut.model_validate(
            {"distances": [{"name": "10k", "distance_km": 10, "sub_discipline": "invalid"}]}
        )


def test_apply_llm_inserts_missing_distances_and_fills_gaps(session: Session) -> None:
    """Insert distances when event has none, and fill remaining fields without overwriting."""
    empty_draft = _draft("atrp")
    empty_draft.distances = []
    empty_draft.regulamento_url = ""
    event = upsert_event(session, empty_draft)
    session.commit()

    payload = LlmExtractionOut.model_validate(
        {
            "regulamento_url": "https://example.test/reg.pdf",
            "mandatory_gear_summary": "Apito",
            "bib_pickup_info": "Domingo 8h",
            "refund_transfer_policy": "Sem reembolso",
            "distances": [
                {
                    "name": "Trail 20k",
                    "distance_km": 20.0,
                    "sub_discipline": "trail",
                    "elevation_loss_m": 600,
                    "utmb_index_category": "20K",
                    "windows": [
                        {
                            "phase_name": "Fase 1",
                            "opens_at": "2026-01-01T00:00:00Z",
                            "closes_at": "2026-05-01T00:00:00Z",
                            "price_cents": 1500,
                            "federated_price_cents": 1300,
                            "insurance_cents": 200,
                        }
                    ],
                }
            ],
        }
    )
    apply_llm_extraction(session, event, payload)
    session.flush()
    rows = session.query(RaceDistance).filter_by(event_id=event.id).all()
    assert len(rows) == 1
    assert rows[0].utmb_index_category == "20K"
    assert event.regulamento_url == "https://example.test/reg.pdf"

    rows[0].elevation_loss_m = None
    rows[0].utmb_index_category = ""
    rows[0].gpx_url = ""
    apply_llm_extraction(
        session,
        event,
        LlmExtractionOut.model_validate(
            {
                "distances": [
                    {
                        "name": "Trail 20k",
                        "distance_km": 20.0,
                        "sub_discipline": "trail",
                        "elevation_loss_m": 650,
                        "utmb_index_category": "20K",
                        "gpx_url": "https://example.test/20k.gpx",
                    }
                ]
            }
        ),
    )
    assert rows[0].elevation_loss_m == 650
    assert rows[0].gpx_url == "https://example.test/20k.gpx"


def test_worker_enrich_event_docs_fetches_regulamento(session: Session) -> None:
    """Worker enriches both detail body and linked regulamento page."""
    draft = _draft("atrp")
    draft.regulamento_url = "https://example.test/reg.html"
    event = upsert_event(session, draft)
    session.commit()

    def _ok_fetch(url: str) -> FetchResult:
        body = b"<html><body><p>Reembolso: ate 7 dias antes.</p></body></html>"
        return FetchResult(url, 200, body, "", False)

    _enrich_event_docs(
        session,
        event,
        b"<html><body><p>Equipamento obrigatorio: manta.</p></body></html>",
        _ok_fetch,
        Settings(api_key="test-api-key-0123456789"),
    )
    assert "manta" in event.mandatory_gear_summary
    assert "7 dias" in event.refund_transfer_policy
