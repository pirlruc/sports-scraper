"""HTTP elevation route and cache updates."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sports_api.app import create_app
from sports_api.db import make_engine, make_session_factory
from sports_api.elevation import profile
from sports_api.httpclient import FetchResult, SafeClient
from sports_api.models_ops import HttpCache
from sports_api.present import ApiError
from sports_api.settings import Settings
from tests.callapi import call
from tests.test_elevation import _GPX, _distance, _Tracks


class _Refreshing:
    """Refreshing."""

    def __init__(self, path: Path) -> None:
        """Store."""
        self.path = path
        self.n = 0
        self.seen = ""

    def cache_path(self, _target: str) -> Path:
        """Cache path."""
        return self.path

    def fetch(self, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
        """Fetch."""
        self.n += 1
        self.seen = etag
        return FetchResult(url, 200, _GPX, f"v{self.n}", False)


def test_an_empty_body_and_a_refetch_are_handled(session: Session, tmp_path: Path) -> None:
    """An empty response fails, and a second download updates the cache row."""
    blank = _Tracks(tmp_path / "blank.gpx", b"")
    with pytest.raises(ApiError) as empty:
        profile(session, blank, "https://example.test/blank.gpx")
    assert empty.value.status_code == 502
    again = _Refreshing(tmp_path / "again.gpx")
    profile(session, again, "https://example.test/again.gpx")
    profile(session, again, "https://example.test/again.gpx")
    stored = session.get(HttpCache, "https://example.test/again.gpx")
    assert stored is not None
    assert stored.etag == "v2"


def test_the_route_fetches_through_the_safe_client(
    session: Session,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """The HTTP route samples a track without the browser fetching it."""
    distance = _distance(session, "https://example.test/route.gpx")
    path = tmp_path / "route.gpx"
    monkeypatch.setattr(SafeClient, "fetch", _fetch)
    monkeypatch.setattr(SafeClient, "cache_path", lambda _self, _url: path)
    response = call(_client(settings), "GET", f"/api/v1/distances/{distance.id}/elevation")
    assert response.status_code == 200
    assert response.json()["samples"][0] == [0.0, 10.0]


def test_missing_gpx_is_not_fetched(session: Session, settings: Settings) -> None:
    """A distance without a track URL is a not-found response."""
    distance = _distance(session, "")
    client = _client(settings)
    missing = call(client, "GET", f"/api/v1/distances/{distance.id}/elevation")
    assert missing.status_code == 404
    unknown = call(client, "GET", "/api/v1/distances/not-a-uuid/elevation")
    assert unknown.status_code == 404


def _fetch(client: SafeClient, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
    """Fetch."""
    marker = etag or "v1"
    if client is None:
        marker = "missing"
    return FetchResult(url, 200, _GPX, marker, False)


def _client(settings: Settings) -> TestClient:
    """Client."""
    engine = make_engine(settings)
    return TestClient(create_app(settings, make_session_factory(engine)))
