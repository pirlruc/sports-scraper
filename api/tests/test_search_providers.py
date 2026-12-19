"""What the two search APIs are asked, without a network."""

import httpx
from pydantic import BaseModel

from sports_api.search_brave import BraveSearch
from sports_api.search_tavily import TavilySearch

KEY = "k-secret"


class _Asked(BaseModel):
    """The body of a Tavily request."""

    query: str
    search_depth: str
    country: str
    exclude_domains: list[str]


def test_tavily_sends_one_credit_searches() -> None:
    """A basic search costs one credit. The key travels in a header only."""
    sent: list[httpx.Request] = []

    def service(request: httpx.Request) -> httpx.Response:
        """Record the request and answer with one result."""
        sent.append(request)
        results = [{"url": "https://a.pt/", "title": "T", "content": "x"}, {"title": "no url"}]
        return httpx.Response(200, json={"results": results})

    assert TavilySearch(KEY, httpx.MockTransport(service)).search("corrida Évora março") == [
        "https://a.pt/"
    ]
    body = _Asked.model_validate_json(sent[0].content)
    assert (body.query, body.search_depth, body.country) == (
        "corrida Évora março",
        "basic",
        "portugal",
    )
    assert "racefinder.pt" in body.exclude_domains
    assert sent[0].headers["authorization"] == f"Bearer {KEY}"
    assert KEY not in f"{sent[0].url}{body}"


def test_brave_asks_for_portuguese_pages() -> None:
    """An answer without web results is an empty list."""
    sent: list[httpx.Request] = []

    def service(request: httpx.Request) -> httpx.Response:
        """Record the request and answer with one result, then with none."""
        sent.append(request)
        hit = {"web": {"results": [{"url": "https://b.pt/"}]}}
        return httpx.Response(200, json=hit if len(sent) == 1 else {"type": "search"})

    brave = BraveSearch(KEY, httpx.MockTransport(service))
    assert (brave.search("trail Açores"), brave.search("x")) == (["https://b.pt/"], [])
    params = sent[0].url.params
    assert (params["q"], params["country"], params["search_lang"]) == (
        "trail Açores",
        "PT",
        "pt-pt",
    )
    assert sent[0].headers["x-subscription-token"] == KEY
    assert KEY not in str(sent[0].url)
