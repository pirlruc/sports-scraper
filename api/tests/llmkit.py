"""A language model that answers from a list, for offline tests."""

import json
from collections.abc import Mapping
from datetime import datetime

import httpx
from pydantic import BaseModel
from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.llm import apply_reading, read_document
from sports_api.llm_profiles import ModelProfile, environment_profile
from sports_api.llm_wire import Json
from sports_api.models import Event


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
            "llm_default_provider": provider,
            "llm_default_base_url": ""
            if provider == "anthropic"
            else "https://llm.example.test/v1",
            "llm_default_model": model,
            "llm_default_api_key": "secret",
            "llm_default_daily_budget": budget,
        }
    )


def llm_profile(
    provider: str = "openai", *, model: str = "gpt-test", budget: int = 50
) -> ModelProfile:
    """Return the worker profile of a model that does not exist."""
    return environment_profile(llm_settings(provider, model=model, budget=budget), "worker")


def read_into(
    session: Session,
    event: Event,
    url: str,
    body: bytes,
    settings: Settings,
    *,
    transport: httpx.BaseTransport | None = None,
    now: datetime | None = None,
) -> bool:
    """Read a document and store it. Return whether it was read, and raise a failure."""
    reading = read_document(session, url, body, settings, transport=transport, now=now)
    if reading is None:
        return False
    apply_reading(session, event, reading)
    if reading.failure is not None:
        raise reading.failure
    return True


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
