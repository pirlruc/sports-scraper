"""Tavily search. Its terms allow keeping what is derived from the results."""

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from sports_api.httpclient_guard import DENY_HOSTS, header_value
from sports_api.search_provider import (
    Hit,
    SearchFailedError,
    SearchRequest,
    SearchStoppedError,
    ask,
    seconds,
)

_URL = "https://api.tavily.com/search"
# 432 and 433 say that the plan or the spending limit is used up.
_STOP = frozenset({400, 401, 403, 422, 432, 433})


class _Answer(BaseModel):
    """The results of one query."""

    model_config = ConfigDict(extra="ignore")

    results: list[Hit] = []


class TavilySearch:
    """The default provider."""

    name = "tavily"
    may_remember = True

    def __init__(self, key: str, transport: httpx.BaseTransport | None = None) -> None:
        """Store the key.

        Args:
            key: API key.
            transport: Optional transport for offline tests.
        """
        self._key = key
        self._transport = transport

    def search(self, query: str) -> list[str]:
        """Return the addresses of the first page of results.

        Args:
            query: Text to search for.

        Returns:
            Absolute addresses.

        Raises:
            SearchStoppedError: The key or the plan was refused.
            SearchFailedError: This query failed.
        """
        payload = {
            "query": query,
            "search_depth": "basic",
            "topic": "general",
            "country": "portugal",
            "max_results": 20,
            "include_answer": False,
            "include_raw_content": False,
            "include_images": False,
            "auto_parameters": False,
            "exclude_domains": sorted(DENY_HOSTS),
        }
        headers = {"Authorization": f"Bearer {self._key}"}
        reply = ask(SearchRequest("POST", _URL, headers, payload=payload), self._transport)
        if reply.status in _STOP:
            raise SearchStoppedError(f"tavily answered HTTP {reply.status}")
        if reply.status != 200:
            wait = seconds(header_value(reply.headers, "retry-after"))
            raise SearchFailedError(f"tavily answered HTTP {reply.status}", wait)
        try:
            return [hit.url for hit in _Answer.model_validate_json(reply.body).results if hit.url]
        except ValidationError:
            raise SearchFailedError("tavily sent an invalid answer") from None
