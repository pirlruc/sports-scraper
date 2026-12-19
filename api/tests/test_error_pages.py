"""HTTP error pages in the worker."""

from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from sports_api.adapters import build_registry
from sports_api.httpclient import FetchResult
from sports_api.models import Event, ScrapeRun, SyncJob
from sports_api.worker import process_queue


def test_error_page_is_a_failed_run_and_is_never_parsed(session: Session) -> None:
    """A 403 whose body looks like a calendar stores nothing."""
    body = (
        b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:1\nSUMMARY:Falsa\nDTSTART:20260615\n"
        b"END:VEVENT\nEND:VCALENDAR"
    )
    session.add(SyncJob(kind="events", status="queued", source_id="atrp"))
    session.commit()
    registry = build_registry(Path("src/sports_api/islands.yml"))
    process_queue(
        session,
        registry,
        lambda url: FetchResult(url, 403, body, "", False),
        datetime(2026, 6, 1, tzinfo=UTC),
    )
    assert session.query(Event).count() == 0
    run = session.query(ScrapeRun).one()
    assert run.status == "failed"
    assert "HTTP 403" in run.error_summary
