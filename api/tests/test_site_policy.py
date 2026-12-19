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
        """Answer robots.txt with the next reply, and tdmrep.json with the fixed one."""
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
        """Return a policy that reads this site and its clock."""
        return SitePolicy(self.send, lambda: self.now)


def test_missing_robots_allows_and_is_kept_for_a_day() -> None:
    """A missing robots.txt allows the page, and the answer is reused for a day."""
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
    """An unreachable robots.txt refuses the site until it can be read again."""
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
    """The rules behind a redirect apply."""
    site = _Site(
        PolicyReply(301, "https://www.example.test/robots.txt", b""),
        PolicyReply(200, "", b"User-agent: *\nDisallow: /\n"),
    )
    assert not site.policy().allows(_PAGE, _ORIGIN)


def test_crawl_delay_is_capped() -> None:
    """The delay is known after the first read and stops at a minute."""
    site = _Site(PolicyReply(200, "", b"User-agent: *\nCrawl-delay: 600\nAllow: /\n"))
    policy = site.policy()
    assert policy.crawl_delay(_ORIGIN) == 0
    assert policy.allows(_PAGE, _ORIGIN)
    assert policy.crawl_delay(_ORIGIN) == 60


def test_tdm_reservation_refuses() -> None:
    """A text-mining reservation refuses the page. A failed lookup does not."""
    robots = PolicyReply(404, "", b"")
    assert not _Site(robots, tdm=b'{"tdm-reservation": 1}').policy().allows(_PAGE, _ORIGIN)
    assert _Site(robots, tdm=b"down").policy().allows(_PAGE, _ORIGIN)
