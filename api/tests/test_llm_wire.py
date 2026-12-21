"""The schema that a provider gets, and the answers it sends back."""

from sports_api.llm_wire import read_answer, wire_schema
from tests.llmkit import Town


def test_the_schema_has_only_what_providers_accept() -> None:
    """A field called title stays. Titles, defaults, and nulls go."""
    assert wire_schema(Town) == {
        "type": "object",
        "properties": {"title": {"type": "string"}, "size": {"type": "integer"}},
        "required": ["title"],
        "additionalProperties": False,
    }


def test_a_null_or_a_fence_does_not_spoil_an_answer() -> None:
    """Local models often answer both ways."""
    raw = '```json\n{"title": null, "size": 3, "other": [null, {"a": null}]}\n```'
    assert read_answer(raw, Town) == Town(size=3)
