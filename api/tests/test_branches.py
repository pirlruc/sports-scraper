"""Edges the main suites leave partial."""

import uuid

from sqlalchemy.orm import Session

from sports_api.settings import Settings
from tests.test_api import _client, _event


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
    named = client.get("/api/v1/results/search", params={"athlete_name": "Nobody"})
    assert named.json()["items"] == []
    blank = client.get("/api/v1/results/search")
    assert blank.status_code == 200
    cancelled = client.get("/api/v1/events", params={"enrollment_status": "cancelled"})
    assert cancelled.status_code == 200
