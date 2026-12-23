"""Unit tests for rate limiting, elevation cache upsert, and health metrics."""

from datetime import UTC, date, datetime
from pathlib import Path

from callapi import call
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sports_api import ratelimit
from sports_api.app import create_app
from sports_api.config import Settings
from sports_api.db import make_engine, make_session_factory
from sports_api.elevation import profile, shared_client
from sports_api.httpclient import FetchResult
from sports_api.models import Event, ScrapeRun
from sports_api.ratelimit import allow_request, is_limited, reset_limits
from sports_api.textutil import slug_for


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
    assert shared_client(settings) is shared_client(settings)


def test_only_refused_keys_count_against_the_admin_rate_limit(
    settings: Settings, session: Session
) -> None:
    """The operator can work fast. A client that guesses keys is stopped after ten tries."""
    _ = session
    client = _client(settings)
    good = {"X-API-Key": settings.api_key}
    for _ in range(80):
        assert call(client, "GET", "/api/v1/admin/runs", headers=good).status_code == 200
    bad = {"X-API-Key": "guess"}
    codes = [call(client, "GET", "/api/v1/admin/runs", headers=bad).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    assert call(client, "GET", "/api/v1/admin/runs", headers=good).status_code == 429


def test_the_key_is_checked_before_the_body(settings: Settings, session: Session) -> None:
    """A wrong key gets 401 even when the body is not valid, so nothing is learnt without it."""
    _ = session
    client = _client(settings)
    path = "/api/v1/admin/events/merge"
    refused = call(client, "POST", path, headers={"X-API-Key": "guess"}, body={"nope": "x"})
    assert refused.status_code == 401
    good = {"X-API-Key": settings.api_key}
    assert call(client, "POST", path, headers=good, body={"nope": "x"}).status_code == 422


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


def test_is_limited_reads_without_recording() -> None:
    """Looking is not a request, and old requests leave the window."""
    reset_limits()
    for moment in (100.0, 101.0):
        assert allow_request("peek", "10.0.0.1", limit=2, window_seconds=60, now=moment)
    assert is_limited("peek", "10.0.0.1", 2, 60, now=102.0)
    assert is_limited("peek", "10.0.0.1", 2, 60, now=102.0)
    assert not is_limited("peek", "10.0.0.1", 3, 60, now=102.0)
    assert not is_limited("peek", "10.0.0.1", 2, 60, now=161.0)
    assert not is_limited("peek", "10.0.0.2", 2, 60, now=102.0)
    reset_limits()
