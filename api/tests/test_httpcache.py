"""Conditional fetches through the stored HTTP cache."""

from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.orm import Session

from sports_api.httpcache import cached_fetcher
from sports_api.httpclient import FetchResult
from sports_api.models_ops import HttpCache

_URL = "https://example.test/list"


@dataclass
class _Client:
    """A server that honours both validators."""

    root: Path
    etag: str = "v1"
    body: bytes = b"one"
    status: int = 200
    changed: str = ""
    sent: list[str] = field(default_factory=list)

    def fetch(self, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
        """Return 304 when the validator still matches."""
        self.sent.append(etag or last_modified)
        if (etag and etag == self.etag) or (last_modified and last_modified == self.changed):
            return FetchResult(url, 304, b"", etag, True)
        return FetchResult(url, self.status, self.body, self.etag, False, self.changed)

    def cache_path(self, url: str) -> Path:
        """Return one file per URL length."""
        return self.root / str(len(url))


def test_second_fetch_is_conditional_and_returns_the_stored_body(
    session: Session, tmp_path: Path
) -> None:
    """The stored body answers a 304."""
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
    """A missing file drops the validator."""
    client = _Client(tmp_path)
    fetch = cached_fetcher(session, client)
    fetch(_URL)
    client.cache_path(_URL).unlink()
    assert fetch(_URL).body == b"one"
    assert client.sent == ["", ""]


def test_errors_are_not_cached_and_no_validator_keeps_no_file(
    session: Session, tmp_path: Path
) -> None:
    """An error leaves no row, and no validator leaves no file."""
    client = _Client(tmp_path, status=503)
    fetch = cached_fetcher(session, client)
    assert fetch(_URL).status_code == 503
    assert session.get(HttpCache, _URL) is None
    client.status, client.etag = 200, ""
    fetch(_URL)
    assert session.get(HttpCache, _URL) is not None
    assert not client.cache_path(_URL).exists()
