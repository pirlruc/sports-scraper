"""Worker failures and rejected documents."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from sports_api.adapters import build_registry
from sports_api.httpclient import FetchResult
from sports_api.main import __getattr__ as load_attr
from sports_api.models import SyncJob
from sports_api.pdftext import PdfRejectedError, extract_pdf_text
from sports_api.settings import Settings
from sports_api.worker import process_queue, run_once


def test_worker_edges(session: Session, settings: Settings) -> None:
    """A raising fetcher, an idle results pass, and a lock with no database URL."""
    registry = build_registry(Path("src/sports_api/islands.yml"))

    def boom(url: str) -> FetchResult:
        """Fail the download."""
        raise RuntimeError(url)

    assert process_queue(session, registry, boom, datetime.now(UTC)) == 0
    session.add(SyncJob(kind="results", source_id="atrp", status="queued"))
    session.commit()
    assert process_queue(session, registry, boom, datetime.now(UTC)) == 1
    empty = Settings(database_url="", api_key=settings.api_key, http_delay_seconds=0)
    assert run_once(session, empty, lambda url: FetchResult(url, 200, b"", "", False)) == 0


def test_bad_pdf_and_app_attribute(settings: Settings) -> None:
    """Reject a truncated PDF and load the ASGI app attribute."""
    del settings
    with pytest.raises(PdfRejectedError):
        extract_pdf_text(b"%PDF-1.4 not a real document")
    assert load_attr("app") is not None
