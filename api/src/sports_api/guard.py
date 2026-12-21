"""Who may call an endpoint. A login will replace the operator key here, and only here."""

from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from sports_api.present import ApiError, _require_key
from sports_api.ratelimit import allow_request
from sports_api.runtime import open_session

SessionDep = Annotated[Session, Depends(open_session)]
ApiKey = Annotated[str, Header(alias="X-API-Key")]


def guard(request: Request, api_key: ApiKey = "") -> None:
    """Let only the operator through.

    Args:
        request: Incoming HTTP request.
        api_key: Operator key.
    """
    limit_rate(request, "admin", 60)
    _require_key(api_key)


def limit_rate(request: Request, bucket: str, limit: int) -> None:
    """Enforce the sliding-window rate limit of one client.

    Args:
        request: Incoming HTTP request.
        bucket: Endpoint group.
        limit: Requests per minute.

    Raises:
        ApiError: The client sent too many requests.
    """
    host = request.client.host if request.client is not None else "unknown"
    if not allow_request(bucket, host, limit):
        raise ApiError(429, "rate_limited", "too many requests")
