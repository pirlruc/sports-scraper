"""Elevation profiles are parsed and cached on the server."""

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from sports_api.elevation import profile
from sports_api.httpclient import DeniedHostError, FetchResult
from sports_api.models import Event, RaceDistance
from sports_api.models_ops import HttpCache
from sports_api.present import ApiError
from sports_api.textutil import normalize_name, slug_for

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


class _Tracks:
    """Tracks."""

    def __init__(self, path: Path, body: bytes, code: int = 200, etag: str = "v1") -> None:
        """Store."""
        self.path = path
        self.body = body
        self.code = code
        self.etag = etag
        self.seen = ""

    def cache_path(self, _target: str) -> Path:
        """Cache path."""
        return self.path

    def fetch(self, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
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
