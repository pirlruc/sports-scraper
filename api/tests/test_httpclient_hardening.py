"""Unit tests for SafeClient scheme, GDPR, TDM, streaming cap, and IP pinning."""

from pathlib import Path

import httpx
import pytest

from sports_api.httpclient import (
    DeniedHostError,
    RobotsDeniedError,
    SafeClient,
    UnsafeAddressError,
)
from sports_api.httpclient_guard import tdm_reserved_in_json
from sports_api.settings import Settings


def test_httpclient_blocks_scheme_gdpr_tdm_and_oversized_stream(tmp_path: Path) -> None:
    """SafeClient blocks bad schemes, GDPR paths, TDM headers, and streaming caps."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path in {"/robots.txt", "/.well-known/tdmrep.json"}:
            return httpx.Response(404)
        if request.url.path == "/tdm":
            return httpx.Response(200, content=b"reserved", headers={"TDM-Reservation": "1"})
        if request.url.path == "/big":
            return httpx.Response(200, content=b"x" * 200)
        return httpx.Response(200, content=b"ok")

    settings = Settings(
        api_key="test-api-key-0123456789",
        http_delay_seconds=0.0,
        cache_dir=tmp_path,
        body_limit_bytes=50,
    )
    client = SafeClient(
        settings, transport=httpx.MockTransport(handler), resolver=lambda _h: ["8.8.8.8"]
    )
    try:
        for bad, exc in [
            ("ftp://example.test/file", UnsafeAddressError),
            ("https://racefinder.pt/events", DeniedHostError),
            ("https://example.test/inscritos", RobotsDeniedError),
            ("https://example.test/tdm", RobotsDeniedError),
            ("https://example.test/big", httpx.HTTPError),
        ]:
            with pytest.raises(exc):
                client.fetch(bad)
        assert client.fetch("https://example.test/ok").body == b"ok"
    finally:
        client.close()


def test_httpclient_blocks_tdmrep_json_and_pins_ip(tmp_path: Path) -> None:
    """SafeClient honors tdmrep.json and prepares pinned IP requests for live transport."""
    assert tdm_reserved_in_json(b'[{"tdm-reservation": 1}]') is True
    assert tdm_reserved_in_json(b"not-json") is False

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/.well-known/tdmrep.json":
            return httpx.Response(200, content=b'{"tdm-reservation": 1}')
        return httpx.Response(404)

    settings = Settings(
        api_key="test-api-key-0123456789", http_delay_seconds=0.0, cache_dir=tmp_path
    )
    mock_client = SafeClient(
        settings, transport=httpx.MockTransport(handler), resolver=lambda _h: ["8.8.8.8"]
    )
    with pytest.raises(RobotsDeniedError):
        mock_client.fetch("https://example.test/race")
    mock_client.close()

    live = SafeClient(settings)
    req_url, req_headers, ext = live._prepare_request(
        "https://example.test:8443/p", {"A": "1"}, "2001:db8::1"
    )
    live.close()
    assert req_url == "https://[2001:db8::1]:8443/p"
    assert req_headers["Host"] == "example.test:8443"
    assert ext == {"sni_hostname": "example.test"}
