"""The operator can list jobs, and a stuck run expires."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sports_api.app import create_app
from sports_api.db import make_engine, make_session_factory
from sports_api.models import SyncJob
from sports_api.schema_health import JobsPageOut
from sports_api.settings import Settings
from sports_api.worker import expire_orphans
from tests.callapi import call
from tests.readjson import read_model


def test_jobs_require_the_operator_key(session: Session, settings: Settings) -> None:
    """A missing key is rejected, and a valid key lists the queued job."""
    session.add(SyncJob(kind="events", source_id="atrp", status="queued"))
    session.commit()
    client = _client(settings)
    denied = call(client, "GET", "/api/v1/admin/jobs")
    assert denied.status_code == 401
    listed = call(
        client,
        "GET",
        "/api/v1/admin/jobs",
        headers={"X-API-Key": settings.api_key},
    )
    page = read_model(listed, JobsPageOut)
    assert page.items[0].kind == "events"
    assert page.items[0].status == "queued"


def test_a_job_left_running_is_closed_at_once(session: Session) -> None:
    """The caller holds the lock of the worker, so a running job has no worker."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    orphan = SyncJob(kind="events", status="running", started_at=now - timedelta(minutes=1))
    waiting = SyncJob(kind="refresh", status="queued")
    session.add_all([orphan, waiting])
    session.commit()
    assert expire_orphans(session, now) == 1
    assert (orphan.status, orphan.finished_at) == ("error", now)
    assert orphan.error.startswith("interrupted")
    assert waiting.status == "queued"


def _client(settings: Settings) -> TestClient:
    """Client."""
    engine = make_engine(settings)
    return TestClient(create_app(settings, make_session_factory(engine)))
