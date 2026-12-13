"""Branches the main tests do not reach."""

import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from sports_api.adapters import build_registry
from sports_api.db import make_engine, make_session_factory
from sports_api.httpclient import FetchResult, SafeClient
from sports_api.main import __getattr__ as load_attr
from sports_api.matching import link_kind, name_score, refresh_links
from sports_api.models import (
    EnrollmentWindow,
    Event,
    HistoricalEventStats,
    RaceDistance,
    RaceResult,
    TrackedEntity,
)
from sports_api.pipeline import results_are_stable, upsert_event
from sports_api.present import _stats_dict, _window_dict
from sports_api.settings import Settings
from sports_api.textutil import normalize_name, slug_for
from sports_api.worker import run_once, try_lock
from tests.test_pipeline import _draft


def test_parser_edges() -> None:
    registry = build_registry(__import__("pathlib").Path("src/sports_api/islands.yml"))
    page = FetchResult("https://example.test", 200, b"", "", False)
    with pytest.raises(Exception):
        registry["lap2go"].results(page)
    empty = b'<script type="application/ld+json"> </script><script type="application/ld+json">{"@type":"Thing"}</script>'
    assert (
        registry["atrp"].discover(FetchResult("https://example.test", 200, empty, "", False)) == []
    )
    geo = b'<script type="application/ld+json">{"@type":"SportsEvent","name":"N","startDate":"2026-01-01","location":{"geo":{}}}</script>'
    assert (
        registry["atrp"]
        .discover(FetchResult("https://example.test", 200, geo, "", False))[0]
        .latitude
        is None
    )
    article = b'<article class="race"><time datetime="2026-01-01"></time></article>'
    assert (
        registry["atrp"].discover(FetchResult("https://example.test", 200, article, "", False))
        == []
    )
    body = b'{"events":[{"id":"1","name":"N","date":"2026-01-02","distances":"no"},{"id":"2","name":"M","date":"2026-01-03","distances":[{"name":"x"}]}],"results":[{"bib":"","name":"Z","rank":""}]}'
    drafts = registry["stopandgo"].discover(
        FetchResult("https://example.test", 200, body, "", False)
    )
    assert drafts[0].distances == []
    assert drafts[1].distances[0].price_cents is None
    assert (
        registry["stopandgo"]
        .results(FetchResult("https://example.test", 200, body, "", False))[0]
        .overall_rank
        is None
    )


def test_http_delay_and_blank_redirect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404)
        if request.url.path == "/blank":
            return httpx.Response(302, headers={"location": ""})
        return httpx.Response(200, content=b"ok")

    settings = Settings(
        api_key="test-api-key-0123456789",
        http_delay_seconds=0.01,
        cache_dir=tmp_path,
        body_limit_bytes=1000,
    )
    client = SafeClient(
        settings, transport=httpx.MockTransport(handler), resolver=lambda _host: ["8.8.8.8"]
    )
    assert client.fetch("https://example.test/a").body == b"ok"
    assert client.fetch("https://example.test/blank").status_code == 302
    client.close()
    monkeypatch.setattr(
        "sports_api.httpclient.socket.getaddrinfo",
        lambda *_a, **_k: [
            (None, None, None, None, ("1.1.1.1", 0)),
            (None, None, None, None, ("1.1.1.1", 0)),
        ],
    )
    from sports_api.httpclient import resolve_global

    assert resolve_global("example.test") == ["1.1.1.1"]


