"""Who may call an endpoint. A login will replace the operator key here, and only here."""

from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from sports_api.present import ApiError, _require_key
from sports_api.ratelimit import allow_request, is_limited
from sports_api.runtime import open_session

SessionDep = Annotated[Session, Depends(open_session)]
ApiKey = Annotated[str, Header(alias="X-API-Key")]
# Wrong keys per minute and client before the client is refused for the rest of the minute.
REFUSED_PER_MINUTE = 10


def guard(request: Request, api_key: ApiKey = "") -> None:
    """Let only the operator through. It runs as a dependency, before the body is validated.

    Only a refused key counts against the rate limit of a client, so an operator who works fast
    is not locked out, and a client that guesses keys is.

    Args:
        request: Incoming HTTP request.
        api_key: Operator key.

    Raises:
        ApiError: The key is wrong (401), or the client has been wrong too often (429).
    """
    host = _client_host(request)
    if is_limited("admin_refused", host, REFUSED_PER_MINUTE):
        raise ApiError(429, "rate_limited", "too many requests")
    try:
        _require_key(api_key)
    except ApiError:
        allow_request("admin_refused", host, REFUSED_PER_MINUTE)
        raise


GUARDED = [Depends(guard)]


def _client_host(request: Request) -> str:
    """Return the address of the connection."""
    return request.client.host if request.client is not None else "unknown"


def limit_rate(request: Request, bucket: str, limit: int) -> None:
    """Enforce the sliding-window rate limit of one client.

    Args:
        request: Incoming HTTP request.
        bucket: Endpoint group.
        limit: Requests per minute.

    Raises:
        ApiError: The client sent too many requests.
    """
    if not allow_request(bucket, _client_host(request), limit):
        raise ApiError(429, "rate_limited", "too many requests")
