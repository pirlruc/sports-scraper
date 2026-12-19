"""robots.txt and TDM policy per origin."""

import httpx

from sports_api.httpclient_robots import PolicyReply, SitePolicy

_ORIGIN = "https://example.test"
_PAGE = f"{_ORIGIN}/race"


class _Site:
    """A fake origin that counts robots.txt requests."""

    def __init__(self, *replies: PolicyReply | Exception, tdm: bytes = b"") -> None:
        self.replies = list(replies)
        self.tdm = tdm
        self.robots_calls = 0
        self.now = 0.0

    def send(self, url: str) -> PolicyReply:
        if url.endswith("tdmrep.json"):
            if self.tdm == b"down":
                raise httpx.ConnectError("down")
            return PolicyReply(200 if self.tdm else 404, "", self.tdm)
        self.robots_calls += 1
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply

    def policy(self) -> SitePolicy:
        return SitePolicy(self.send, lambda: self.now)


def test_missing_robots_allows_and_is_kept_for_a_day() -> None:
    site = _Site(PolicyReply(404, "", b""))
    policy = site.policy()
    assert policy.allows(_PAGE, _ORIGIN)
    site.now = 23 * 3600.0
    assert policy.allows(_PAGE, _ORIGIN)
    assert site.robots_calls == 1
    site.now = 25 * 3600.0
    assert policy.allows(_PAGE, _ORIGIN)
    assert site.robots_calls == 2


def test_unreachable_robots_refuses_then_recovers() -> None:
    for failure in (
        PolicyReply(503, "", b""),
        PolicyReply(429, "", b""),
        httpx.ConnectTimeout("slow"),
        OSError("dns"),
    ):
        site = _Site(failure, PolicyReply(200, "", b"User-agent: *\nDisallow: /no"))
        policy = site.policy()
        assert not policy.allows(_PAGE, _ORIGIN)
        assert policy.crawl_delay(_ORIGIN) == 0
        assert not policy.allows(_PAGE, _ORIGIN)
        assert site.robots_calls == 1
        site.now = 1801.0
        assert policy.allows(_PAGE, _ORIGIN)
        assert not policy.allows(f"{_ORIGIN}/no", _ORIGIN)


def test_robots_redirect_is_followed() -> None:
    site = _Site(
        PolicyReply(301, "https://www.example.test/robots.txt", b""),
        PolicyReply(200, "", b"User-agent: *\nDisallow: /\n"),
    )
    assert not site.policy().allows(_PAGE, _ORIGIN)


def test_crawl_delay_is_capped() -> None:
    site = _Site(PolicyReply(200, "", b"User-agent: *\nCrawl-delay: 600\nAllow: /\n"))
    policy = site.policy()
    assert policy.crawl_delay(_ORIGIN) == 0
    assert policy.allows(_PAGE, _ORIGIN)
    assert policy.crawl_delay(_ORIGIN) == 60


def test_tdm_reservation_refuses() -> None:
    robots = PolicyReply(404, "", b"")
    assert not _Site(robots, tdm=b'{"tdm-reservation": 1}').policy().allows(_PAGE, _ORIGIN)
    assert _Site(robots, tdm=b"down").policy().allows(_PAGE, _ORIGIN)
