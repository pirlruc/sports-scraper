"""Query filters and empty tracked lookups."""

import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from sports_api.app import create_app
from sports_api.db import make_engine, make_session_factory
from sports_api.models import (
    EnrollmentWindow,
    Event,
    HistoricalEventStats,
    RaceDistance,
    RaceResult,
)
from sports_api.present import _stats_out, _window_out
from sports_api.schemas import EventPageOut, ResultPageOut
from sports_api.settings import Settings
from sports_api.textutil import normalize_name, slug_for
from tests.callapi import call
from tests.readjson import read_model


def test_queries_and_summary(session: Session, settings: Settings) -> None:
    """Test queries and summary."""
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
        status="upcoming",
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
    twin = Event(
        name="Outro Dois",
        slug=slug_for("Outro Dois", 2026, "Funchal"),
        normalized_name=normalize_name("Outro Dois"),
        search_text=normalize_name("Outro Dois Funchal"),
        event_type="road_running",
        sub_discipline="road",
        region="madeira",
        district="Ilha",
        municipality="Funchal",
        start_date=date(2026, 8, 2),
        edition_year=2026,
        status="upcoming",
        circuits_and_certifications=["ITRA"],
    )
    session.add(twin)
    session.flush()
    twin_distance = RaceDistance(
        event_id=twin.id, name="10", distance_km=10, distance_bucket="10k", elevation_gain_m=10
    )
    session.add(twin_distance)
    session.flush()
    session.add(
        EnrollmentWindow(
            event_id=twin.id,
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
    params: dict[str, str | int | float | bool | None] = {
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
    page = call(client, "GET", "/api/v1/events", params=params)
    assert page.status_code == 200
    cursor = read_model(page, EventPageOut).next_cursor
    if cursor:
        assert (
            call(client, "GET", "/api/v1/events", params={**params, "cursor": cursor}).status_code
            == 200
        )
    filtered = call(
        client,
        "GET",
        f"/api/v1/events/{event.id}/results",
        params={
            "race_distance_id": str(distance.id),
            "team": "nope",
            "category": "M40",
            "status": "dnf",
        },
    )
    assert read_model(filtered, ResultPageOut).items == []
    engine.dispose()


def test_missing_tracked_and_empty_stats(session: Session, settings: Settings) -> None:
    """Test missing tracked and empty stats."""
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
    session.add(
        EnrollmentWindow(
            event_id=event.id,
            phase_name="Early",
            opens_at=datetime.now(UTC),
            closes_at=datetime.now(UTC) + timedelta(days=1),
            price_cents=100,
        ),
    )
    session.commit()
    engine = make_engine(settings)
    client = TestClient(create_app_from(settings, engine))
    assert read_model(call(client, "GET", "/api/v1/results/search"), ResultPageOut).items == []
    missing = uuid.uuid4()
    headers = {"X-API-Key": settings.api_key}
    assert call(client, "DELETE", f"/api/v1/tracked/{missing}", headers=headers).status_code == 404
    assert (
        call(client, "GET", f"/api/v1/tracked/{missing}/results", headers=headers).status_code
        == 404
    )
    window = session.query(EnrollmentWindow).one()
    assert _window_out(window).race_distance_id is None
    stats = HistoricalEventStats(
        event_id=event.id, race_distance_id=distance.id, finisher_count=0, dnf_rate_pct=0
    )
    assert _stats_out(stats).finisher_count == 0
    engine.dispose()


def create_app_from(settings: Settings, engine: Engine) -> FastAPI:
    """Create app from."""
    return create_app(settings, make_session_factory(engine))
