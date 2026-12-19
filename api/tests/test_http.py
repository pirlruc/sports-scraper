"""Safe client behaviour with an injected resolver and transport."""

from pathlib import Path

import httpx
import pytest

from sports_api.httpclient import (
    RobotsDeniedError,
    SafeClient,
    UnsafeAddressError,
    address_is_global,
    header_value,
    resolve_global,
)
from sports_api.settings import Settings


def _settings(tmp_path: Path) -> Settings:
    """Settings."""
    return Settings(
        api_key="test-api-key-0123456789",
        http_delay_seconds=0,
        cache_dir=tmp_path,
        body_limit_bytes=20_000,
    )


def test_address_classes() -> None:
    """Test address classes."""
    assert address_is_global("8.8.8.8")
    for blocked in ("127.0.0.1", "10.1.1.1", "169.254.1.1", "224.0.0.1", "0.0.0.0", "240.0.0.1"):
        assert not address_is_global(blocked)
    with pytest.raises(UnsafeAddressError):
        resolve_global("127.0.0.1")


def test_fetch_robots_redirect_and_cache(tmp_path: Path) -> None:
    """Test fetch robots redirect and cache."""

    def handler(request: httpx.Request) -> httpx.Response:
        """Handler."""
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /no\n")
        if request.url.path == "/go":
            return httpx.Response(302, headers={"location": "/land"})
        if request.url.path == "/away":
            return httpx.Response(302, headers={"location": "https://other.test/land"})
        if request.url.host == "other.test":
            return httpx.Response(200, content=b"other")
        if header_value(request.headers, "if-none-match") == "abc":
            return httpx.Response(304)
        return httpx.Response(200, content=b"hello", headers={"etag": "abc"})

    client = SafeClient(
        _settings(tmp_path),
        transport=httpx.MockTransport(handler),
        resolver=lambda _host: ["8.8.8.8"],
    )
    page = client.fetch("https://example.test/page")
    assert page.body == b"hello"
    cached = client.fetch("https://example.test/page", etag="abc")
    assert cached.from_cache
    assert cached.body == b""
    followed = client.fetch("https://example.test/go")
    assert followed.body == b"hello"
    other = client.fetch("https://example.test/away")
    assert other.body == b"other"
    with pytest.raises(RobotsDeniedError):
        client.fetch("https://example.test/no")
    assert client.cache_path("https://example.test/page").parent == tmp_path
    client.close()


def test_body_cap_and_unsafe_resolver(tmp_path: Path) -> None:
    """Test body cap and unsafe resolver."""

    def handler(request: httpx.Request) -> httpx.Response:
        """Handler."""
        if request.url.path != "/big":
            return httpx.Response(404)
        return httpx.Response(200, content=b"x" * 50)

    tight = _settings(tmp_path)
    tight.body_limit_bytes = 20
    client = SafeClient(
        tight, transport=httpx.MockTransport(handler), resolver=lambda _host: ["8.8.8.8"]
    )
    with pytest.raises(httpx.HTTPError):
        client.fetch("https://example.test/big")
    client.close()
    denied = SafeClient(_settings(tmp_path), resolver=lambda _host: ["127.0.0.1"])
    with pytest.raises(UnsafeAddressError):
        denied.fetch("https://example.test/")
    denied.close()


def test_robots_missing_is_allowed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test robots missing is allowed."""

    def handler(request: httpx.Request) -> httpx.Response:
        """Handler."""
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=b"ok")

    client = SafeClient(
        _settings(tmp_path),
        transport=httpx.MockTransport(handler),
        resolver=lambda _host: ["8.8.8.8"],
    )
    assert client.fetch("https://example.test/open").body == b"ok"
    client.close()
    monkeypatch.setattr(
        "sports_api.httpclient.socket.getaddrinfo",
        lambda *_a, **_k: [(None, None, None, None, ("1.1.1.1", 0))],
    )
    assert resolve_global("example.test") == ["1.1.1.1"]
