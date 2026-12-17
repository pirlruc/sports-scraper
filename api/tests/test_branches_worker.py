"""Worker failures and rejected documents."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from sports_api.adapters import build_registry
from sports_api.httpclient import FetchResult
from sports_api.main import __getattr__ as load_attr
from sports_api.models import Event, ScrapeRun, SyncJob
from sports_api.pdftext import PdfRejectedError, extract_pdf_text
from sports_api.settings import Settings
from sports_api.worker import process_queue, run_once
from tests.callapi import call
from tests.test_api import _client


def test_odd_distance_and_failed_run(session: Session, settings: Settings) -> None:
    """A non-object distance and a failed scrape stay out of the health map."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    body = b'{"events":[{"id":"9","name":"N","date":"2026-04-01","distances":[1]}]}'
    page = FetchResult("https://example.test", 200, body, "", False)
    with pytest.raises(Exception, match="stopandgo"):
        registry["stopandgo"].discover(page)
    session.add(ScrapeRun(source_id="atrp", status="failed"))
    session.commit()
    assert call(_client(settings), "GET", "/api/v1/health").status_code == 200


def test_worker_edges(session: Session, settings: Settings) -> None:
    """A raising fetcher, an idle results pass, and a lock with no database URL."""
    registry = build_registry(Path("src/sports_api/islands.yml"))

    def boom(url: str) -> FetchResult:
        """Fail the download."""
        raise RuntimeError(url)

    assert process_queue(session, registry, boom, datetime.now(UTC)) == 0
    session.add(SyncJob(kind="events", source_id="atrp", status="queued"))
    session.commit()
    assert process_queue(session, registry, boom, datetime.now(UTC)) == 1
    empty = Settings(database_url="", api_key=settings.api_key, http_delay_seconds=0)
    assert run_once(session, empty, lambda url: FetchResult(url, 200, b"", "", False)) == 0


def test_stable_results_skip_the_fetch(session: Session) -> None:
    """A results job does not fetch once every event checksum is a day old."""
    session.add(
        Event(
            name="Estavel",
            slug="estavel",
            normalized_name="estavel",
            event_type="road",
            sub_discipline="road",
            region="mainland",
            start_date=datetime.now(UTC).date(),
            edition_year=2026,
            results_checksum="abc",
            results_stable_at=datetime.now(UTC),
        ),
    )
    session.add(SyncJob(kind="results", source_id="atrp", status="queued"))
    session.commit()
    registry = build_registry(Path("src/sports_api/islands.yml"))
    calls = {"n": 0}

    def boom(url: str) -> FetchResult:
        """Count downloads. A stable calendar must not fetch."""
        calls["n"] += 1
        raise RuntimeError(url)

    later = datetime.now(UTC) + timedelta(hours=25)
    assert process_queue(session, registry, boom, later) == 1
    assert calls["n"] == 0


def test_bad_pdf_and_app_attribute(settings: Settings) -> None:
    """Reject a truncated PDF and load the ASGI app attribute."""
    _ = settings.api_key
    with pytest.raises(PdfRejectedError):
        extract_pdf_text(b"%PDF-1.4 not a real document")
    assert load_attr("app") is not None
