"""Admin sync writes and cursor behavior."""

from datetime import date

import pytest
from sqlalchemy.orm import Session

from sports_api.models import SyncJob
from sports_api.queries import decode_cursor, encode_cursor
from sports_api.schemas import JobOut
from sports_api.settings import Settings
from tests.callapi import call
from tests.readjson import read_model
from tests.test_api import _client, _event


def test_admin_sync_auth_and_queue(session: Session, settings: Settings) -> None:
    """Admin sync requires the operator key and queues a job."""
    _event(session)
    client = _client(settings)
    denied = call(
        client, "POST", "/api/v1/admin/sync", body={"kind": "events", "source_id": "atrp"}
    )
    assert denied.status_code in {401, 422}
    rejected = call(
        client,
        "POST",
        "/api/v1/admin/sync",
        headers={"X-API-Key": "nope"},
        body={"kind": "events", "source_id": "atrp"},
    )
    assert rejected.status_code == 401
    job = call(
        client,
        "POST",
        "/api/v1/admin/sync",
        headers={"X-API-Key": settings.api_key},
        body={"kind": "events", "source_id": "atrp"},
    )
    assert job.status_code == 202
    assert read_model(job, JobOut).job_id


@pytest.mark.parametrize(
    ("kind", "source", "code"),
    [
        ("results", "", "bad_kind"),
        ("source", "", "unknown_source"),
        ("full", "nowhere", "unknown_source"),
    ],
)
def test_a_job_that_cannot_run_is_refused(
    session: Session, settings: Settings, kind: str, source: str, code: str
) -> None:
    """A job is queued only when the worker has something to do with it."""
    answer = call(
        _client(settings),
        "POST",
        "/api/v1/admin/sync",
        headers={"X-API-Key": settings.api_key},
        body={"kind": kind, "source_id": source},
    )
    assert answer.status_code == 400
    assert code in answer.text
    assert session.query(SyncJob).count() == 0


def test_cursor_pagination(session: Session, settings: Settings) -> None:
    """Bad cursors fail 400 and encoded cursors page cleanly."""
    event = _event(session)
    client = _client(settings)
    bad_cursor = call(client, "GET", "/api/v1/events", params={"cursor": "!!!"})
    assert bad_cursor.status_code == 400
    cursor = encode_cursor(date(2020, 1, 1), event.id)
    assert decode_cursor(cursor)[0] == date(2020, 1, 1)
    page = call(client, "GET", "/api/v1/events", params={"cursor": cursor, "limit": 1})
    assert page.status_code == 200
