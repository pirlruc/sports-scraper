"""Tracked writes and cursor behavior."""

import uuid
from datetime import date

from sqlalchemy.orm import Session

from sports_api.queries import decode_cursor, encode_cursor
from sports_api.schemas import JobOut, TrackedOut, TrackedPageOut, TrackedSummaryOut
from sports_api.settings import Settings
from tests.callapi import call
from tests.readjson import read_model
from tests.test_api import _client, _event


def test_tracked_writes(session: Session, settings: Settings) -> None:
    """Test tracked writes."""
    _event(session)
    client = _client(settings)
    denied = call(client, "GET", "/api/v1/tracked")
    assert denied.status_code in {401, 422}
    rejected = call(client, "GET", "/api/v1/tracked", headers={"X-API-Key": "nope"})
    assert rejected.status_code == 401
    created = call(
        client,
        "POST",
        "/api/v1/tracked",
        headers={"X-API-Key": settings.api_key},
        body={"entity_type": "athlete", "display_name": "Ana Ficticia", "aliases": ["Ana F."]},
    )
    assert created.status_code == 201
    entity_id = read_model(created, TrackedOut).id
    updated = call(
        client,
        "PATCH",
        f"/api/v1/tracked/{entity_id}",
        headers={"X-API-Key": settings.api_key},
        body={"entity_type": "athlete", "display_name": "Ana Ficticia", "aliases": []},
    )
    assert updated.status_code == 200


def test_tracked_summary_and_sync(session: Session, settings: Settings) -> None:
    """Test tracked summary and sync."""
    _event(session)
    client = _client(settings)
    created = call(
        client,
        "POST",
        "/api/v1/tracked",
        headers={"X-API-Key": settings.api_key},
        body={"entity_type": "athlete", "display_name": "Ana Ficticia", "aliases": ["Ana F."]},
    )
    entity_id = read_model(created, TrackedOut).id
    summary = call(
        client,
        "GET",
        f"/api/v1/tracked/{entity_id}/results",
        headers={"X-API-Key": settings.api_key},
    )
    parsed = read_model(summary, TrackedSummaryOut)
    assert parsed.races_completed == 1
    assert parsed.podiums == 1
    listed_tracked = call(client, "GET", "/api/v1/tracked", headers={"X-API-Key": settings.api_key})
    assert read_model(listed_tracked, TrackedPageOut).items
    job = call(
        client,
        "POST",
        "/api/v1/admin/sync",
        headers={"X-API-Key": settings.api_key},
        body={"kind": "events", "source_id": "atrp"},
    )
    assert job.status_code == 202
    assert read_model(job, JobOut).job_id


def test_cursor_and_delete(session: Session, settings: Settings) -> None:
    """Test cursor and delete."""
    event = _event(session)
    client = _client(settings)
    created = call(
        client,
        "POST",
        "/api/v1/tracked",
        headers={"X-API-Key": settings.api_key},
        body={"entity_type": "athlete", "display_name": "Ana Ficticia", "aliases": ["Ana F."]},
    )
    entity_id = read_model(created, TrackedOut).id
    deleted = call(
        client, "DELETE", f"/api/v1/tracked/{entity_id}", headers={"X-API-Key": settings.api_key}
    )
    assert deleted.status_code == 204
    gone = call(
        client,
        "PATCH",
        f"/api/v1/tracked/{uuid.uuid4()}",
        headers={"X-API-Key": settings.api_key},
        body={"entity_type": "athlete", "display_name": "Ninguem"},
    )
    assert gone.status_code == 404
    bad_cursor = call(client, "GET", "/api/v1/events", params={"cursor": "!!!"})
    assert bad_cursor.status_code == 400
    cursor = encode_cursor(date(2020, 1, 1), event.id)
    assert decode_cursor(cursor)[0] == date(2020, 1, 1)
    page = call(client, "GET", "/api/v1/events", params={"cursor": cursor, "limit": 1})
    assert page.status_code == 200
