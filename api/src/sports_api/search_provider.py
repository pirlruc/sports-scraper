"""One interface for the official search APIs. Search engines are never scraped."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

import httpx
from pydantic import BaseModel, ConfigDict

_TIMEOUT_SECONDS = 20
_MAX_BYTES = 1_000_000


class SearchStoppedError(Exception):
    """The key, the plan, or the request was refused. Another query would fail too."""


class SearchFailedError(Exception):
    """One query failed. The next one may work."""

    def __init__(self, message: str, retry_after: float = 0.0) -> None:
        """Store the message and the wait.

        Args:
            message: Fixed text. It never quotes the answer or the key.
            retry_after: Seconds the service asks to wait.
        """
        super().__init__(message)
        self.retry_after = retry_after


class SearchProvider(Protocol):
    """A search API that gives addresses for a query."""

    name: str
    # Whether its terms allow a trace of its results, even as a digest.
    may_remember: bool

    def search(self, query: str) -> list[str]:
        """Return the addresses of the first page of results.

        Args:
            query: Text to search for.

        Returns:
            Absolute addresses.
        """
        ...


class Hit(BaseModel):
    """One result. Titles and excerpts are dropped while parsing."""

    model_config = ConfigDict(extra="ignore")

    url: str = ""


@dataclass(frozen=True)
class SearchRequest:
    """One request to a search API."""

    method: str
    url: str
    headers: dict[str, str]
    params: dict[str, str] = field(default_factory=dict)
    payload: Mapping[str, object] | None = None


@dataclass(frozen=True)
class SearchReply:
    """The parts of an answer that a provider reads."""

    status: int
    headers: httpx.Headers
    body: bytes


def ask(request: SearchRequest, transport: httpx.BaseTransport | None) -> SearchReply:
    """Send one request, without redirects and with a limit on the answer.

    Args:
        request: What to send.
        transport: Optional transport for offline tests.

    Returns:
        The answer.

    Raises:
        SearchFailedError: No answer came, or it was too large.
    """
    try:
        with (
            httpx.Client(transport=transport, timeout=_TIMEOUT_SECONDS) as client,
            client.stream(
                request.method,
                request.url,
                headers=request.headers,
                params=request.params,
                json=request.payload,
            ) as response,
        ):
            body = _limited(response)
            return SearchReply(response.status_code, response.headers, body)
    except httpx.HTTPError as exc:
        raise SearchFailedError(f"search failed: {type(exc).__name__}") from None


def _limited(response: httpx.Response) -> bytes:
    """Read the answer up to the limit."""
    body = b""
    for chunk in response.iter_bytes():
        body += chunk
        if len(body) > _MAX_BYTES:
            raise SearchFailedError("search failed: the answer is too large")
    return body


def seconds(text: str) -> float:
    """Read a wait such as ``30`` from a header.

    Args:
        text: Header value.

    Returns:
        Seconds, or 0 when it is not a number.
    """
    digits = text.split(",")[0].strip()
    return float(digits) if digits.isdigit() else 0.0
