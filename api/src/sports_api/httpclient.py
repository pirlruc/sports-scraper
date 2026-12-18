"""Outbound fetches that reject non-global addresses and honor robots.txt."""

import hashlib
import ipaddress
import secrets
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import httpx

from sports_api.httpclient_guard import (
    DENY_HOSTS,
    USER_AGENT,
    DeniedHostError,
    RobotsDeniedError,
    UnsafeAddressError,
    address_is_global,
    header_value,
    tdm_reserved_in_json,
    validate_target_url,
)
from sports_api.settings import Settings

__all__ = [
    "DENY_HOSTS",
    "USER_AGENT",
    "DeniedHostError",
    "FetchResult",
    "Resolver",
    "RobotsDeniedError",
    "SafeClient",
    "UnsafeAddressError",
    "address_is_global",
    "header_value",
    "resolve_global",
]

Resolver = Callable[[str], list[str]]


def resolve_global(host: str) -> list[str]:
    """Resolve a host and reject any non-global answer.

    Args:
        host: Hostname or literal IP.

    Returns:
        Global addresses for the host.

    Raises:
        UnsafeAddressError: A resolved address is not global.
    """
    literal = _literal_ip(host)
    candidates = [literal] if literal is not None else _lookup(host)
    if not candidates or any(not address_is_global(ip) for ip in candidates):
        raise UnsafeAddressError(host)
    return candidates


def _literal_ip(host: str) -> str | None:
    """Literal ip."""
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return None
    return host


def _lookup(host: str) -> list[str]:
    """Lookup."""
    found: list[str] = []
    for info in socket.getaddrinfo(host, None):
        address = str(info[4][0])
        if address not in found:
            found.append(address)
    return found


@dataclass
class FetchResult:
    """A response body and the validators used to cache it."""

    url: str
    status_code: int
    body: bytes
    etag: str
    from_cache: bool


@dataclass
class _RawResponse:
    """Buffered streamed response metadata and bytes."""

    status_code: int
    headers: httpx.Headers
    body: bytes


