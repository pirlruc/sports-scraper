"""Brave search. Its terms forbid keeping results, even in part."""

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from sports_api.httpclient_guard import header_value
from sports_api.search_provider import (
    Hit,
    SearchFailedError,
    SearchReply,
    SearchRequest,
    SearchStoppedError,
    ask,
    seconds,
)

_URL = "https://api.search.brave.com/res/v1/web/search"
_STOP = frozenset({400, 401, 403, 404, 422})


class _Web(BaseModel):
    """Web results."""

    model_config = ConfigDict(extra="ignore")

    results: list[Hit] = []


class _Answer(BaseModel):
    """The results of one query. ``web`` is absent when nothing was found."""

    model_config = ConfigDict(extra="ignore")

    web: _Web = _Web()


class BraveSearch:
    """The alternative provider."""

    name = "brave"
    may_remember = False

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
        params = {
            "q": query,
            "country": "PT",
            "search_lang": "pt-pt",
            "count": "20",
            "result_filter": "web",
            "safesearch": "strict",
            "spellcheck": "false",
            "text_decorations": "false",
        }
        headers = {"X-Subscription-Token": self._key, "Accept": "application/json"}
        reply = ask(SearchRequest("GET", _URL, headers, params), self._transport)
        if _is_final(reply):
            raise SearchStoppedError(f"brave answered HTTP {reply.status}")
        if reply.status != 200:
            wait = seconds(header_value(reply.headers, "x-ratelimit-reset"))
            raise SearchFailedError(f"brave answered HTTP {reply.status}", wait)
        try:
            answer = _Answer.model_validate_json(reply.body)
        except ValidationError:
            raise SearchFailedError("brave sent an invalid answer") from None
        return [hit.url for hit in answer.web.results if hit.url]


def _is_final(reply: SearchReply) -> bool:
    """Return whether the next query would be refused too. A monthly limit also sends 429."""
    return reply.status in _STOP or (reply.status == 429 and b"QUOTA_LIMITED" in reply.body)
