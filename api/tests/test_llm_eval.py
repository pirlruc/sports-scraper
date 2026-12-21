"""Offline golden evaluation suite for server-side LLM extraction (APP-LLM-001)."""

from datetime import date

import httpx
from sqlalchemy.orm import Session

from sports_api.llm import enrich_event_from_document
from sports_api.llm_budget import consume_llm_slot
from sports_api.llm_schema import LlmExtractionOut, scrub_pii
from sports_api.models import RaceDistance
from sports_api.pipeline import upsert_event
from sports_api.settings import Settings
from tests.test_pipeline import _draft


def _llm_settings(*, model: str = "gpt-test", budget: int = 10) -> Settings:
    """Build test settings with server-side LLM options."""
    return Settings(
        api_key="test-api-key-0123456789",
        llm_base_url="https://llm.example.test/v1",
        llm_model=model,
        llm_api_key="secret-llm-key",
        llm_daily_budget=budget,
        llm_max_chars=4000,
        llm_worker=True,
    )


def test_llm_schema_validation_scrubs_pii_and_drops_bad_values() -> None:
    """Validate URL safety, PII scrubbing, enum checks, and numeric bounds."""
    assert "@" not in scrub_pii("Contacte atleta@example.pt ou 912345678")
    valid = LlmExtractionOut.model_validate(
        {
            "event_type": "trail",
            "sub_discipline": "ultra_trail",
            "regulamento_url": "https://racefinder.pt/blocked.pdf",
            "guia_do_atleta_url": "https://example.test/guia.pdf",
            "mandatory_gear_summary": "Manta termica info@example.pt 912345678",
            "distances": [
                {
                    "name": "Ultra 50 km",
                    "distance_km": 50.0,
                    "sub_discipline": "ultra_trail",
                    "elevation_gain_m": 2500,
                    "itra_points": 3,
                    "gpx_url": "javascript:alert(1)",
                }
            ],
        }
    )
    assert (valid.regulamento_url, valid.guia_do_atleta_url, valid.distances[0].gpx_url) == (
        "",
        "https://example.test/guia.pdf",
        "",
    )
    odd = LlmExtractionOut.model_validate(
        {
            "event_type": "swimming",
            "edition_number": 2026,
            "judge": "x",
            "distances": [
                {"name": "Bad", "distance_km": -5, "sub_discipline": "trail"},
                {"name": "Good", "distance_km": 5, "sub_discipline": "swimming"},
            ],
        }
    )
    assert (odd.event_type, odd.edition_number) == ("", None)
    assert [(item.name, item.sub_discipline) for item in odd.distances] == [("Good", "")]


def test_enrich_event_hash_cache_and_non_overwrite(session: Session) -> None:
    """Rules run first, LLM runs once per content hash, and deterministic fields stay intact."""
    draft = _draft("atrp")
    draft.regulamento_url = "https://example.test/verified-reg.pdf"
    event = upsert_event(session, draft)
    session.commit()

    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        payload = (
            '{"choices":[{"message":{"content":'
            '"{\\"regulamento_url\\":\\"https://other.test/overwrite.pdf\\",'
            '\\"guia_do_atleta_url\\":\\"https://example.test/guia.pdf\\",'
            '\\"refund_transfer_policy\\":\\"Transferencia ate 15 dias antes.\\",'
            '\\"distances\\":[{\\"name\\":\\"Curto\\",\\"distance_km\\":18,'
            '\\"sub_discipline\\":\\"trail\\",\\"elevation_gain_m\\":900,'
            '\\"cutoff_minutes\\":240,\\"aid_stations_count\\":3,\\"itra_points\\":1,'
            '\\"gpx_url\\":\\"https://example.test/curto.gpx\\",'
            '\\"evidence\\":\\"Curto de 18 km\\"}],'
            '\\"evidence\\":[{\\"field\\":\\"guia_do_atleta_url\\",'
            '\\"quote\\":\\"Guia do atleta\\"}]}"}}]}'
        )
        return httpx.Response(200, content=payload.encode("utf-8"))

    body = (
        b"<html><body><p>Equipamento obrigatorio: manta e apito. "
        b"Levantamento de dorsais: sabado 18h. Guia do atleta. Curto de 18 km.</p></body></html>"
    )
    cfg = _llm_settings()
    assert enrich_event_from_document(
        session, event, "https://example.test/p", body, cfg, transport=httpx.MockTransport(handler)
    )
    assert (event.regulamento_url, event.guia_do_atleta_url, event.extracted_by_model) == (
        "https://example.test/verified-reg.pdf",
        "https://example.test/guia.pdf",
        "gpt-test",
    )
    assert "manta e apito" in event.mandatory_gear_summary and "sabado 18h" in event.bib_pickup_info
    dist = session.query(RaceDistance).filter_by(event_id=event.id).one()
    assert (dist.elevation_gain_m, dist.itra_points) == (900, 1)
    assert not enrich_event_from_document(
        session, event, "https://example.test/p", body, cfg, transport=httpx.MockTransport(handler)
    )
    assert calls == 1


def test_daily_budget_and_rules_only_fallback(session: Session) -> None:
    """Budget resets on UTC date rollover and falls back cleanly to rules when LLM is off."""
    day1, day2 = date(2026, 6, 1), date(2026, 6, 2)
    granted = [consume_llm_slot(session, 1, today=day) for day in (day1, day1, day2)]
    assert granted == [True, False, True]
    event = upsert_event(session, _draft("atrp"))
    session.commit()
    no_llm = Settings(api_key="test-api-key-0123456789")
    body = b"<html><body><p>Equipamento obrigatorio: frontal e apito.</p></body></html>"
    assert (
        enrich_event_from_document(session, event, "https://example.test/p", body, no_llm) is True
    )
    assert event.extracted_by_model == "rules" and "frontal" in event.mandatory_gear_summary
