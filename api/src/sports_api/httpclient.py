"""Outbound fetches that reject non-global addresses and honor robots.txt."""

import hashlib
import ipaddress
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from sports_api.settings import Settings

Resolver = Callable[[str], list[str]]


class UnsafeAddressError(Exception):
    """The resolved address is not a global unicast address."""


class RobotsDeniedError(Exception):
    """robots.txt disallows the URL."""


class DeniedHostError(Exception):
    """The host is on the results deny list."""


# Result pages are never requested. Event pages on other hosts stay allowed.
DENY_HOSTS = frozenset({"results.stopandgo.pro", "resultados.stopandgo.pro"})


@dataclass
class FetchResult:
    """A response body and the validators used to cache it."""

    url: str
    status_code: int
    body: bytes
    etag: str
    from_cache: bool


def address_is_global(ip: str) -> bool:
    """Return whether an address may be contacted.

    Args:
        ip: A literal IP address.

    Returns:
        True when the address is global unicast.
    """
    parsed = ipaddress.ip_address(ip)
    if _blocked(parsed):
        return False
    return parsed.is_global


def _blocked(parsed: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Blocked."""
    return bool(
        parsed.is_private
        or parsed.is_loopback
        or parsed.is_link_local
        or parsed.is_multicast
        or parsed.is_reserved
        or parsed.is_unspecified
    )


def header_value(headers: httpx.Headers, name: str) -> str:
    """Return one header, or an empty string when it is absent.

    Args:
        headers: Response or request headers.
        name: Header name. Matching is case-insensitive.

    Returns:
        The header value.
    """
    try:
        return headers[name]
    except KeyError:
        return ""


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


class SafeClient:
    """HTTP client with address checks, a body cap, and a short redirect chain."""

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
        self._client = httpx.Client(transport=transport, follow_redirects=False, timeout=20)
        self._last_fetch: dict[str, float] = {}
        self._robots: dict[str, RobotFileParser] = {}

    def close(self) -> None:
        """Close the underlying connection pool."""
        self._client.close()

    def fetch(self, url: str, etag: str = "") -> FetchResult:
        """Fetch a URL after the address and robots checks.

        Args:
            url: Absolute http or https URL.
            etag: Prior validator. A 304 returns no new body.

        Returns:
            The response, or an empty body when the validator matched.

        Raises:
            UnsafeAddressError: DNS did not return a global address.
            RobotsDeniedError: The path is disallowed.
        """
        self._guard(url)
        self._delay(url)
        headers = {"If-None-Match": etag} if etag else {}
        response = self._send(url, headers)
        return self._follow(url, response, 0)

    def _guard(self, url: str) -> None:
        """Guard."""
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        if host in DENY_HOSTS:
            raise DeniedHostError(host)
        addresses = self._resolver(host)
        if not addresses or any(not address_is_global(ip) for ip in addresses):
            raise UnsafeAddressError(host or url)
        if not self._allowed(url):
            raise RobotsDeniedError(url)

    def _allowed(self, url: str) -> bool:
        """Allowed."""
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        parser = self._robots.get(origin)
        if parser is None:
            loaded = self._load_robots(origin)
            if loaded is None:
                return True
            self._robots[origin] = loaded
            parser = loaded
        return bool(parser.can_fetch("sports-scraper", url))

    def _load_robots(self, origin: str) -> RobotFileParser | None:
        """Load robots."""
        parser = RobotFileParser()
        try:
            self._resolver(urlparse(origin).hostname or "")
            response = self._send(f"{origin}/robots.txt", {})
        except (httpx.HTTPError, UnsafeAddressError):
            return None
        if response.status_code >= 400:
            return None
        parser.parse(response.text.splitlines())
        return parser

    def _delay(self, url: str) -> None:
        """Delay."""
        host = urlparse(url).netloc
        wait = self._settings.http_delay_seconds
        previous = self._last_fetch.get(host, 0)
        remaining = wait - (time.monotonic() - previous)
        if remaining > 0:
            time.sleep(remaining)
        self._last_fetch[host] = time.monotonic()

    def _send(self, url: str, headers: dict[str, str]) -> httpx.Response:
        """Send."""
        request = httpx.Request("GET", url, headers=headers)
        response = self._client.send(request)
        _read_capped(response, self._settings.body_limit_bytes)
        return response

    def _follow(self, url: str, response: httpx.Response, hops: int) -> FetchResult:
        """Follow."""
        if response.status_code in {301, 302, 303, 307, 308} and hops < 3:
            target = header_value(response.headers, "location")
            if not target:
                return _result(url, response, False)
            nxt = httpx.URL(url).join(target)
            if nxt.host != httpx.URL(url).host:
                return self._send_stripped(str(nxt))
            self._guard(str(nxt))
            return self._follow(str(nxt), self._send(str(nxt), {}), hops + 1)
        return _result(url, response, response.status_code == 304)

    def _send_stripped(self, url: str) -> FetchResult:
        """Send stripped."""
        self._guard(url)
        response = self._send(url, {})
        return _result(url, response, False)

    def cache_path(self, url: str) -> Path:
        """Return the on-disk body path for a URL.

        Args:
            url: Request URL.

        Returns:
            A path under the cache directory.
        """
        digest = hashlib.sha256(url.encode()).hexdigest()
        return self._settings.cache_dir / digest


def _read_capped(response: httpx.Response, limit: int) -> None:
    """Read capped."""
    body = response.read()
    if len(body) > limit:
        raise httpx.HTTPError("response body exceeds the cap")


def _result(url: str, response: httpx.Response, from_cache: bool) -> FetchResult:
    """Result."""
    body = b"" if from_cache else response.content
    return FetchResult(
        url=url,
        status_code=response.status_code,
        body=body,
        etag=header_value(response.headers, "etag"),
        from_cache=from_cache,
    )
