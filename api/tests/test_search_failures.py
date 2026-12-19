"""Failures of the two search APIs, and the choice between them."""

from collections.abc import Callable
from json import dumps

import httpx
import pytest
from pydantic import SecretStr

from sports_api.search_brave import BraveSearch
from sports_api.search_choice import search_provider
from sports_api.search_provider import SearchFailedError, SearchProvider, SearchStoppedError
from sports_api.search_tavily import TavilySearch
from sports_api.settings import Settings

KEY = "k-secret"


def _engine(name: str, transport: httpx.BaseTransport) -> SearchProvider:
    """Build one of the two providers."""
    return (TavilySearch if name == "tavily" else BraveSearch)(KEY, transport)


def _answer(status: int, body: object = None, **headers: str) -> httpx.MockTransport:
    """Return a service that always sends the same answer."""
    content = dumps(body).encode()
    named = {name.replace("_", "-"): value for name, value in headers.items()}
    return httpx.MockTransport(lambda _req: httpx.Response(status, content=content, headers=named))


@pytest.mark.parametrize(
    ("name", "status", "body", "error"),
    [
        ("tavily", 401, {}, SearchStoppedError),
        ("tavily", 432, {}, SearchStoppedError),
        ("tavily", 429, {}, SearchFailedError),
        ("tavily", 302, {}, SearchFailedError),
        ("tavily", 200, {"results": "quoted text"}, SearchFailedError),
        ("brave", 422, {}, SearchStoppedError),
        ("brave", 429, {"code": "QUOTA_LIMITED"}, SearchStoppedError),
        ("brave", 429, {"code": "RATE_LIMITED"}, SearchFailedError),
        ("brave", 503, {}, SearchFailedError),
        ("brave", 200, {"web": "quoted text"}, SearchFailedError),
    ],
)
def test_errors_stop_or_skip(name: str, status: int, body: object, error: type[Exception]) -> None:
    """A refused key or plan ends the search. The message quotes neither key nor answer."""
    transport = _answer(status, body, retry_after="7", x_ratelimit_reset="7, 2592000")
    with pytest.raises(error) as caught:
        _engine(name, transport).search("corrida")
    assert name in str(caught.value)
    assert KEY not in str(caught.value) and "quoted" not in str(caught.value)
    if isinstance(caught.value, SearchFailedError) and status != 200:
        assert caught.value.retry_after == 7


def _drop(request: httpx.Request) -> httpx.Response:
    """Lose the connection."""
    raise httpx.ConnectError("down", request=request)


@pytest.mark.parametrize(
    "service", [_drop, lambda _request: httpx.Response(200, content=b"x" * 1_000_001)]
)
def test_no_answer_and_a_huge_answer(service: Callable[[httpx.Request], httpx.Response]) -> None:
    """Both cost one query and leave the next one possible."""
    with pytest.raises(SearchFailedError, match="search failed"):
        TavilySearch(KEY, httpx.MockTransport(service)).search("corrida")


def test_the_settings_choose_the_provider() -> None:
    """No key means no provider, and the key never shows in the settings."""
    base = Settings(api_key="test-api-key-0123456789")
    assert search_provider(base) is None
    keyed = base.model_copy(update={"search_api_key": SecretStr(KEY)})
    assert isinstance(search_provider(keyed), TavilySearch)
    assert isinstance(
        search_provider(keyed.model_copy(update={"search_provider": "brave"})), BraveSearch
    )
    assert search_provider(keyed.model_copy(update={"search_max_queries_per_day": 0})) is None
    assert KEY not in repr(keyed)
