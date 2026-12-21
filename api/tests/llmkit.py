"""A language model that answers from a list, for offline tests."""

import json
from collections.abc import Mapping

import httpx
from pydantic import BaseModel

from sports_api.llm_wire import Json
from sports_api.settings import Settings


class Town(BaseModel):
    """An answer with a required and an optional field."""

    title: str = ""
    size: int | None = None


def llm_settings(
    provider: str = "openai", *, model: str = "gpt-test", budget: int = 50
) -> Settings:
    """Return settings with a model that does not exist."""
    return Settings.model_validate(
        {
            "api_key": "test-api-key-0123456789",
            "llm_provider": provider,
            "llm_base_url": "" if provider == "anthropic" else "https://llm.example.test/v1",
            "llm_model": model,
            "llm_api_key": "secret",
            "llm_daily_budget": budget,
            "llm_worker": True,
        }
    )


def chat(answer: Mapping[str, Json]) -> httpx.Response:
    """Return a chat completion."""
    text = json.dumps(answer)
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


class FakeService:
    """Answers with the given responses, and then keeps repeating the last one."""

    def __init__(self, *answers: httpx.Response) -> None:
        """Store the answers."""
        self.answers = list(answers)
        self.requests: list[httpx.Request] = []

    @property
    def transport(self) -> httpx.MockTransport:
        """Return the transport that reaches this service."""
        return httpx.MockTransport(self._answer)

    def _answer(self, request: httpx.Request) -> httpx.Response:
        """Return the next answer."""
        self.requests.append(request)
        turn = min(len(self.requests), len(self.answers)) - 1
        return httpx.Response(self.answers[turn].status_code, content=self.answers[turn].content)
