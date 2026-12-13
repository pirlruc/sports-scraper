"""HTTP routes against the migrated database."""

import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sports_api.app import create_app
from sports_api.db import make_engine, make_session_factory
from sports_api.models import EnrollmentWindow, Event, RaceDistance, RaceResult, ScrapeRun
from sports_api.queries import decode_cursor, encode_cursor
from sports_api.settings import Settings
from sports_api.textutil import normalize_name, slug_for


def _client(settings: Settings) -> TestClient:
    engine = make_engine(settings)
    return TestClient(create_app(settings, make_session_factory(engine)))


def _event(session: Session, name: str = "Trail Ficticio", region: str = "mainland") -> Event:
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
    event = _event(session)
    client = _client(settings)
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["adapters"]["atrp"]
    listed = client.get("/api/v1/events", params={"region": "mainland", "q": "ficticio", "has_gpx": True})
    assert listed.json()["items"][0]["enrollment_status"] == "closing_soon"
    detail = client.get(f"/api/v1/events/{event.slug}")
    assert detail.json()["distances"][0]["distance_km"] == 18
    assert detail.json()["enrollment_windows"][0]["price_eur"] == "25.00"
    by_id = client.get(f"/api/v1/events/{event.id}")
    assert by_id.status_code == 200
    missing = client.get("/api/v1/events/missing")
    assert missing.status_code == 404
    assert client.get("/api/v1/calendar/enrollments").json()["items"]
    assert b"BEGIN:VCALENDAR" in client.get("/api/v1/calendar/enrollments.ics").content
    assert b"BEGIN:VCALENDAR" in client.get("/api/v1/calendar/events.ics").content
    results = client.get(f"/api/v1/events/{event.id}/results", params={"athlete": "Ana", "gender": "F"})
    assert results.json()["items"][0]["athlete_name"] == "Ana Ficticia"
    found = client.get("/api/v1/results/search", params={"team_name": "Clube"})
    assert found.json()["items"]
    denied = client.get("/api/v1/tracked")
    assert denied.status_code == 422 or denied.status_code == 401
    rejected = client.get("/api/v1/tracked", headers={"X-API-Key": "nope"})
    assert rejected.status_code == 401
    created = client.post(
        "/api/v1/tracked",
        headers={"X-API-Key": settings.api_key},
        json={"entity_type": "athlete", "display_name": "Ana Ficticia", "aliases": ["Ana F."]},
    )
    assert created.status_code == 201
    entity_id = created.json()["id"]
    updated = client.patch(
        f"/api/v1/tracked/{entity_id}",
        headers={"X-API-Key": settings.api_key},
        json={"entity_type": "athlete", "display_name": "Ana Ficticia", "aliases": []},
    )
    assert updated.status_code == 200
    summary = client.get(f"/api/v1/tracked/{entity_id}/results", headers={"X-API-Key": settings.api_key})
    assert summary.json()["races_completed"] == 1
    assert summary.json()["podiums"] == 1
    listed_tracked = client.get("/api/v1/tracked", headers={"X-API-Key": settings.api_key})
    assert listed_tracked.json()["items"]
    job = client.post(
        "/api/v1/admin/sync",
        headers={"X-API-Key": settings.api_key},
        json={"kind": "events", "source_id": "atrp"},
    )
    assert job.status_code == 202
    assert job.json()["job_id"]
    deleted = client.delete(f"/api/v1/tracked/{entity_id}", headers={"X-API-Key": settings.api_key})
    assert deleted.status_code == 204
    gone = client.patch(
        f"/api/v1/tracked/{uuid.uuid4()}",
        headers={"X-API-Key": settings.api_key},
        json={"entity_type": "athlete", "display_name": "Ninguem"},
    )
    assert gone.status_code == 404
    bad_cursor = client.get("/api/v1/events", params={"cursor": "!!!"})
    assert bad_cursor.status_code == 400
    cursor = encode_cursor(date(2020, 1, 1), event.id)
    assert decode_cursor(cursor)[0] == date(2020, 1, 1)
    page = client.get("/api/v1/events", params={"cursor": cursor, "limit": 1})
    assert page.status_code == 200
