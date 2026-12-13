"""Tracked writes and cursor behavior."""

import uuid
from datetime import date

from sqlalchemy.orm import Session

from sports_api.queries import decode_cursor, encode_cursor
from sports_api.settings import Settings
from tests.test_api import _client, _event


def test_tracked_writes(session: Session, settings: Settings) -> None:
    """Test tracked writes."""
    _event(session)
    client = _client(settings)
    denied = client.get("/api/v1/tracked")
    assert denied.status_code in {401, 422}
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


def test_tracked_summary_and_sync(session: Session, settings: Settings) -> None:
    """Test tracked summary and sync."""
    _event(session)
    client = _client(settings)
    created = client.post(
        "/api/v1/tracked",
        headers={"X-API-Key": settings.api_key},
        json={"entity_type": "athlete", "display_name": "Ana Ficticia", "aliases": ["Ana F."]},
    )
    entity_id = created.json()["id"]
    summary = client.get(
        f"/api/v1/tracked/{entity_id}/results", headers={"X-API-Key": settings.api_key}
    )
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


def test_cursor_and_delete(session: Session, settings: Settings) -> None:
    """Test cursor and delete."""
    event = _event(session)
    client = _client(settings)
    created = client.post(
        "/api/v1/tracked",
        headers={"X-API-Key": settings.api_key},
        json={"entity_type": "athlete", "display_name": "Ana Ficticia", "aliases": ["Ana F."]},
    )
    entity_id = created.json()["id"]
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
