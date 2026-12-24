"""Outbound fetches that reject non-global addresses and honor robots.txt."""

import hashlib
import ipaddress
import secrets
import socket
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from math import inf
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import httpx

from sports_api.boundedmap import BoundedMap
from sports_api.config import Settings
from sports_api.httpclient_guard import (
    DENY_HOSTS,
    USER_AGENT,
    DeniedHostError,
    DownloadDeadlineError,
    HttpStatusError,
    RobotsDeniedError,
    UnsafeAddressError,
    address_is_global,
    header_value,
    host_is_denied,
    host_needs_opt_in,
    tdm_reserved_in_html,
    validate_target_url,
)
from sports_api.httpclient_robots import PolicyReply, SitePolicy

__all__ = [
    "DENY_HOSTS",
    "USER_AGENT",
    "DeniedHostError",
    "DownloadDeadlineError",
    "FetchResult",
    "HttpStatusError",
    "Resolver",
    "RobotsDeniedError",
    "SafeClient",
    "UnsafeAddressError",
    "address_is_global",
    "download_deadline",
    "header_value",
    "host_is_denied",
    "resolve_global",
]

Resolver = Callable[[str], list[str]]

# The delay per site is remembered for the hosts of the last hour, at most this many.
_HOSTS_KEPT = 2048
_HOST_MEMORY_SECONDS = 3600.0
# A redirect chain is followed this far, and each hop is checked like a first request.
_MAX_HOPS = 5
_REDIRECTS = frozenset({301, 302, 303, 307, 308})
# httpx limits the wait for each read. This limits the whole body.
_BODY_SECONDS = 60.0
_body_clock = time.monotonic
# httpx waits this long for a connection and for each read.
_WAIT_SECONDS = 20.0
_GIVE_UP_AT: ContextVar[float] = ContextVar("give_up_at", default=inf)


@contextmanager
def download_deadline(seconds: float) -> Iterator[None]:
    """Bound every download of the block together: redirects, policy files, and waits.

    Args:
        seconds: Time from now. It holds for the current thread only.

    Yields:
        Nothing. A download past the deadline raises ``DownloadDeadlineError``.
    """
    token = _GIVE_UP_AT.set(time.monotonic() + seconds)
    try:
        yield
    finally:
        _GIVE_UP_AT.reset(token)


