"""Community submission workflow and admin scrape-run diagnostics."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from sports_api.models import ScrapeRun, ScrapeRunError
from sports_api.schema_health import DiscoveryRunsPageOut
from sports_api.schemas import RunsPageOut, SubmissionOut, SubmissionPageOut
from sports_api.settings import Settings
from tests.callapi import call
from tests.readjson import read_model
from tests.test_api import _client

_BASE_SUBMISSION = {
    "name": "Trail da Lagoa Azul",
    "start_date": "2026-09-20",
    "event_type": "trail",
    "region": "azores",
    "municipality": "Ponta Delgada",
    "official_url": "https://example.invalid/lagoa",
}


def test_submission_validation_rejects_bad_inputs(session: Session, settings: Settings) -> None:
    """Public submissions reject unsupported enums, bad URLs, and PII."""
    _ = session
    client = _client(settings)
    for patch in (
        {"event_type": "swim"},
        {"region": "mars"},
        {"end_date": "2026-09-19"},
        {"official_url": "javascript:alert(1)"},
        {"notes": "info@example.pt"},
        {"notes": "912345678"},
    ):
        resp = call(client, "POST", "/api/v1/submissions", body={**_BASE_SUBMISSION, **patch})
        assert resp.status_code == 400


def test_submission_approve_and_reject(session: Session, settings: Settings) -> None:
    """Admin can list, approve (with slug dedup), and reject pending submissions."""
    _ = session
    client = _client(settings)
    headers = {"X-API-Key": settings.api_key}
    sub = read_model(
        call(client, "POST", "/api/v1/submissions", body=_BASE_SUBMISSION), SubmissionOut
    )
    assert sub.status == "pending"
    listed = read_model(
        call(
            client,
            "GET",
            "/api/v1/admin/submissions",
            params={"status": "pending"},
            headers=headers,
        ),
        SubmissionPageOut,
    )
    assert len(listed.items) == 1
    approved = read_model(
        call(
            client,
            "POST",
            f"/api/v1/admin/submissions/{sub.id}/approve",
            headers=headers,
            body={"review_note": "ok"},
        ),
        SubmissionOut,
    )
    assert approved.status == "approved"
    assert approved.approved_event_id is not None
    assert (
        call(
            client, "POST", f"/api/v1/admin/submissions/{sub.id}/approve", headers=headers
        ).status_code
        == 409
    )


def test_submission_duplicate_and_reject(session: Session, settings: Settings) -> None:
    """Approving a duplicate event returns 409, and reject marks rejected."""
    _ = session
    client = _client(settings)
    headers = {"X-API-Key": settings.api_key}
    first = read_model(
        call(client, "POST", "/api/v1/submissions", body=_BASE_SUBMISSION), SubmissionOut
    )
    second = read_model(
        call(client, "POST", "/api/v1/submissions", body=_BASE_SUBMISSION), SubmissionOut
    )
    assert (
        call(
            client, "POST", f"/api/v1/admin/submissions/{first.id}/approve", headers=headers
        ).status_code
        == 200
    )
    assert (
        call(
            client, "POST", f"/api/v1/admin/submissions/{second.id}/approve", headers=headers
        ).status_code
        == 409
    )

    third = read_model(
        call(client, "POST", "/api/v1/submissions", body=_BASE_SUBMISSION), SubmissionOut
    )
    rejected = read_model(
        call(
            client,
            "POST",
            f"/api/v1/admin/submissions/{third.id}/reject",
            headers=headers,
            body={"review_note": "duplicate"},
        ),
        SubmissionOut,
    )
    assert rejected.status == "rejected"
    assert (
        call(
            client, "POST", f"/api/v1/admin/submissions/{uuid.uuid4()}/reject", headers=headers
        ).status_code
        == 404
    )


def test_admin_runs_diagnostics(session: Session, settings: Settings) -> None:
    """Admin runs lists recent scrape runs and their attached error messages."""
    client = _client(settings)
    headers = {"X-API-Key": settings.api_key}
    empty = read_model(call(client, "GET", "/api/v1/admin/runs", headers=headers), RunsPageOut)
    assert empty.items == []
    run = ScrapeRun(
        source_id="atrp",
        status="failed",
        error_summary="timeout",
        events_seen=2,
        events_new=1,
        finished_at=datetime.now(UTC),
    )
    session.add(run)
    session.flush()
    session.add(ScrapeRunError(scrape_run_id=run.id, message="HTTP 504"))
    session.commit()
    runs = read_model(call(client, "GET", "/api/v1/admin/runs", headers=headers), RunsPageOut)
    assert runs.items[0].errors == ["HTTP 504"]
    page = call(client, "GET", "/api/v1/admin/discovery-runs", headers=headers)
    assert read_model(page, DiscoveryRunsPageOut).items == []
    assert call(client, "GET", "/api/v1/admin/discovery-runs").status_code == 401
