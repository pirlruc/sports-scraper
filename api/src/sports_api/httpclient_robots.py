"""robots.txt and TDM-Reservation policy for outbound fetches (RFC 9309)."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.robotparser import RobotFileParser

import httpx

from sports_api.boundedmap import BoundedMap
from sports_api.httpclient_guard import (
    DeniedHostError,
    DownloadDeadlineError,
    RobotsDeniedError,
    UnsafeAddressError,
    tdm_reserved_in_json,
)
from sports_api.urls import absolute_url

_AGENT = "sports-scraper"
_KEEP_SECONDS = 24 * 3600.0
# Origins whose policy is kept. A page of the public pre-fill can name any site.
_ORIGINS_KEPT = 1024
_RETRY_SECONDS = 1800.0
_MAX_HOPS = 5
_REDIRECTS = frozenset({301, 302, 303, 307, 308})
_MAX_CRAWL_DELAY = 60.0
_FAILURES = (httpx.HTTPError, OSError, UnsafeAddressError, DeniedHostError, RobotsDeniedError)


@dataclass(frozen=True)
class PolicyReply:
    """The parts of a response a policy file needs."""

    status_code: int
    location: str
    body: bytes


Sender = Callable[[str], PolicyReply]


@dataclass(frozen=True)
class _Rules:
    """Parsed policy of one origin and when to load it again."""

    robots: RobotFileParser | None
    tdm_reserved: bool
    expires_at: float


class SitePolicy:
    """Cached crawl policy per origin.

    A policy is kept for a day. When robots.txt is unreachable the origin is
    refused, and the file is asked for again after half an hour.
    """

    def __init__(self, send: Sender, clock: Callable[[], float] = time.monotonic) -> None:
        """Store the transport and clock.

        Args:
            send: Address-checked GET that does not consult this policy.
            clock: Monotonic seconds.
        """
        self._send = send
        self._clock = clock
        self._rules: BoundedMap[str, _Rules] = BoundedMap(_ORIGINS_KEPT, _KEEP_SECONDS, clock=clock)

    def allows(self, url: str, origin: str) -> bool:
        """Return whether the origin lets this crawler read a URL.

        Args:
            url: Absolute URL.
            origin: Scheme and authority of the URL.

        Returns:
            False when robots.txt, TDM-Reservation, or an unreachable policy refuses it.
        """
        rules = self._load(origin)
        if rules.robots is None or rules.tdm_reserved:
            return False
        return rules.robots.can_fetch(_AGENT, url)

    def crawl_delay(self, origin: str) -> float:
        """Return the delay the origin asks for, capped at one minute.

        Args:
            origin: Scheme and authority.

        Returns:
            Seconds, or 0 when the origin states none or was not loaded yet.
        """
        rules = self._rules.get(origin)
        if rules is None or rules.robots is None:
            return 0.0
        return min(float(rules.robots.crawl_delay(_AGENT) or 0), _MAX_CRAWL_DELAY)

    def _load(self, origin: str) -> _Rules:
        """Return current rules, loading them when absent or expired."""
        found = self._rules.get(origin)
        if found is not None and self._clock() < found.expires_at:
            return found
        robots = self._robots(origin)
        reachable = robots is not None
        fresh = _Rules(
            robots=robots,
            tdm_reserved=reachable and self._tdm(origin),
            expires_at=self._clock() + (_KEEP_SECONDS if reachable else _RETRY_SECONDS),
        )
        self._rules.put(origin, fresh)
        return fresh

    def _robots(self, origin: str) -> RobotFileParser | None:
        """Load robots.txt. A missing file allows all. None means it is unreachable."""
        try:
            reply = self._follow(f"{origin}/robots.txt")
        except DownloadDeadlineError:
            # Kept, it would refuse the site to the next caller, who may have time.
            raise
        except _FAILURES:
            return None
        if reply.status_code >= 500 or reply.status_code == 429:
            return None
        lines: list[str] = []
        if reply.status_code < 400:
            lines = reply.body.decode("utf-8", errors="replace").splitlines()
        parser = RobotFileParser()
        parser.parse(lines)
        return parser

    def _follow(self, url: str) -> PolicyReply:
        """Follow the redirects of a policy file."""
        reply = self._send(url)
        for _ in range(_MAX_HOPS):
            if reply.status_code not in _REDIRECTS or not reply.location:
                break
            url = absolute_url(url, reply.location)
            reply = self._send(url)
        return reply

    def _tdm(self, origin: str) -> bool:
        """Return whether tdmrep.json reserves text and data mining rights."""
        try:
            reply = self._send(f"{origin}/.well-known/tdmrep.json")
        except DownloadDeadlineError:
            raise
        except _FAILURES:
            return False
        return reply.status_code == 200 and tdm_reserved_in_json(reply.body)