def test_queries_and_summary(session: Session, settings: Settings) -> None:
    event = Event(
        name="Outro",
        slug=slug_for("Outro", 2026, "Funchal"),
        normalized_name=normalize_name("Outro"),
        search_text=normalize_name("Outro Funchal"),
        event_type="road_running",
        sub_discipline="road",
        region="madeira",
        district="Ilha",
        municipality="Funchal",
        start_date=date(2026, 8, 1),
        edition_year=2026,
        status="cancelled",
        circuits_and_certifications=["ITRA"],
    )
    session.add(event)
    session.flush()
    distance = RaceDistance(
        event_id=event.id, name="10", distance_km=10, distance_bucket="10k", elevation_gain_m=10
    )
    session.add(distance)
    session.flush()
    session.add(
        EnrollmentWindow(
            event_id=event.id,
            phase_name="Early",
            opens_at=datetime.now(UTC) + timedelta(days=2),
            closes_at=datetime.now(UTC) + timedelta(days=20),
            price_cents=100,
        ),
    )
    session.add(
        RaceResult(
            event_id=event.id,
            race_distance_id=distance.id,
            athlete_name="Carlos",
            normalized_athlete_name="carlos",
            status="finished",
            overall_rank=8,
        ),
    )
    session.commit()
    engine = make_engine(settings)
    client = TestClient(create_app_from(settings, engine))
    params = {
        "event_type": "road_running",
        "sub_discipline": "road",
        "district": "Ilha",
        "distance_bucket": "10k",
        "min_distance_km": 5,
        "max_distance_km": 15,
        "min_elevation_m": 1,
        "date_from": "2026-07-01",
        "date_to": "2026-09-01",
        "enrollment_status": "opening_soon",
        "certification": "ITRA",
        "has_regulamento": False,
        "limit": 1,
    }
    page = client.get("/api/v1/events", params=params)
    assert page.status_code == 200
    cursor = page.json()["next_cursor"]
    if cursor:
        assert client.get("/api/v1/events", params={**params, "cursor": cursor}).status_code == 200
    filtered = client.get(
        f"/api/v1/events/{event.id}/results",
        params={
            "race_distance_id": str(distance.id),
            "team": "nope",
            "category": "M40",
            "status": "dnf",
        },
    )
    assert filtered.json()["items"] == []
    assert client.get("/api/v1/results/search").json()["items"] == []
    missing = uuid.uuid4()
    headers = {"X-API-Key": settings.api_key}
    assert client.delete(f"/api/v1/tracked/{missing}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/tracked/{missing}/results", headers=headers).status_code == 404
    window = session.query(EnrollmentWindow).one()
    assert _window_dict(window)["race_distance_id"] is None
    stats = HistoricalEventStats(
        event_id=event.id, race_distance_id=distance.id, finisher_count=0, dnf_rate_pct=0
    )
    assert _stats_dict(stats)["finisher_count"] == 0
    engine.dispose()


def create_app_from(settings: Settings, engine: Engine) -> FastAPI:
    from sports_api.app import create_app

    return create_app(settings, make_session_factory(engine))


def test_matcher_and_merge(session: Session, settings: Settings) -> None:
    assert name_score("Ana Ficticia", ["Ana Ficticia"]) == 100
    assert link_kind(10, settings) is None
    assert link_kind(85, settings) == "suggestion"
    first = upsert_event(session, _draft("stopandgo"))
    again = upsert_event(session, _draft("stopandgo"))
    assert again.id == first.id
    bare = _draft("atrp")
    bare.distances = []
    bare.registration_url = ""
    bare.results_url = ""
    upsert_event(session, bare)
    empty = Event(
        name="Vazio",
        slug="vazio",
        normalized_name="vazio",
        event_type="road_running",
        sub_discipline="road",
        region="mainland",
        start_date=date(2026, 1, 1),
        edition_year=2026,
    )
    assert results_are_stable(empty, datetime.now(UTC)) is False
    distance = session.query(RaceDistance).first()
    assert distance is not None
    session.add(
        RaceResult(
            event_id=first.id,
            race_distance_id=distance.id,
            athlete_name="Ana Ficticia",
            normalized_athlete_name=normalize_name("Ana Ficticia"),
            team_name="Clube",
            normalized_team_name="clube",
            status="dns",
        ),
    )
    session.add(TrackedEntity(entity_type="team", display_name="Clube", aliases=[]))
    session.add(TrackedEntity(entity_type="athlete", display_name="Nobody", aliases=["Nope"]))
    session.commit()
    assert refresh_links(session, settings) >= 1


def test_lock_busy_and_idle(session: Session, settings: Settings) -> None:
    other = make_session_factory(make_engine(settings))()
    assert try_lock(other)
    assert run_once(session, settings, lambda url: FetchResult(url, 200, b"", "", False)) == 0
    other.close()
    with pytest.raises(AttributeError):
        load_attr("missing")
