"""Elevation profiles are parsed and cached on the server."""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sports_api.app import create_app
from sports_api.db import make_engine, make_session_factory
from sports_api.elevation import parse_points, profile, to_samples
from sports_api.httpclient import DeniedHostError, FetchResult, SafeClient
from sports_api.models import Event, RaceDistance
from sports_api.models_ops import HttpCache
from sports_api.present import ApiError
from sports_api.settings import Settings
from sports_api.textutil import normalize_name, slug_for
from tests.callapi import call

_GPX = b"""<?xml version="1.0"?>
<gpx xmlns="http://www.topografix.com/GPX/1/1">
  <trk><trkseg>
    <trkpt lat="38.80" lon="-9.40"><ele>10</ele></trkpt>
    <trkpt lat="38.81" lon="-9.40"><ele>20</ele></trkpt>
    <trkpt lat="38.82" lon="-9.40"></trkpt>
    <trkpt lat="bad" lon="-9.40"><ele>nope</ele></trkpt>
  </trkseg></trk>
</gpx>
"""


class _Refreshing:
    """Refreshing."""

    def __init__(self, path: Path) -> None:
        """Store."""
        self.path = path
        self.n = 0

    def cache_path(self, url: str) -> Path:
        """Cache path."""
        return self.path

    def fetch(self, url: str, etag: str = "") -> FetchResult:
        """Fetch."""
        self.n += 1
        return FetchResult(url, 200, _GPX, f"v{self.n}", False)


class _Tracks:
    """Tracks."""

    def __init__(self, path: Path, body: bytes, code: int = 200, etag: str = "v1") -> None:
        """Store."""
        self.path = path
        self.body = body
        self.code = code
        self.etag = etag
        self.seen = ""

    def cache_path(self, url: str) -> Path:
        """Cache path."""
        return self.path

    def fetch(self, url: str, etag: str = "") -> FetchResult:
        """Fetch."""
        self.seen = etag
        if etag == self.etag:
            return FetchResult(url, 304, b"", self.etag, True)
        if self.code != 200:
            raise DeniedHostError(url)
        return FetchResult(url, self.code, self.body, self.etag, False)


def _distance(session: Session, url: str) -> RaceDistance:
    """Distance."""
    event = Event(
        name="Serra",
        slug=slug_for("Serra", 2026, "Sintra"),
        normalized_name=normalize_name("Serra"),
        search_text=normalize_name("Serra"),
        event_type="trail",
        sub_discipline="trail",
        region="mainland",
        district="Lisboa",
        municipality="Sintra",
        start_date=date(2026, 5, 1),
        edition_year=2026,
        status="upcoming",
    )
    session.add(event)
    session.flush()
    distance = RaceDistance(
        event_id=event.id,
        name="18 km",
        normalized_name="18 km",
        distance_km=18,
        distance_bucket="short_trail",
        gpx_url=url,
    )
    session.add(distance)
    session.commit()
    return distance


def test_a_track_is_cached_and_reused(session: Session, tmp_path: Path) -> None:
    """The second read uses the stored body when the validator matches."""
    distance = _distance(session, "https://example.test/serra.gpx")
    tracks = _Tracks(tmp_path / "serra.gpx", _GPX)
    first = profile(session, tracks, distance.gpx_url)
    assert first.samples[0] == (0.0, 10.0)
    assert first.samples[-1][1] == 20.0
    assert len(first.samples) == 2
    stored = session.get(HttpCache, distance.gpx_url)
    assert stored is not None
    assert stored.etag == "v1"
    second = profile(session, tracks, distance.gpx_url)
    assert second.samples == first.samples
    assert tracks.seen == "v1"


def test_a_denied_host_and_an_empty_track_fail(session: Session, tmp_path: Path) -> None:
    """A denied host and a track with no points are errors."""
    denied = _Tracks(tmp_path / "no.gpx", b"", code=403)
    with pytest.raises(ApiError) as blocked:
        profile(session, denied, "https://results.stopandgo.pro/x.gpx")
    assert blocked.value.status_code == 502
    empty = _Tracks(tmp_path / "empty.gpx", b"<gpx></gpx>")
    with pytest.raises(ApiError) as unreadable:
        profile(session, empty, "https://example.test/empty.gpx")
    assert unreadable.value.status_code == 422


def test_long_tracks_are_capped() -> None:
    """More than 200 points become 200 samples, keeping both ends."""
    points = [(38.8 + (index * 0.001), -9.4, float(index)) for index in range(250)]
    samples = to_samples(points)
    assert len(samples) == 200
    assert samples[0] == (0.0, 0.0)
    assert samples[-1][1] == 249.0
    assert parse_points(b"not gpx") == []


def test_an_empty_body_and_a_refetch_are_handled(session: Session, tmp_path: Path) -> None:
    """An empty response fails, and a second download updates the cache row."""
    blank = _Tracks(tmp_path / "blank.gpx", b"")
    blank.code = 200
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

    def fetch(self: SafeClient, url: str, etag: str = "") -> FetchResult:
        """Fetch."""
        return FetchResult(url, 200, _GPX, "v1", False)

    monkeypatch.setattr(SafeClient, "fetch", fetch)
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


def _client(settings: Settings) -> TestClient:
    """Client."""
    engine = make_engine(settings)
    return TestClient(create_app(settings, make_session_factory(engine)))
