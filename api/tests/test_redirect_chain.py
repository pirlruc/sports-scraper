"""A redirect is a new request: every hop has the checks and the delay of a first one."""

from pathlib import Path

import httpx
import pytest

from sports_api.config import Settings
from sports_api.httpclient import DeniedHostError, SafeClient, UnsafeAddressError


def _client(tmp_path: Path, handler: httpx.MockTransport, delay: float = 0.0) -> SafeClient:
    """Return a client that reaches a fake web."""
    settings = Settings(
        api_key="test-api-key-0123456789",
        http_delay_seconds=delay,
        cache_dir=tmp_path,
        body_limit_bytes=20_000,
    )
    return SafeClient(settings, transport=handler, resolver=lambda _host: ["8.8.8.8"])


def _web(hops: dict[str, str]) -> httpx.MockTransport:
    """Serve a robots file that allows all, redirects from ``hops``, and a page at the end."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path in {"/robots.txt", "/.well-known/tdmrep.json"}:
            return httpx.Response(404)
        target = hops.get(str(request.url))
        if target is not None:
            return httpx.Response(302, headers={"location": target})
        return httpx.Response(200, content=f"end of {request.url.host}".encode())

    return httpx.MockTransport(handler)


def test_a_chain_across_hosts_is_followed_to_its_end(tmp_path: Path) -> None:
    """The first hop to another host used to be the last one."""
    web = _web({"https://a.test/x": "https://b.test/y", "https://b.test/y": "https://c.test/z"})
    page = _client(tmp_path, web).fetch("https://a.test/x")
    assert (page.status_code, page.body, page.url) == (200, b"end of c.test", "https://c.test/z")


def test_every_hop_is_checked_like_a_first_request(tmp_path: Path) -> None:
    """A deny-listed host, a port, and a participant list stop the chain at the hop."""
    for target, error in [
        ("https://racefinder.pt/x", DeniedHostError),
        ("https://c.test:8443/x", UnsafeAddressError),
        ("ftp://c.test/x", UnsafeAddressError),
    ]:
        web = _web({"https://a.test/x": "https://b.test/y", "https://b.test/y": target})
        with pytest.raises(error):
            _client(tmp_path, web).fetch("https://a.test/x")


def test_a_loop_ends_at_the_hop_limit(tmp_path: Path) -> None:
    """The last redirect is returned, not followed, after five hops."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path in {"/robots.txt", "/.well-known/tdmrep.json"}:
            return httpx.Response(404)
        seen.append(str(request.url))
        return httpx.Response(302, headers={"location": f"/{len(seen)}"})

    page = _client(tmp_path, httpx.MockTransport(handler)).fetch("https://a.test/0")
    assert page.status_code == 302
    assert len(seen) == 6


def test_a_redirect_without_a_target_is_the_answer(tmp_path: Path) -> None:
    """There is nowhere to go."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404 if request.url.path == "/robots.txt" else 302)

    page = _client(tmp_path, httpx.MockTransport(handler)).fetch("https://a.test/0")
    assert page.status_code == 302


def test_the_delay_of_a_site_holds_on_each_hop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A hop to the same site waits like a second request to it."""
    slept: list[float] = []
    monkeypatch.setattr("sports_api.httpclient.time.sleep", slept.append)
    web = _web({"https://a.test/x": "https://a.test/y", "https://a.test/y": "https://a.test/z"})
    _client(tmp_path, web, delay=3.0).fetch("https://a.test/x")
    assert len(slept) == 2
    assert all(wait > 0 for wait in slept)


def test_only_the_web_ports_are_reached(tmp_path: Path) -> None:
    """A port other than 80 and 443 is an internal service, not a race site."""
    client = _client(tmp_path, _web({}))
    for url in (
        "https://a.test:8080/x",
        "http://a.test:22/x",
        "http://a.test:0/x",
        "https://a.test:99999/x",
    ):
        with pytest.raises(UnsafeAddressError):
            client.fetch(url)
    assert client.fetch("https://a.test:443/x").status_code == 200
    assert client.fetch("http://a.test:80/x").status_code == 200
    assert client.fetch("http://a.test/x").status_code == 200


def test_the_environment_proxy_is_not_used(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The client of the fetches ignores HTTP_PROXY and its like."""
    made: list[dict[str, object]] = []

    class Recorder(httpx.Client):
        """An httpx client that notes how it was built."""

        def __init__(self, **kwargs: object) -> None:
            made.append(kwargs)
            super().__init__(transport=httpx.MockTransport(lambda _r: httpx.Response(200)))

    monkeypatch.setattr("sports_api.httpclient.httpx.Client", Recorder)
    _client(tmp_path, _web({})).close()
    assert made[0]["trust_env"] is False
