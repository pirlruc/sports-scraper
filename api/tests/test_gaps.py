"""Branches the main tests do not reach."""

from pathlib import Path

import httpx
import pytest

from sports_api.adapters import build_registry
from sports_api.httpclient import FetchResult, SafeClient, resolve_global
from sports_api.settings import Settings


def test_parser_edges() -> None:
    """Test parser edges."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    page = FetchResult("https://example.test", 200, b"", "", False)
    with pytest.raises(Exception):
        registry["lap2go"].results(page)
    empty = (
        b'<script type="application/ld+json"> </script>'
        b'<script type="application/ld+json">{"@type":"Thing"}</script>'
    )
    assert (
        registry["atrp"].discover(FetchResult("https://example.test", 200, empty, "", False)) == []
    )
    geo = (
        b'<script type="application/ld+json">'
        b'{"@type":"SportsEvent","name":"N","startDate":"2026-01-01","location":{"geo":{}}}'
        b"</script>"
    )
    assert (
        registry["atrp"]
        .discover(FetchResult("https://example.test", 200, geo, "", False))[0]
        .latitude
        is None
    )
    article = b'<article class="race"><time datetime="2026-01-01"></time></article>'
    assert (
        registry["atrp"].discover(FetchResult("https://example.test", 200, article, "", False))
        == []
    )
    body = (
        b'{"events":[{"id":"1","name":"N","date":"2026-01-02","distances":"no"},'
        b'{"id":"2","name":"M","date":"2026-01-03","distances":[{"name":"x"}]}],'
        b'"results":[{"bib":"","name":"Z","rank":""}]}'
    )
    drafts = registry["stopandgo"].discover(
        FetchResult("https://example.test", 200, body, "", False)
    )
    assert drafts[0].distances == []
    assert drafts[1].distances[0].price_cents is None
    assert (
        registry["stopandgo"]
        .results(FetchResult("https://example.test", 200, body, "", False))[0]
        .overall_rank
        is None
    )
    numbered = b'{"results":[{"name":"Z","rank":"3"}]}'
    rank = registry["stopandgo"].results(
        FetchResult("https://example.test", 200, numbered, "", False)
    )
    assert rank[0].overall_rank == 3


def test_http_delay_and_blank_redirect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test http delay and blank redirect."""

    def handler(request: httpx.Request) -> httpx.Response:
        """Handler."""
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404)
        if request.url.path == "/blank":
            return httpx.Response(302, headers={"location": ""})
        return httpx.Response(200, content=b"ok")

    settings = Settings(
        api_key="test-api-key-0123456789",
        http_delay_seconds=0.01,
        cache_dir=tmp_path,
        body_limit_bytes=1000,
    )
    client = SafeClient(
        settings, transport=httpx.MockTransport(handler), resolver=lambda _host: ["8.8.8.8"]
    )
    assert client.fetch("https://example.test/a").body == b"ok"
    assert client.fetch("https://example.test/blank").status_code == 302
    client.close()
    monkeypatch.setattr(
        "sports_api.httpclient.socket.getaddrinfo",
        lambda *_a, **_k: [
            (None, None, None, None, ("1.1.1.1", 0)),
            (None, None, None, None, ("1.1.1.1", 0)),
        ],
    )
    assert resolve_global("example.test") == ["1.1.1.1"]
