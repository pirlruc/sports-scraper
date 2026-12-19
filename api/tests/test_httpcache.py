"""Conditional fetches and HTTP status handling in the worker."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from sports_api.adapters import build_registry
from sports_api.httpcache import cached_fetcher
from sports_api.httpclient import FetchResult
from sports_api.models import Event, ScrapeRun, SyncJob
from sports_api.models_ops import HttpCache
from sports_api.worker import process_queue

_URL = "https://example.test/list"


@dataclass
class _Client:
    """A server that honours If-None-Match."""

    root: Path
    etag: str = "v1"
    body: bytes = b"one"
    status: int = 200
    sent: list[str] = field(default_factory=list)

    def fetch(self, url: str, etag: str = "") -> FetchResult:
        self.sent.append(etag)
        if etag and etag == self.etag:
            return FetchResult(url, 304, b"", etag, True)
        return FetchResult(url, self.status, self.body, self.etag, False)

    def cache_path(self, url: str) -> Path:
        return self.root / str(len(url))


def test_second_fetch_is_conditional_and_returns_the_stored_body(
    session: Session, tmp_path: Path
) -> None:
    client = _Client(tmp_path / "cache")
    fetch = cached_fetcher(session, client)
    assert fetch(_URL).body == b"one"
    again = fetch(_URL)
    assert (again.status_code, again.body, again.from_cache) == (200, b"one", True)
    client.etag, client.body = "v2", b"two"
    assert fetch(_URL).body == b"two"
    assert fetch(_URL).body == b"two"
    assert client.sent == ["", "v1", "v1", "v2"]


def test_lost_body_is_fetched_again_without_a_validator(session: Session, tmp_path: Path) -> None:
    client = _Client(tmp_path)
    fetch = cached_fetcher(session, client)
    fetch(_URL)
    client.cache_path(_URL).unlink()
    assert fetch(_URL).body == b"one"
    assert client.sent == ["", ""]


def test_errors_are_not_cached_and_no_etag_keeps_no_file(session: Session, tmp_path: Path) -> None:
    client = _Client(tmp_path, status=503)
    fetch = cached_fetcher(session, client)
    assert fetch(_URL).status_code == 503
    assert session.get(HttpCache, _URL) is None
    client.status, client.etag = 200, ""
    fetch(_URL)
    assert session.get(HttpCache, _URL) is not None
    assert not client.cache_path(_URL).exists()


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
