"""Server-side GPX profiles so the browser never fetches a track itself."""

import hashlib
import os
import tempfile
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

import httpx
from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from sports_api.httpclient import (
    DeniedHostError,
    FetchResult,
    RobotsDeniedError,
    SafeClient,
    UnsafeAddressError,
)
from sports_api.models import RaceDistance
from sports_api.models_ops import HttpCache
from sports_api.present import ApiError
from sports_api.queries import km_between
from sports_api.schema_bits import ElevationOut
from sports_api.settings import Settings

_LIMIT = 200


class _Node(Protocol):
    """The element fields the GPX reader uses."""

    tag: str
    attrib: dict[str, str]
    text: str | None

    def __iter__(self) -> Iterator["_Node"]:
        """Children."""


class _Tracks(Protocol):
    """The SafeClient methods a profile needs."""

    def fetch(self, url: str, etag: str = "") -> FetchResult:
        """Fetch."""

    def cache_path(self, url: str) -> Path:
        """Cache path."""


_CLIENTS: dict[tuple[Path, float, int], SafeClient] = {}


def _shared_client(settings: Settings) -> SafeClient:
    """Return a cached SafeClient for the given settings."""
    key = (settings.cache_dir, settings.http_delay_seconds, settings.body_limit_bytes)
    client = _CLIENTS.get(key)
    if client is None:
        client = SafeClient(settings)
        _CLIENTS[key] = client
    return client


def elevation_response(session: Session, distance_id: str, settings: Settings) -> ElevationOut:
    """Load one distance and return its sampled profile.

    Args:
        session: Open database session.
        distance_id: Distance UUID.
        settings: Cache directory and body cap.

    Returns:
        At most 200 samples.
    """
    distance = _distance(session, distance_id)
    return profile(session, _shared_client(settings), distance.gpx_url)


def profile(session: Session, tracks: _Tracks, url: str) -> ElevationOut:
    """Fetch, cache, and sample a GPX URL.

    Args:
        session: Open database session.
        tracks: Client that caps the body and checks the host.
        url: GPX URL stored on the distance.

    Returns:
        Sampled kilometres and elevations.

    Raises:
        ApiError: The track cannot be fetched or contains no points.
    """
    try:
        body = _body(session, tracks, url)
        points = parse_points(body)
    except (
        DeniedHostError,
        UnsafeAddressError,
        RobotsDeniedError,
        httpx.HTTPError,
        OSError,
    ) as exc:
        raise ApiError(502, "gpx_unavailable", "gpx could not be fetched") from exc
    if not points:
        raise ApiError(422, "gpx_unreadable", "gpx has no track")
    return ElevationOut(samples=to_samples(points))


def parse_points(body: bytes) -> list[tuple[float, float, float]]:
    """Read track points as latitude, longitude, and elevation.

    Args:
        body: GPX bytes.

    Returns:
        Points that have all three values. An unreadable document is empty.
    """
    try:
        root = fromstring(body)
    except (DefusedXmlException, SyntaxError):
        return []
    found: list[tuple[float, float, float]] = []
    for node in root.iter():
        point = _point(node)
        if point is not None:
            found.append(point)
    return found


def to_samples(points: list[tuple[float, float, float]]) -> list[tuple[float, float]]:
    """Turn track points into at most 200 kilometres-and-elevation pairs.

    Args:
        points: Latitude, longitude, and elevation.

    Returns:
        Samples beginning at kilometre 0.
    """
    walked = 0.0
    previous = points[0]
    raw = [(0.0, round(previous[2], 1))]
    for point in points[1:]:
        walked += km_between(previous[0], previous[1], point[0], point[1])
        raw.append((round(walked, 3), round(point[2], 1)))
        previous = point
    return _thin(raw)


def _distance(session: Session, distance_id: str) -> RaceDistance:
    """Distance."""
    try:
        ident = uuid.UUID(distance_id)
    except ValueError as exc:
        raise ApiError(404, "not_found", "distance was not found") from exc
    row = session.get(RaceDistance, ident)
    if row is None or not row.gpx_url:
        raise ApiError(404, "not_found", "distance has no gpx")
    return row


def _write_atomic(path: Path, data: bytes) -> None:
    """Write bytes atomically into the cache directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def _body(session: Session, tracks: _Tracks, url: str) -> bytes:
    """Body."""
    stored = session.get(HttpCache, url)
    etag = stored.etag if stored is not None else ""
    result = tracks.fetch(url, etag)
    path = tracks.cache_path(url)
    if result.status_code == 304 and path.is_file():
        return path.read_bytes()
    if result.status_code != 200 or not result.body:
        raise httpx.HTTPError("gpx response was empty")
    _write_atomic(path, result.body)
    _remember(session, url, result)
    return result.body


def _remember(session: Session, url: str, result: FetchResult) -> None:
    """Remember."""
    now = datetime.now(UTC)
    digest = hashlib.sha256(result.body).hexdigest()
    stmt = pg_insert(HttpCache).values(
        url=url,
        etag=result.etag,
        body_sha256=digest,
        fetched_at=now,
        status_code=result.status_code,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[HttpCache.url],
        set_={
            "etag": result.etag,
            "body_sha256": digest,
            "fetched_at": now,
            "status_code": result.status_code,
        },
    )
    session.execute(stmt)
    session.commit()


def _point(node: _Node) -> tuple[float, float, float] | None:
    """Point."""
    if not node.tag.endswith("trkpt"):
        return None
    lat = node.attrib.get("lat")
    lon = node.attrib.get("lon")
    ele = _ele(node)
    if lat is None or lon is None or ele is None:
        return None
    try:
        return float(lat), float(lon), float(ele)
    except ValueError:
        return None


def _ele(node: _Node) -> str | None:
    """Ele."""
    for child in list(node):
        if child.tag.endswith("ele") and child.text:
            return child.text.strip()
    return None


def _thin(samples: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Thin."""
    count = len(samples)
    if count <= _LIMIT:
        return samples
    last = count - 1
    chosen: list[int] = []
    seen: set[int] = set()
    for step in range(_LIMIT):
        index = round(step * last / (_LIMIT - 1))
        if index in seen:
            continue
        seen.add(index)
        chosen.append(index)
    return [samples[index] for index in chosen]
