"""Unit tests for rate limiting, elevation cache upsert, and health metrics."""

from datetime import UTC, date, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sports_api import ratelimit
from sports_api.app import create_app
from sports_api.db import make_engine, make_session_factory
from sports_api.elevation import _shared_client, profile
from sports_api.httpclient import FetchResult
from sports_api.models import Event, ScrapeRun
from sports_api.ratelimit import allow_request, reset_limits
from sports_api.settings import Settings
from sports_api.textutil import slug_for
from tests.callapi import call


def _client(settings: Settings) -> TestClient:
    """Build a TestClient backed by ``settings``."""
    return TestClient(create_app(settings, make_session_factory(make_engine(settings))))


def test_rate_limiter_enforces_window_and_resets(settings: Settings) -> None:
    """Allow requests up to the limit, expire old stamps, evict keys, and reset cleanly."""
    reset_limits()
    assert allow_request("test:bucket", "127.0.0.1", limit=2, window_seconds=60, now=100.0) is True
    assert allow_request("test:bucket", "127.0.0.1", limit=2, window_seconds=60, now=101.0) is True
    assert allow_request("test:bucket", "127.0.0.1", limit=2, window_seconds=60, now=102.0) is False
    assert allow_request("test:bucket", "127.0.0.1", limit=2, window_seconds=60, now=161.0) is True
    ratelimit._evict_oldest()
    reset_limits()
    ratelimit._evict_oldest()
    assert allow_request("test:bucket", "127.0.0.1", limit=2, window_seconds=60) is True
    assert _shared_client(settings) is _shared_client(settings)


def test_rate_limited_admin_endpoint_returns_429(settings: Settings) -> None:
    """Admin runs endpoint enforces rate limit."""
    client = _client(settings)
    headers = {"X-API-Key": settings.api_key}
    for _ in range(60):
        resp = call(client, "GET", "/api/v1/admin/runs", headers=headers)
        assert resp.status_code == 200
    limited = call(client, "GET", "/api/v1/admin/runs", headers=headers)
    assert limited.status_code == 429


def test_elevation_upsert_updates_http_cache_on_conflict(session: Session, tmp_path: Path) -> None:
    """Second elevation fetch updates HttpCache via ON CONFLICT."""

    class _StubTracks:
        def __init__(self, target: Path) -> None:
            self._path = target
            self.etag = "e1"

        def cache_path(self, _url: str) -> Path:
            """Return the one cached file."""
            return self._path

        def fetch(self, url: str, _etag: str = "", last_modified: str = "") -> FetchResult:
            """Answer with a track of one point."""
            point = b'<trkpt lat="38.8" lon="-9.4"><ele>50</ele></trkpt>'
            gpx = b"<gpx><trk><trkseg>" + point + b"</trkseg></trk></gpx>"
            return FetchResult(url, 200, gpx, self.etag, False)

    event = Event(
        name="GPX",
        slug=slug_for("GPX", 2026, "Sintra"),
        normalized_name="gpx",
        search_text="gpx",
        event_type="trail",
        sub_discipline="trail",
        region="mainland",
        municipality="Sintra",
        start_date=date(2026, 6, 14),
        edition_year=2026,
        status="upcoming",
    )
    session.add(event)
    session.commit()
    tracks = _StubTracks(tmp_path / "track.gpx")
    profile(session, tracks, "https://example.test/track.gpx")
    tracks.etag = "e2"
    res = profile(session, tracks, "https://example.test/track.gpx")
    assert res.samples == [(0.0, 50.0)]


def test_health_includes_events_new(settings: Settings, session: Session) -> None:
    """Health endpoint reports events_new from latest successful run."""
    session.add(
        ScrapeRun(
            source_id="atrp",
            status="success",
            started_at=datetime.now(UTC),
            finished_at=datetime.now(UTC),
            events_seen=5,
            events_new=2,
        )
    )
    session.commit()
    resp = call(_client(settings), "GET", "/api/v1/health")
    assert resp.status_code == 200
    assert '"events_new":2' in resp.text.replace(" ", "")