def _time_left(url: str, needed: float = 0.0) -> float:
    """Return the seconds left, or raise when they are not more than what is needed."""
    left = _GIVE_UP_AT.get() - time.monotonic()
    if left <= needed:
        raise DownloadDeadlineError(f"no time left for {url}")
    return left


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
    last_modified: str = ""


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
        # trust_env=False: a proxy named in the environment would see every request.
        self._client = httpx.Client(
            transport=transport, follow_redirects=False, timeout=_WAIT_SECONDS, trust_env=False
        )
        self._last_fetch: BoundedMap[str, float] = BoundedMap(_HOSTS_KEPT, _HOST_MEMORY_SECONDS)
        self._policy = SitePolicy(self._send_policy)

    def close(self) -> None:
        """Close the underlying connection pool."""
        self._client.close()

    def fetch(self, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
        """Fetch a URL after the address, GDPR, TDM, and robots checks.

        Args:
            url: Absolute http or https URL.
            etag: Prior validator. A 304 returns no new body.
            last_modified: Prior date of the body, as the server sent it.

        Returns:
            The response, or an empty body when the validator matched.

        Raises:
            UnsafeAddressError: Scheme is invalid or DNS did not return a global address.
            DeniedHostError: Host is on the deny list, or needs an opt-in.
            RobotsDeniedError: Path is disallowed by robots.txt, TDM, or GDPR rules.
        """
        validators = {"If-None-Match": etag, "If-Modified-Since": last_modified}
        headers = {name: value for name, value in validators.items() if value}
        try:
            pinned_ip = self._guard(url)
            self._delay(url)
            return self._follow(url, self._send(url, headers, pinned_ip))
        except (httpx.InvalidURL, UnicodeError) as exc:
            # A redirect can lead to an address that is none, and a host name can be too long.
            raise UnsafeAddressError(f"unsafe address: {url}") from exc

    def _guard(self, url: str) -> str:
        """Check the host, its address, and the crawl policy. Return the pinned address."""
        host, origin = self._checked_target(url)
        pinned_ip = self._pin(host)
        if not self._policy.allows(url, origin):
            raise RobotsDeniedError(f"refused by robots.txt or tdmrep.json: {url}")
        return pinned_ip

    def _checked_target(self, url: str) -> tuple[str, str]:
        """Return the host and origin, unless the deny list or the opt-in refuses them."""
        _, host, origin = validate_target_url(url)
        if not self._settings.scraper_private_noncommercial and host_needs_opt_in(host):
            raise DeniedHostError(f"{host} needs SCRAPER_PRIVATE_NONCOMMERCIAL")
        return host, origin

    def _pin(self, host: str) -> str:
        """Resolve a host and return its first address when all are global."""
        addresses = self._resolver(host)
        if not addresses or any(not address_is_global(ip) for ip in addresses):
            raise UnsafeAddressError(host)
        return addresses[0]

    def _send_policy(self, url: str) -> PolicyReply:
        """Fetch a policy file with the address check but no policy check."""
        host, _ = self._checked_target(url)
        reply = self._send(url, {}, self._pin(host))
        return PolicyReply(reply.status_code, header_value(reply.headers, "location"), reply.body)

    def _delay(self, url: str) -> None:
        """Delay."""
        base_wait = self._settings.http_delay_seconds
        if base_wait <= 0:
            return
        parsed = urlparse(url)
        host = parsed.netloc
        asked = self._policy.crawl_delay(f"{parsed.scheme}://{host}")
        wait = max(base_wait, asked) + secrets.SystemRandom().uniform(0.0, 2.0)
        previous = self._last_fetch.get(host) or 0.0
        remaining = wait - (time.monotonic() - previous)
        if remaining > 0:
            _time_left(url, remaining)
            time.sleep(remaining)
        self._last_fetch.put(host, time.monotonic())

    def _send(
        self,
        url: str,
        headers: dict[str, str],
        pinned_ip: str | None = None,
    ) -> _RawResponse:
        """Send, and tell a site that is slow from a caller that has no time left."""
        timeout = min(_WAIT_SECONDS, _time_left(url))
        try:
            return self._exchange(url, headers, pinned_ip, timeout)
        except httpx.TimeoutException:
            _time_left(url)
            raise

    def _exchange(
        self, url: str, headers: dict[str, str], pinned_ip: str | None, timeout: float
    ) -> _RawResponse:
        """Send one request and read its answer."""
        req_headers = {"User-Agent": USER_AGENT, **headers}
        req_url, req_headers, extensions = self._prepare_request(url, req_headers, pinned_ip)
        with self._client.stream(
            "GET", req_url, headers=req_headers, extensions=extensions, timeout=timeout
        ) as resp:
            if header_value(resp.headers, "tdm-reservation").strip() == "1":
                raise RobotsDeniedError(f"refused by a TDM reservation: {url}")
            body = _read_stream_capped(resp, self._settings.body_limit_bytes)
            if tdm_reserved_in_html(body):
                raise RobotsDeniedError(f"refused by a TDM reservation: {url}")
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

    def _follow(self, url: str, response: _RawResponse) -> FetchResult:
        """Follow a redirect chain. Each hop is a new request, whatever its host.

        A hop goes through the same checks as the first request: the deny list, the address,
        robots.txt, and the delay of its site. After ``_MAX_HOPS`` the last answer is returned.
        """
        hops = 0
        while response.status_code in _REDIRECTS and hops < _MAX_HOPS:
            target = header_value(response.headers, "location")
            if not target:
                break
            url = str(httpx.URL(url).join(target))
            pinned_ip = self._guard(url)
            self._delay(url)
            response = self._send(url, {}, pinned_ip)
            hops += 1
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
    """Read the body. Abort when it is larger than the cap or takes too long."""
    give_up_at = _body_clock() + _BODY_SECONDS
    chunks: list[bytes] = []
    total = 0
    for chunk in response.iter_bytes():
        total += len(chunk)
        if total > limit:
            raise httpx.HTTPError("response body exceeds the cap")
        if _body_clock() > give_up_at:
            raise httpx.HTTPError("response body takes too long")
        _time_left(str(response.url))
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
        last_modified=header_value(response.headers, "last-modified"),
    )
