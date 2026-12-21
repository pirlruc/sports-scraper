"""Conditional requests to servers that send a date and no ETag."""

from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from sports_api.httpcache import cached_fetcher
from sports_api.httpclient import SafeClient, header_value
from sports_api.models_ops import HttpCache
from sports_api.settings import Settings
from tests.test_httpcache import _URL, _Client


def test_the_date_of_the_server_goes_back_unchanged(settings: Settings, tmp_path: Path) -> None:
    """A 304 follows."""
    changed = "Mon, 01 Jun 2026 08:00:00 GMT"
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        """Answer with a date only."""
        if request.url.path != "/page":
            return httpx.Response(404)
        asked.append(header_value(request.headers, "if-modified-since"))
        if asked[-1] == changed:
            return httpx.Response(304)
        return httpx.Response(200, content=b"hello", headers={"last-modified": changed})

    client = SafeClient(
        settings.model_copy(update={"cache_dir": tmp_path}),
        transport=httpx.MockTransport(handler),
        resolver=lambda _host: ["8.8.8.8"],
    )
    page = client.fetch("https://example.test/page")
    assert (page.etag, page.last_modified) == ("", changed)
    assert client.fetch("https://example.test/page", last_modified=changed).from_cache
    assert asked == ["", changed]
    client.close()


def test_a_server_with_only_a_date_is_asked_conditionally(session: Session, tmp_path: Path) -> None:
    """Last-Modified alone keeps the body, and the next fetch is short."""
    first, second = "Mon, 01 Jun 2026 08:00:00 GMT", "Tue, 02 Jun 2026 08:00:00 GMT"
    client = _Client(tmp_path, etag="", changed=first)
    fetch = cached_fetcher(session, client)
    fetch(_URL)
    again = fetch(_URL)
    assert (again.status_code, again.body, again.from_cache) == (200, b"one", True)
    client.changed, client.body = second, b"two"
    assert fetch(_URL).body == b"two"
    assert client.sent == ["", first, first]
    session.expire_all()
    assert session.query(HttpCache).one().last_modified == second
