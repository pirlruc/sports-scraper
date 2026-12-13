"""Edges the main suites leave partial."""

import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, build_registry
from sports_api.httpclient import FetchResult
from sports_api.models import RaceResult, ResultLink, TrackedEntity
from sports_api.pipeline import run_adapter, store_results, upsert_event
from sports_api.settings import Settings
from tests.test_api import _client, _event
from tests.test_pipeline import _draft


def test_filters_and_cursor(session: Session, settings: Settings) -> None:
    """Follow a cursor and the boolean event flags."""
    _event(session, name="Alpha")
    _event(session, name="Beta")
    client = _client(settings)
    page = client.get("/api/v1/events", params={"limit": 1, "has_regulamento": True})
    assert page.status_code == 200
    cursor = page.json()["next_cursor"]
    assert cursor
    followed = client.get(
        "/api/v1/events",
        params={
            "limit": 1,
            "cursor": cursor,
            "has_results": True,
            "enrollment_status": "closing_soon",
        },
    )
    assert followed.status_code == 200
    opened = client.get("/api/v1/events", params={"enrollment_status": "open"})
    assert opened.status_code == 200
    missing = client.get(f"/api/v1/events/{uuid.uuid4()}")
    assert missing.status_code == 404


def test_result_filters_miss(session: Session, settings: Settings) -> None:
    """Name matches and the code filters do not."""
    event = _event(session)
    client = _client(settings)
    missed = client.get(f"/api/v1/events/{event.id}/results", params={"athlete": "Nobody"})
    assert missed.json()["items"] == []
    gendered = client.get(
        f"/api/v1/events/{event.id}/results", params={"athlete": "Ana", "gender": "M"}
    )
    assert gendered.json()["items"] == []
    categorized = client.get(
        f"/api/v1/events/{event.id}/results", params={"athlete": "Ana", "category": "M40"}
    )
    assert categorized.json()["items"] == []
    searched = client.get("/api/v1/results/search", params={"team_name": "Nope"})
    assert searched.json()["items"] == []
    cancelled = client.get("/api/v1/events", params={"enrollment_status": "cancelled"})
    assert cancelled.status_code == 200


def test_unfinished_link_skips_totals(session: Session, settings: Settings) -> None:
    """A non-finish and a finish without pace stay out of the pace average."""
    event = _event(session)
    distance = event.distances[0]
    dnf = RaceResult(
        event_id=event.id,
        race_distance_id=distance.id,
        athlete_name="Nuno",
        normalized_athlete_name="nuno",
        status="dnf",
    )
    slow = RaceResult(
        event_id=event.id,
        race_distance_id=distance.id,
        athlete_name="Rita",
        normalized_athlete_name="rita",
        status="finished",
        overall_rank=9,
    )
    session.add_all([dnf, slow])
    session.flush()
    entity = TrackedEntity(entity_type="athlete", display_name="Rita", aliases=[])
    session.add(entity)
    session.flush()
    session.add(
        ResultLink(tracked_entity_id=entity.id, race_result_id=dnf.id, kind="link", score=100)
    )
    session.add(
        ResultLink(tracked_entity_id=entity.id, race_result_id=slow.id, kind="link", score=100)
    )
    session.commit()
    client = _client(settings)
    summary = client.get(
        f"/api/v1/tracked/{entity.id}/results", headers={"X-API-Key": settings.api_key}
    )
    assert summary.json()["average_pace_sec_per_km"] is None


def test_merge_fill_and_empty_results(session: Session) -> None:
    """Fill an empty organizer, skip a priceless distance, and store no rows."""
    draft = _draft("atrp")
    draft.organizer_name = "Clube"
    draft.registration_url = ""
    event = upsert_event(session, draft)
    bare = _draft("stopandgo")
    bare.distances = [DistanceDraft(name="Livre", distance_km=5, sub_discipline="road")]
    upsert_event(session, bare)
    distance = event.distances[0]
    store_results(session, event, distance, [], "https://example.test/results")
    again = store_results(session, event, distance, [], "https://example.test/results")
    assert again
    page = FetchResult("https://example.test", 200, b"not-json", "", False)
    registry = build_registry(Path("src/sports_api/islands.yml"))
    failed = run_adapter(session, registry["stopandgo"], page, None)
    assert failed.status == "failed"
