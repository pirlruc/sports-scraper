"""Both provider formats, offline."""

from dataclasses import replace

import httpx
import pytest
from llmkit import FakeService, Town, chat, llm_profile
from pydantic import SecretStr

from sports_api.llm_transport import LlmError, Question, ask
from sports_api.llm_wire import wire_schema

QUESTION = Question("Where is it?", "Faro", wire_schema(Town))


def _message(text: str, stop: str = "end_turn") -> httpx.Response:
    """Return an Anthropic message that starts with a thinking block."""
    blocks = [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}]
    return httpx.Response(200, json={"content": blocks, "stop_reason": stop})


def test_anthropic_gets_its_own_format() -> None:
    """The key has its own header, and no sampling setting is sent."""
    service = FakeService(_message('{"title": "Faro"}'))
    settings = llm_profile("anthropic", model="claude-opus-5-5")
    assert ask(QUESTION, settings, service.transport) == '{"title": "Faro"}'
    assert len(service.requests) == 1
    request = service.requests[0]
    assert str(request.url) == "https://api.anthropic.com/v1/messages"
    assert request.headers["x-api-key"] == "secret"
    assert request.headers["anthropic-version"] == "2026-10-21"
    body = request.content.decode()
    assert '"output_config"' in body and '"json_schema"' in body
    assert "temperature" not in body


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (_message("", "refusal"), "stopped early: refusal"),
        (_message('{"title": "Fa', "max_tokens"), "stopped early: max_tokens"),
        (_message('{"title": "Faro"}', "schema_enforcement_failed"), "schema_enforcement_failed"),
        (_message(""), "empty"),
        (httpx.Response(529), "HTTP 529"),
        (httpx.Response(200, content=b"<html>"), "invalid"),
    ],
)
def test_an_answer_that_cannot_be_used_is_an_error(answer: httpx.Response, reason: str) -> None:
    """A cut answer is never read as a complete one."""
    with pytest.raises(LlmError, match=reason):
        ask(QUESTION, llm_profile("anthropic"), FakeService(answer).transport)


def test_a_server_without_schemas_gets_one_as_text() -> None:
    """The refusal is remembered, so the next question is a single call."""
    service = FakeService(httpx.Response(400), chat({"title": "Faro"}))
    settings = llm_profile(model="local-without-schemas")
    for _ in range(2):
        assert ask(QUESTION, settings, service.transport) == '{"title": "Faro"}'
    bodies = [request.content.decode() for request in service.requests]
    assert ["json_object" in body for body in bodies] == [False, True, True]
    assert "additionalProperties" in bodies[1]


def test_a_server_that_refuses_both_is_asked_with_a_schema_again() -> None:
    """The text was the problem, not the schema."""
    service = FakeService(httpx.Response(400))
    settings = llm_profile(model="local-that-refuses")
    for _ in range(2):
        with pytest.raises(LlmError, match="HTTP 400"):
            ask(QUESTION, settings, service.transport)
    assert len(service.requests) == 4


def test_the_model_is_off_until_everything_is_set() -> None:
    """Anthropic has a public address. Another server needs one."""
    assert llm_profile("anthropic").ready
    for missing in ({"endpoint": ""}, {"model": ""}, {"key": SecretStr("")}):
        assert not replace(llm_profile(), **missing).ready
