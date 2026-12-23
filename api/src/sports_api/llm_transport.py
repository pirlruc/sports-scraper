"""Ask a language model one question, in the format of its provider."""

from collections.abc import Callable
from dataclasses import dataclass
from json import dumps

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from sports_api.boundedmap import BoundedMap
from sports_api.config import Settings
from sports_api.llm_wire import Json

# A model that thinks first needs longer than a web page does.
_TIMEOUT = 120
_ANTHROPIC_VERSION = "2026-10-21"
# Room for the thinking and for a long list of distances.
_MAX_TOKENS = 16_000
# Endpoints that refused a schema and accepted plain JSON since the process started.
# It is forgotten after a day, so a server that learns schemas is asked again.
_WITHOUT_SCHEMA: BoundedMap[tuple[str, str], bool] = BoundedMap(64, 24 * 3600.0)


class LlmError(Exception):
    """The model did not return a usable answer."""


class LlmBudgetError(LlmError):
    """The daily call budget is spent."""


@dataclass(frozen=True)
class Question:
    """A text, what to do with it, and the shape of the answer."""

    prompt: str
    text: str
    schema: Json


class _ChatMessage(BaseModel):
    """Message of a chat completion."""

    model_config = ConfigDict(extra="ignore")
    content: str | None = None


class _ChatChoice(BaseModel):
    """Choice of a chat completion."""

    model_config = ConfigDict(extra="ignore")
    message: _ChatMessage = _ChatMessage()


class _ChatAnswer(BaseModel):
    """Chat completion."""

    model_config = ConfigDict(extra="ignore")
    choices: list[_ChatChoice] = []


class _Block(BaseModel):
    """Content block of an Anthropic message."""

    model_config = ConfigDict(extra="ignore")
    type: str = ""
    text: str = ""


class _Message(BaseModel):
    """Anthropic message."""

    model_config = ConfigDict(extra="ignore")
    content: list[_Block] = []
    stop_reason: str | None = None


def ask(
    question: Question, settings: Settings, transport: httpx.BaseTransport | None = None
) -> str:
    """Send a question to the configured model.

    Args:
        question: What to ask.
        settings: Provider, address, model, and key.
        transport: Optional httpx transport for offline tests.

    Returns:
        The text of the answer.

    Raises:
        LlmError: The call failed, or the answer was cut or empty.
    """
    try:
        with httpx.Client(transport=transport, timeout=_TIMEOUT) as client:
            text = _PROVIDERS[settings.llm_provider](client, question, settings)
    except httpx.HTTPError as exc:
        raise LlmError(f"LLM request failed: {type(exc).__name__}") from exc
    except ValidationError as exc:
        raise LlmError(f"LLM answer was invalid: {exc.error_count()} errors") from exc
    if not text.strip():
        raise LlmError("LLM answer was empty")
    return text


def _ask_openai(client: httpx.Client, question: Question, settings: Settings) -> str:
    """Use the chat completions format, which many local servers offer too.

    A server that does not know schemas gets the schema as text, once more in the same call
    of the budget. The next questions then start that way.
    """
    endpoint = (settings.llm_endpoint(), settings.llm_model)
    if not _WITHOUT_SCHEMA.get(endpoint):
        response = _post_chat(client, question, settings, with_schema=True)
        if response.status_code not in {400, 404, 422}:
            return _chat_text(response)
    text = _chat_text(_post_chat(client, question, settings, with_schema=False))
    _WITHOUT_SCHEMA.put(endpoint, True)
    return text


def _post_chat(
    client: httpx.Client, question: Question, settings: Settings, *, with_schema: bool
) -> httpx.Response:
    """Send one chat completion request."""
    prompt, shape = question.prompt, _json_shape(question.schema)
    if not with_schema:
        prompt = f"{prompt}\nAnswer with one JSON object of this schema:\n{dumps(question.schema)}"
        shape = {"type": "json_object"}
    payload: Json = {
        "model": settings.llm_model,
        "temperature": 0,
        "response_format": shape,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": question.text},
        ],
    }
    return client.post(
        f"{settings.llm_endpoint()}/chat/completions",
        json=payload,
        headers={"Authorization": f"Bearer {settings.llm_api_key}"},
    )


def _json_shape(schema: Json) -> dict[str, Json]:
    """Return the response format that names a schema."""
    return {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}}


def _chat_text(response: httpx.Response) -> str:
    """Return the text of a chat completion."""
    _check_status(response)
    choices = _ChatAnswer.model_validate_json(response.content).choices
    return choices[0].message.content or "" if choices else ""


def _ask_anthropic(client: httpx.Client, question: Question, settings: Settings) -> str:
    """Use the Messages format of the Claude API.

    Sampling settings are left out, because current models refuse them.
    """
    payload: Json = {
        "model": settings.llm_model,
        "max_tokens": _MAX_TOKENS,
        "system": question.prompt,
        "messages": [{"role": "user", "content": question.text}],
        "output_config": {"format": {"type": "json_schema", "schema": question.schema}},
    }
    response = client.post(
        f"{settings.llm_endpoint().removesuffix('/v1')}/v1/messages",
        json=payload,
        headers={"x-api-key": settings.llm_api_key, "anthropic-version": _ANTHROPIC_VERSION},
    )
    _check_status(response)
    message = _Message.model_validate_json(response.content)
    if message.stop_reason in {"refusal", "max_tokens"}:
        raise LlmError(f"LLM stopped early: {message.stop_reason}")
    return "".join(block.text for block in message.content if block.type == "text")


def _check_status(response: httpx.Response) -> None:
    """Refuse any status but 200. The body can repeat the document, so it is not reported."""
    if response.status_code != 200:
        raise LlmError(f"LLM endpoint answered HTTP {response.status_code}")


_PROVIDERS: dict[str, Callable[[httpx.Client, Question, Settings], str]] = {
    "openai": _ask_openai,
    "anthropic": _ask_anthropic,
}
