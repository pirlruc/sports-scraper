"""Call the test client through one typed boundary."""

from collections.abc import Mapping

import httpx2
from pydantic import BaseModel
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


class _Items(BaseModel):
    """The list of any page."""

    items: list[dict[str, object]] = []


class _Code(BaseModel):
    """The code of an error."""

    code: str


class _Samples(BaseModel):
    """The samples of an elevation answer."""

    samples: list[list[float]]


def items_of(response: httpx2.Response) -> list[dict[str, object]]:
    """Return the items of a page."""
    return _Items.model_validate_json(response.content).items


def code_of(response: httpx2.Response) -> str:
    """Return the code of an error."""
    return _Code.model_validate_json(response.content).code


def samples_of(response: httpx2.Response) -> list[list[float]]:
    """Return the samples of an elevation answer."""
    return _Samples.model_validate_json(response.content).samples
