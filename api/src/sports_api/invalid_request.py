"""The answer to a request that does not fit its schema."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, TypeAdapter


class _Problem(BaseModel):
    """One problem. The framework also repeats what was sent, and that can hold a key."""

    model_config = ConfigDict(extra="ignore")

    type: str
    loc: list[str | int]
    msg: str


_PROBLEMS = TypeAdapter(list[_Problem])


def invalid_request(_request: Request, exc: Exception) -> JSONResponse:
    """Name the field and the problem, and never repeat what was sent.

    Args:
        _request: Unused request.
        exc: What the framework raised.

    Returns:
        A 422 answer.
    """
    found: list[_Problem] = []
    if isinstance(exc, RequestValidationError):
        found = _PROBLEMS.validate_python(exc.errors())
    detail = [{"type": item.type, "loc": item.loc, "msg": item.msg} for item in found]
    return JSONResponse(status_code=422, content={"detail": detail})
