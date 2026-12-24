"""What each provider refuses, and answers that were cut."""

from dataclasses import replace

import httpx
import pytest
from llmkit import FakeService, Town, chat, llm_profile

from sports_api.llm_transport import LlmError, Question, ask
from sports_api.llm_wire import wire_schema

QUESTION = Question("Where is it?", "Faro", wire_schema(Town))


def _message(text: str, stop: str = "end_turn") -> httpx.Response:
    """Return an Anthropic message that starts with a thinking block."""
    blocks = [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}]
    return httpx.Response(200, json={"content": blocks, "stop_reason": stop})


@pytest.mark.parametrize("reason", ["length", "content_filter"])
def test_a_cut_chat_answer_is_an_error(reason: str) -> None:
    """The text can still be valid JSON with facts missing."""
    choice = {"message": {"content": '{"title": "Faro"}'}, "finish_reason": reason}
    service = FakeService(httpx.Response(200, json={"choices": [choice]}))
    with pytest.raises(LlmError, match=reason):
        ask(QUESTION, llm_profile(), service.transport)


def test_a_model_without_the_effort_setting_is_asked_without_it() -> None:
    """Older Claude models refuse it."""
    service = FakeService(_message('{"title": "Faro"}'))
    ask(QUESTION, llm_profile("anthropic", model="claude-haiku-4-5"), service.transport)
    ask(QUESTION, llm_profile("anthropic", model="claude-haiku-5-5"), service.transport)
    bodies = [request.content.decode() for request in service.requests]
    assert ['"effort"' in body for body in bodies] == [False, True]


def test_openai_gets_no_temperature() -> None:
    """Its current models refuse it. Other servers get 0."""
    service = FakeService(chat({"title": "Faro"}))
    ask(QUESTION, llm_profile(), service.transport)
    ask(QUESTION, replace(llm_profile(), endpoint="https://api.openai.com/v1"), service.transport)
    bodies = [request.content.decode() for request in service.requests]
    assert ["temperature" in body for body in bodies] == [True, False]


@pytest.mark.parametrize("endpoint", ["https://exa mple:bad", "http://[broken"])
def test_an_address_that_is_none_is_an_error_of_the_model(endpoint: str) -> None:
    """It does not end the crawl."""
    with pytest.raises(LlmError, match="request failed"):
        ask(QUESTION, replace(llm_profile(), endpoint=endpoint))
