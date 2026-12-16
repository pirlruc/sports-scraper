"""HTTP routes against the migrated database."""

from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sports_api.app import create_app
from sports_api.db import make_engine, make_session_factory
from sports_api.models import EnrollmentWindow, Event, RaceDistance, RaceResult, ScrapeRun
from sports_api.schemas import (
    EnrollmentPageOut,
    EventDetailOut,
    EventPageOut,
    HealthOut,
    ResultPageOut,
)
from sports_api.settings import Settings
from sports_api.textutil import normalize_name, slug_for
from tests.callapi import call
from tests.readjson import read_model


def _client(settings: Settings) -> TestClient:
    """Client."""
    engine = make_engine(settings)
    return TestClient(create_app(settings, make_session_factory(engine)))


def _event(session: Session, name: str = "Trail Ficticio", region: str = "mainland") -> Event:
    """Event."""
    event = Event(
        name=name,
        slug=slug_for(name, 2026, "Sintra"),
        normalized_name=normalize_name(name),
        search_text=normalize_name(f"{name} Sintra"),
        event_type="trail_running",
        sub_discipline="trail",
        region=region,
        district="Lisboa",
        municipality="Sintra",
        latitude=38.8,
        longitude=-9.4,
        start_date=date(2026, 6, 14),
        edition_year=2026,
        status="upcoming",
        circuits_and_certifications=["ATRP"],
        regulamento_url="https://example.invalid/reg",
        results_url="https://example.invalid/results",
    )
    session.add(event)
    session.flush()
    distance = RaceDistance(
        event_id=event.id,
        name="Curto",
        distance_km=18,
        distance_bucket="short_trail",
        elevation_gain_m=700,
        gpx_url="https://example.invalid/a.gpx",
        spots_remaining=4,
    )
    session.add(distance)
    session.flush()
    now = datetime.now(UTC)
    session.add(
        EnrollmentWindow(
            event_id=event.id,
            race_distance_id=distance.id,
            phase_name="Regular",
            opens_at=now - timedelta(days=1),
            closes_at=now + timedelta(days=3),
            price_cents=2500,
        ),
    )
    session.add(
        RaceResult(
            event_id=event.id,
            race_distance_id=distance.id,
            athlete_name="Ana Ficticia",
            normalized_athlete_name=normalize_name("Ana Ficticia"),
            team_name="Clube Ficticio",
            normalized_team_name=normalize_name("Clube Ficticio"),
            gender="F",
            age_category="F35",
            overall_rank=1,
            finish_time_seconds=3600,
            pace_sec_per_km=200,
            status="finished",
        ),
    )
    session.add(ScrapeRun(source_id="atrp", status="success", finished_at=now))
    session.commit()
    return event


def test_public_reads_and_key(session: Session, settings: Settings) -> None:
    """Test public reads and key."""
    _event(session)
    client = _client(settings)
    health = call(client, "GET", "/api/v1/health")
    assert health.status_code == 200
    assert read_model(health, HealthOut).adapters["atrp"]
    listed = call(
        client,
        "GET",
        "/api/v1/events",
        params={"region": "mainland", "q": "ficticio", "has_gpx": True},
    )
    assert read_model(listed, EventPageOut).items[0].enrollment_status == "closing_soon"


def test_event_detail_by_slug_and_id(session: Session, settings: Settings) -> None:
    """A slug and an id return the same event, and a missing slug is 404."""
    event = _event(session)
    client = _client(settings)
    detail = call(client, "GET", f"/api/v1/events/{event.slug}")
    document = read_model(detail, EventDetailOut)
    assert document.distances is not None
    assert document.distances[0].distance_km == 18
    assert document.enrollment_windows[0].price_eur == "25.00"
    assert call(client, "GET", f"/api/v1/events/{event.id}").status_code == 200
    assert call(client, "GET", "/api/v1/events/missing").status_code == 404


def test_calendars_and_results(session: Session, settings: Settings) -> None:
    """Test calendars and results."""
    event = _event(session)
    client = _client(settings)
    assert read_model(call(client, "GET", "/api/v1/calendar/enrollments"), EnrollmentPageOut).items
    assert b"BEGIN:VCALENDAR" in call(client, "GET", "/api/v1/calendar/enrollments.ics").content
    assert b"BEGIN:VCALENDAR" in call(client, "GET", "/api/v1/calendar/events.ics").content
    results = call(
        client,
        "GET",
        f"/api/v1/events/{event.id}/results",
        params={"athlete": "Ana", "gender": "F"},
    )
    assert read_model(results, ResultPageOut).items[0].athlete_name == "Ana Ficticia"
    found = call(client, "GET", "/api/v1/results/search", params={"team_name": "Clube"})
    assert read_model(found, ResultPageOut).items
