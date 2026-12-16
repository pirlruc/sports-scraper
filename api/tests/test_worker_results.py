"""Results fetches for the worker."""

from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from sports_api.adapters import build_registry
from sports_api.httpclient import FetchResult
from sports_api.models import EventSource, SyncJob
from sports_api.schedule import lisbon_slot
from sports_api.worker import process_queue
from tests.test_worker import _event, _stored


def test_results_fetch_skips_a_stable_sibling(session: Session) -> None:
    """Only the in-window event is downloaded."""
    now = datetime(2026, 6, 10, tzinfo=UTC)
    live = _stored(session, "live", now.date(), "https://example.test/live")
    _stored(session, "old", datetime(2026, 5, 1, tzinfo=UTC).date(), "https://example.test/old")
    session.add(SyncJob(kind="results", source_id="stopandgo", status="queued"))
    session.commit()
    seen: list[str] = []

    def fetch(url: str) -> FetchResult:
        """Record the URL and return one leaderboard row."""
        seen.append(url)
        body = b'{"results":[{"name":"Ana Ficticia","time":"1:40:00"}]}'
        return FetchResult(url, 200, body, "", False)

    registry = build_registry(Path("src/sports_api/islands.yml"))
    assert process_queue(session, registry, fetch, now) == 1
    assert seen == ["https://example.test/live"]
    assert live.results_checksum
    assert lisbon_slot(datetime(2026, 6, 1, 12, 0)) == lisbon_slot(
        datetime(2026, 6, 1, 12, 0, tzinfo=UTC)
    )


def test_results_fetch_errors(session: Session) -> None:
    """A failed download and a bad leaderboard do not abort the job."""
    now = datetime(2026, 6, 10, tzinfo=UTC)
    _stored(session, "boom", now.date(), "https://example.test/boom")
    bare = _stored(session, "bare", now.date(), "")
    bare.results_url = ""
    nodist = _event(now.date())
    nodist.slug = "nodist"
    nodist.results_url = "https://example.test/nodist"
    session.add(nodist)
    session.flush()
    session.add(EventSource(event_id=nodist.id, source_id="stopandgo", external_id="nodist"))
    session.add(SyncJob(kind="results", source_id="stopandgo", status="queued"))
    session.commit()
    registry = build_registry(Path("src/sports_api/islands.yml"))

    def boom(url: str) -> FetchResult:
        """Fail the download."""
        raise RuntimeError(url)

    assert process_queue(session, registry, boom, now) == 1
    session.add(SyncJob(kind="results", source_id="stopandgo", status="queued"))
    session.commit()

    def bad(url: str) -> FetchResult:
        """Return a document the parser rejects."""
        return FetchResult(url, 200, b"not-json", "", False)

    assert process_queue(session, registry, bad, now) == 1
    session.add(SyncJob(kind="results", source_id="stopandgo", status="queued"))
    session.add(SyncJob(kind="results", source_id="lap2go", status="queued"))
    skipped = _event(now.date())
    skipped.slug = "skip"
    skipped.results_url = "https://example.test/skip"
    session.add(skipped)
    session.flush()
    session.add(EventSource(event_id=skipped.id, source_id="lap2go", external_id="skip"))
    session.commit()

    def board(url: str) -> FetchResult:
        """Return one leaderboard row."""
        body = b'{"results":[{"name":"Ana Ficticia","time":"1:40:00"}]}'
        return FetchResult(url, 200, body, "", False)

    assert process_queue(session, registry, board, now) == 2