class SafeClient:
    """HTTP client with address checks, streaming body cap, and redirect limits."""

    def __init__(
        self,
        settings: Settings,
        transport: httpx.BaseTransport | None = None,
        resolver: Resolver | None = None,
    ) -> None:
        """Store the transport used for every request.

        Args:
            settings: Delay, cache directory, and body cap.
            transport: Optional httpx transport for tests.
            resolver: Optional host resolver for tests.
        """
        self._settings = settings
        self._resolver = resolver or resolve_global
        self._custom_transport = transport is not None
        self._client = httpx.Client(transport=transport, follow_redirects=False, timeout=20)
        self._last_fetch: dict[str, float] = {}
        self._robots: dict[str, RobotFileParser | None] = {}
        self._tdm: dict[str, bool] = {}

    def close(self) -> None:
        """Close the underlying connection pool."""
        self._client.close()

    def fetch(self, url: str, etag: str = "") -> FetchResult:
        """Fetch a URL after the address, GDPR, TDM, and robots checks.

        Args:
            url: Absolute http or https URL.
            etag: Prior validator. A 304 returns no new body.

        Returns:
            The response, or an empty body when the validator matched.

        Raises:
            UnsafeAddressError: Scheme is invalid or DNS did not return a global address.
            DeniedHostError: Host is on the deny list.
            RobotsDeniedError: Path is disallowed by robots.txt, TDM, or GDPR rules.
        """
        pinned_ip = self._guard(url)
        self._delay(url)
        headers = {"If-None-Match": etag} if etag else {}
        response = self._send(url, headers, pinned_ip)
        return self._follow(url, response, 0)

    def _guard(self, url: str) -> str:
        """Guard."""
        _, host, origin = validate_target_url(url)
        addresses = self._resolver(host)
        if not addresses or any(not address_is_global(ip) for ip in addresses):
            raise UnsafeAddressError(host or url)
        pinned_ip = addresses[0]
        if not self._allowed(url, origin, pinned_ip):
            raise RobotsDeniedError(url)
        return pinned_ip

    def _allowed(self, url: str, origin: str, pinned_ip: str) -> bool:
        """Allowed."""
        if origin not in self._robots:
            self._robots[origin] = self._load_robots(origin, pinned_ip)
        parser = self._robots[origin]
        if parser is not None and not parser.can_fetch("sports-scraper", url):
            return False
        return not self._tdm_blocked(origin, pinned_ip)

    def _load_robots(self, origin: str, pinned_ip: str) -> RobotFileParser | None:
        """Load robots."""
        parser = RobotFileParser()
        try:
            validate_target_url(f"{origin}/robots.txt")
            response = self._send(f"{origin}/robots.txt", {}, pinned_ip)
        except (httpx.HTTPError, UnsafeAddressError, DeniedHostError, RobotsDeniedError):
            return None
        if response.status_code >= 400:
            return None
        parser.parse(response.body.decode("utf-8", errors="replace").splitlines())
        return parser

    def _tdm_blocked(self, origin: str, pinned_ip: str) -> bool:
        """Tdm blocked."""
        if origin in self._tdm:
            return self._tdm[origin]
        blocked = False
        try:
            response = self._send(f"{origin}/.well-known/tdmrep.json", {}, pinned_ip)
            if response.status_code == 200:
                blocked = tdm_reserved_in_json(response.body)
        except (httpx.HTTPError, UnsafeAddressError, DeniedHostError, RobotsDeniedError):
            blocked = False
        self._tdm[origin] = blocked
        return blocked

    def _delay(self, url: str) -> None:
        """Delay."""
        base_wait = self._settings.http_delay_seconds
        if base_wait <= 0:
            return
        host = urlparse(url).netloc
        wait = base_wait + secrets.SystemRandom().uniform(0.0, 2.0)
        previous = self._last_fetch.get(host, 0.0)
        remaining = wait - (time.monotonic() - previous)
        if remaining > 0:
            time.sleep(remaining)
        self._last_fetch[host] = time.monotonic()

    def _send(
        self,
        url: str,
        headers: dict[str, str],
        pinned_ip: str | None = None,
    ) -> _RawResponse:
        """Send."""
        req_headers = {"User-Agent": USER_AGENT, **headers}
        req_url, req_headers, extensions = self._prepare_request(url, req_headers, pinned_ip)
        with self._client.stream(
            "GET", req_url, headers=req_headers, extensions=extensions
        ) as resp:
            if header_value(resp.headers, "tdm-reservation").strip() == "1":
                raise RobotsDeniedError(url)
            body = _read_stream_capped(resp, self._settings.body_limit_bytes)
            return _RawResponse(resp.status_code, resp.headers, body)

    def _prepare_request(
        self,
        url: str,
        headers: dict[str, str],
        pinned_ip: str | None,
    ) -> tuple[str, dict[str, str], dict[str, object] | None]:
        """Prepare request with IP pinning for live connections."""
        if self._custom_transport or not pinned_ip:
            return url, headers, None
        parsed = urlparse(url)
        host = parsed.hostname or ""
        ip_host = (
            f"[{pinned_ip}]"
            if isinstance(ipaddress.ip_address(pinned_ip), ipaddress.IPv6Address)
            else pinned_ip
        )
        netloc = f"{ip_host}:{parsed.port}" if parsed.port else ip_host
        pinned_url = urlunparse(parsed._replace(netloc=netloc))
        pinned_headers = {**headers, "Host": parsed.netloc}
        extensions: dict[str, object] | None = (
            {"sni_hostname": host} if parsed.scheme == "https" else None
        )
        return pinned_url, pinned_headers, extensions

    def _follow(self, url: str, response: _RawResponse, hops: int) -> FetchResult:
        """Follow."""
        if response.status_code in {301, 302, 303, 307, 308} and hops < 3:
            target = header_value(response.headers, "location")
            if not target:
                return _result(url, response, False)
            nxt = str(httpx.URL(url).join(target))
            pinned_ip = self._guard(nxt)
            if httpx.URL(nxt).host != httpx.URL(url).host:
                return _result(nxt, self._send(nxt, {}, pinned_ip), False)
            return self._follow(nxt, self._send(nxt, {}, pinned_ip), hops + 1)
        return _result(url, response, response.status_code == 304)

    def cache_path(self, url: str) -> Path:
        """Return the on-disk body path for a URL.

        Args:
            url: Request URL.

        Returns:
            A path under the cache directory.
        """
        digest = hashlib.sha256(url.encode()).hexdigest()
        return self._settings.cache_dir / digest


def _read_stream_capped(response: httpx.Response, limit: int) -> bytes:
    """Stream response chunks and abort immediately if the cap is exceeded."""
    chunks: list[bytes] = []
    total = 0
    for chunk in response.iter_bytes():
        total += len(chunk)
        if total > limit:
            raise httpx.HTTPError("response body exceeds the cap")
        chunks.append(chunk)
    return b"".join(chunks)


def _result(url: str, response: _RawResponse, from_cache: bool) -> FetchResult:
    """Result."""
    body = b"" if from_cache else response.body
    return FetchResult(
        url=url,
        status_code=response.status_code,
        body=body,
        etag=header_value(response.headers, "etag"),
        from_cache=from_cache,
    )
