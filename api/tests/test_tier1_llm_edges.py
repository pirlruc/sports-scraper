"""Edge-case branch coverage tests for Tier 1A/1B adapters and LLM merge."""

from datetime import date
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.orm import Session
from test_pipeline import _draft

from sports_api.adapters import (
    AtrpAdapter,
    FpAtletismoAdapter,
    IslandsAdapter,
    Lap2GoAdapter,
    PortugalRunningAdapter,
)
from sports_api.config import Settings
from sports_api.httpclient import FetchResult
from sports_api.llm import LlmError, extract_structured_from_text
from sports_api.llm_merge import apply_llm_extraction
from sports_api.llm_profiles import environment_profile
from sports_api.llm_schema import LlmExtractionOut
from sports_api.models import RaceDistance
from sports_api.pipeline import upsert_event


def _page(body: bytes, url: str = "https://example.test/p") -> FetchResult:
    """Create a FetchResult."""
    return FetchResult(url=url, status_code=200, body=body, etag="", from_cache=False)


def test_adapter_edge_branches() -> None:
    """Cover invalid links, empty cards, bad TablePress/sitemap rows, and timed DTEND."""
    html = (
        b'<div class="event-card"></div>'
        b'<div class="event-card"><h3>No Date</h3></div>'
        b'<a href="javascript:alert(1)">bad</a><a href="/sobre">Sobre</a>'
    )
    assert Lap2GoAdapter().discover(_page(html)) == []
    assert Lap2GoAdapter().detail(_page(html)) is None

    bad_table = (
        b"<table><tbody><tr><td>1</td></tr><tr><td>Foo</td><td>Bar</td></tr></tbody></table>"
    )
    assert not FpAtletismoAdapter(enabled=True).discover(_page(bad_table))

    sitemap = (
        b"<urlset>"
        b"<url><loc>javascript:bad</loc></url>"
        b"<url><loc>https://example.test/no-date/</loc></url>"
        b"</urlset>"
    )
    assert PortugalRunningAdapter(enabled=True).discover(_page(sitemap)) == []

    ics = (
        b"BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:1\r\nSUMMARY:Trail 10 km\r\n"
        b"DTSTART:20260613T090000Z\r\nDTEND:20260614T180000Z\r\nEND:VEVENT\r\nEND:VCALENDAR"
    )
    atrp = AtrpAdapter().discover(_page(ics))
    assert atrp[0].end_date == date(2026, 6, 14)

    ld = (
        b'<script type="application/ld+json">'
        b'{"@type":"SportsEvent","name":"MIUT","startDate":"2026-04-25"}</script>'
    )
    assert IslandsAdapter(Path("src/sports_api/islands.yml")).detail(_page(ld)) is not None


def test_llm_non_overwrite_unmatched_and_network_error(session: Session) -> None:
    """Cover empty distances, inactive/unmatched distances, existing fields, and HTTP errors."""
    event = upsert_event(session, _draft("atrp"))
    session.commit()
    dist = session.query(RaceDistance).filter_by(event_id=event.id).one()
    dist.elevation_gain_m = 500
    dist.elevation_loss_m = 500
    dist.cutoff_minutes = 180
    dist.aid_stations_count = 2
    dist.itra_points = 1
    dist.utmb_index_category = "20K"
    dist.gpx_url = "https://example.test/existing.gpx"
    session.flush()

    apply_llm_extraction(session, event, LlmExtractionOut())
    apply_llm_extraction(
        session,
        event,
        LlmExtractionOut.model_validate(
            {
                "distances": [
                    {"name": "Curto", "distance_km": 18, "sub_discipline": "trail"},
                    {"name": "Outro 99k", "distance_km": 99, "sub_discipline": "ultra_trail"},
                ]
            }
        ),
    )
    assert dist.elevation_gain_m == 500

    dist.is_active = False
    session.flush()
    apply_llm_extraction(
        session,
        event,
        LlmExtractionOut.model_validate(
            {"distances": [{"name": "Curto", "distance_km": 18, "sub_discipline": "trail"}]}
        ),
    )

    def _boom(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    cfg = Settings(
        api_key="test-api-key-0123456789",
        llm_base_url="https://llm.example.test/v1",
        llm_model="gpt-test",
        llm_api_key=SecretStr("secret"),
    )
    with pytest.raises(LlmError):
        extract_structured_from_text(
            session,
            "texto",
            environment_profile(cfg, "worker"),
            transport=httpx.MockTransport(_boom),
        )
