"""Server-side GPX profiles so the browser never fetches a track itself."""

import uuid
from collections.abc import Iterator
from math import inf, isfinite
from pathlib import Path
from typing import Protocol

import httpx
from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring
from sqlalchemy.orm import Session

from sports_api.boundedmap import BoundedMap
from sports_api.config import Settings
from sports_api.httpcache import CachingClient, fetch_cached
from sports_api.httpclient import (
    DeniedHostError,
    RobotsDeniedError,
    SafeClient,
    UnsafeAddressError,
)
from sports_api.models import RaceDistance
from sports_api.present import ApiError
from sports_api.queries import km_between
from sports_api.schema_bits import ElevationOut

_LIMIT = 200
# The demo race of the seed keeps a link on a name that never resolves. Its track is a file of
# the package, so the profile works with no network. Only these exact addresses are read from
# disk, and the names of the files are fixed here.
DEMO_GPX_URL = "https://example.invalid/serra.gpx"
_DEMO_TRACKS = {DEMO_GPX_URL: "serra.gpx"}
# Why a document of a race cannot be had.
FETCH_ERRORS = (
    DeniedHostError,
    UnsafeAddressError,
    RobotsDeniedError,
    httpx.HTTPError,
    OSError,
)


class _Node(Protocol):
    """The element fields the GPX reader uses."""

    tag: str
    attrib: dict[str, str]
    text: str | None

    def __iter__(self) -> Iterator["_Node"]:
        """Children."""


def _close(client: SafeClient) -> None:
    """Close a client that left the map."""
    client.close()


# One client per set of settings, so a handful. The cap keeps a test run from piling them up.
# A client has no age limit: closing it would break the request that is using it.
_CLIENTS: BoundedMap[tuple[Path, float, int], SafeClient] = BoundedMap(8, inf, on_drop=_close)


def shared_client(settings: Settings) -> SafeClient:
    """Return the one client for some settings, so the delay per site holds across requests.

    Args:
        settings: Cache directory, delay, and body cap.

    Returns:
        The shared client.
    """
    key = (settings.cache_dir, settings.http_delay_seconds, settings.body_limit_bytes)
    return _CLIENTS.get_or_create(key, lambda: SafeClient(settings))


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
    return profile(session, shared_client(settings), distance.gpx_url)


def profile(session: Session, tracks: CachingClient, url: str) -> ElevationOut:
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
        body = _demo_track(url) or _body(session, tracks, url)
        points = parse_points(body)
    except FETCH_ERRORS as exc:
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


def _demo_track(url: str) -> bytes:
    """Return the bundled track of a demo address, or nothing for any other address."""
    name = _DEMO_TRACKS.get(url)
    return Path(__file__).with_name("data").joinpath(name).read_bytes() if name else b""


def _body(session: Session, tracks: CachingClient, url: str) -> bytes:
    """Return the GPX body, from disk when the server says it is unchanged."""
    result = fetch_cached(session, tracks, url, release=True)
    if result.status_code != 200 or not result.body:
        raise httpx.HTTPError("gpx response was empty")
    session.commit()
    return result.body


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
        point = float(lat), float(lon), float(ele)
    except ValueError:
        return None
    # ``float`` also reads ``nan`` and ``inf``, which no answer can carry.
    return point if all(isfinite(value) for value in point) else None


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
