"""The request and the response of the Claude Messages API, exactly as the provider documents them."""

from dataclasses import replace

import httpx
from llmkit import FakeService, Town, llm_profile
from pydantic import TypeAdapter

from sports_api.llm_transport import Question, ask
from sports_api.llm_wire import wire_schema

QUESTION = Question("Answer as JSON.", "Where is Faro?", wire_schema(Town))
_OBJECT = TypeAdapter(dict[str, object])
_MESSAGE = {
    "id": "msg_01",
    "type": "message",
    "role": "assistant",
    "model": "claude-opus-5-5",
    "content": [
        {"type": "thinking", "thinking": "", "signature": "sig"},
        {"type": "text", "text": '{"title": "Faro"}'},
    ],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": {"input_tokens": 12, "output_tokens": 7, "cache_read_input_tokens": 0},
}


def _sent() -> httpx.Request:
    """Ask once and return the request that the provider received."""
    service = FakeService(httpx.Response(200, json=_MESSAGE))
    settings = llm_profile("anthropic", model="claude-opus-5-5")
    assert ask(QUESTION, settings, service.transport) == '{"title": "Faro"}'
    (request,) = service.requests
    return request


def test_the_request_has_the_documented_headers() -> None:
    """A POST to /v1/messages with the key and the version, and no bearer token."""
    request = _sent()
    assert (request.method, request.url.path) == ("POST", "/v1/messages")
    assert request.headers["content-type"] == "application/json"
    assert request.headers["x-api-key"] == "secret"
    assert request.headers["anthropic-version"] == "2026-10-21"
    assert "authorization" not in request.headers


def test_the_request_has_the_documented_fields_and_no_others() -> None:
    """Model, max_tokens, system, messages and output_config. No sampling, no prefill."""
    body = _OBJECT.validate_json(_sent().content)
    assert set(body) == {"model", "max_tokens", "system", "messages", "output_config"}
    assert (body["model"], body["max_tokens"], body["system"]) == (
        "claude-opus-5-5",
        16_000,
        QUESTION.prompt,
    )
    assert body["messages"] == [{"role": "user", "content": QUESTION.text}]
    assert body["output_config"] == {
        "format": {"type": "json_schema", "schema": QUESTION.schema},
        "effort": "low",
    }


def test_only_text_blocks_make_the_answer() -> None:
    """Thinking blocks, usage and unknown fields are ignored, and several text blocks join."""
    message: dict[str, object] = dict(_MESSAGE)
    message["content"] = [
        {"type": "thinking", "thinking": "a", "signature": "s"},
        {"type": "text", "text": '{"title": '},
        {"type": "future_block", "payload": 1},
        {"type": "text", "text": '"Faro"}'},
    ]
    message["something_new"] = {"a": 1}
    service = FakeService(httpx.Response(200, json=message))
    assert ask(QUESTION, llm_profile("anthropic"), service.transport) == '{"title": "Faro"}'


def test_a_custom_endpoint_keeps_the_messages_path() -> None:
    """A gateway base url with or without /v1 reaches /v1/messages once."""
    for base in ("https://gateway.example.test", "https://gateway.example.test/v1"):
        service = FakeService(httpx.Response(200, json=_MESSAGE))
        settings = replace(llm_profile("anthropic"), endpoint=base)
        ask(QUESTION, settings, service.transport)
        assert str(service.requests[0].url) == "https://gateway.example.test/v1/messages"
