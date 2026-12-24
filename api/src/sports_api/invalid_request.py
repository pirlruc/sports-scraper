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


def unstorable_value(_request: Request, _exc: Exception) -> JSONResponse:
    """Answer a value that no column can hold, such as a NUL character in a text.

    Args:
        _request: Unused request.
        _exc: What the database raised. It repeats the value, so it is not shown.

    Returns:
        A 400 answer.
    """
    return JSONResponse(
        status_code=400, content={"code": "bad_value", "message": "a value cannot be stored"}
    )
