"""JSON as the model provider sees it: the schema that goes out, and the answer that comes back."""

import re
from collections.abc import Callable

from pydantic import BaseModel, TypeAdapter

type Json = str | int | float | bool | None | list[Json] | dict[str, Json]

_JSON: TypeAdapter[Json] = TypeAdapter(Json)
# Providers refuse the limits, so the answer is checked against them afterwards. A description
# is a docstring for the readers of this code.
_UNSUPPORTED = frozenset(
    {
        "title",
        "description",
        "default",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
    }
)
_FENCE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$")


def wire_schema(answer: type[BaseModel]) -> Json:
    """Describe an answer in the part of JSON Schema that every provider accepts.

    A field that can be None becomes optional. Every other field is required, so the model
    has to say "nothing" with an empty text or list.

    Args:
        answer: Model that the answer is read into.

    Returns:
        A JSON schema.
    """
    return _simplify(_JSON.validate_python(answer.model_json_schema()))


def _simplify(node: Json) -> Json:
    """Drop what providers refuse from a schema and everything inside it."""
    if isinstance(node, list):
        return [_simplify(item) for item in node]
    if not isinstance(node, dict):
        return node
    if _is_optional(node):
        return _simplify(_choices(node)[0])
    plain = {key: _member(key, value) for key, value in node.items() if key not in _UNSUPPORTED}
    return plain | _closed(node.get("properties"))


def _closed(fields: Json) -> dict[str, Json]:
    """Name the required fields of an object, and allow no others."""
    if not isinstance(fields, dict):
        return {}
    required: list[Json] = [name for name, field in fields.items() if not _is_optional(field)]
    return {"required": required, "additionalProperties": False}


def _member(key: str, value: Json) -> Json:
    """Simplify one member. The keys of these two are names, and a field can be called title."""
    if key in {"properties", "$defs"} and isinstance(value, dict):
        return {name: _simplify(item) for name, item in value.items()}
    return _simplify(value)


def _choices(field: Json) -> list[Json]:
    """Return the alternatives of a field. Pydantic lists null last."""
    choices = field.get("anyOf") if isinstance(field, dict) else None
    return choices if isinstance(choices, list) else []


def _is_optional(field: Json) -> bool:
    """Return whether a field can be null."""
    return {"type": "null"} in _choices(field)


def read_answer[AnswerT: BaseModel](
    raw: str, answer: type[AnswerT], check: Callable[[Json], Json] | None = None
) -> AnswerT:
    """Read the answer of a model. A null is the same as a field that is not there.

    Args:
        raw: JSON text, possibly inside a Markdown fence.
        answer: Model to read it into.
        check: Optional step that drops what the answer cannot show.

    Returns:
        The checked answer.
    """
    parsed = _without_nulls(_JSON.validate_json(_FENCE.sub("", raw)))
    return answer.model_validate(check(parsed) if check else parsed)


def _without_nulls(node: Json) -> Json:
    """Remove null members from every object."""
    if isinstance(node, list):
        return [_without_nulls(item) for item in node if item is not None]
    if isinstance(node, dict):
        return {key: _without_nulls(item) for key, item in node.items() if item is not None}
    return node
