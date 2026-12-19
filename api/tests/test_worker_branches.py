"""Unit tests for worker source refresh and non-event job branches."""

from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from sports_api.adapters import EventDraft
from sports_api.crawl import _refresh_one_source
from sports_api.httpclient import FetchResult
from sports_api.models import EventSource
from sports_api.models_ops import SyncJob
from sports_api.pipeline import upsert_event
from sports_api.worker import _execute_job
from tests.test_pipeline import _draft


def test_refresh_one_source_and_non_event_job_branches(session: Session) -> None:
    """_refresh_one_source skips disabled and denied sources, raises on errors, and non-event jobs no-op."""
    ev = upsert_event(session, _draft("atrp"))
    session.commit()

    def _ok(url: str, _etag: str = "") -> FetchResult:
        return FetchResult(url, 200, b"x", "", False)

    def _fail(_url: str, _etag: str = "") -> FetchResult:
        raise RuntimeError("net")

    class _EmptyAdapter:
        source_id = "atrp"

        def discover(self, _page: FetchResult) -> list[EventDraft]:
            """Find nothing."""
            return []

    class _OneAdapter:
        source_id = "atrp"

        def discover(self, _page: FetchResult) -> list[EventDraft]:
            """Find one race."""
            return [_draft("atrp")]

    src_denied = EventSource(
        event_id=ev.id, source_id="atrp", source_url="https://racefinder.pt/x", external_id="1"
    )
    src_ok = EventSource(
        event_id=ev.id, source_id="atrp", source_url="https://example.test/x", external_id="2"
    )
    _refresh_one_source(session, src_ok, {}, _ok)
    _refresh_one_source(session, src_denied, {"atrp": _EmptyAdapter()}, _ok)
    with pytest.raises(RuntimeError, match="net"):
        _refresh_one_source(session, src_ok, {"atrp": _EmptyAdapter()}, _fail)
    _refresh_one_source(session, src_ok, {"atrp": _EmptyAdapter()}, _ok)
    _refresh_one_source(session, src_ok, {"atrp": _OneAdapter()}, _ok)

    noop_job = SyncJob(source_id="atrp", kind="other", status="queued")
    session.add(noop_job)
    session.commit()
    _execute_job(session, noop_job, {}, _ok, datetime.now(UTC))
    assert noop_job.status == "done"
