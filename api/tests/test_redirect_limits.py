"""Ports, the proxy environment, and the delay on each hop."""

from pathlib import Path

import httpx
import pytest

from sports_api.config import Settings
from sports_api.httpclient import SafeClient, UnsafeAddressError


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


def test_an_address_that_no_request_can_carry_is_refused(tmp_path: Path) -> None:
    """A page names its addresses, so a malformed one may not crash the reader."""
    client = _client(tmp_path, _web({}))
    for url in ("https://a.test/\x01", "http://[a.test/x"):
        with pytest.raises(UnsafeAddressError):
            client.fetch(url)


def test_a_host_name_that_is_too_long_is_refused(tmp_path: Path) -> None:
    """The resolver raises a text error for it, not a network error."""
    settings = Settings(api_key="test-api-key-0123456789", cache_dir=tmp_path)
    with pytest.raises(UnsafeAddressError):
        SafeClient(settings, transport=_web({})).fetch(f"https://{'a' * 70}.test/x")
