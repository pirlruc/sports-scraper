"""Call the test client through one typed boundary."""

from collections.abc import Mapping

import httpx2
from starlette.testclient import TestClient

QueryValue = str | int | float | bool | None
BodyValue = QueryValue | list[str]
Query = Mapping[str, QueryValue]
Headers = Mapping[str, str]
Body = Mapping[str, BodyValue]


def call(
    client: TestClient,
    method: str,
    url: str,
    *,
    params: Query | None = None,
    headers: Headers | None = None,
    body: Body | None = None,
) -> httpx2.Response:
    """Call."""
    return _as_response(client.request(method, url, params=params, headers=headers, json=body))


def _as_response(sent: object) -> httpx2.Response:
    """As response."""
    if isinstance(sent, httpx2.Response):
        return sent
    raise TypeError("response")
