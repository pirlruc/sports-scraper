"""The test of a model, and the log, never show a key."""

import httpx
import pytest
from callapi import BodyValue
from llmkit import FakeService, chat, llm_settings
from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.logging import REDACTED, redact
from sports_api.model_choice import try_model
from sports_api.present import ApiError

KEY = "sk-very-secret-key"
URL = "/api/v1/admin/models"
BODY: dict[str, BodyValue] = {
    "provider": "anthropic",
    "model": "claude-haiku-5-5",
    "daily_budget": 9,
    "api_key": KEY,
}


def test_the_test_button_says_what_happened(session: Session) -> None:
    """One call of the budget, and the reason when it fails."""
    with pytest.raises(ApiError) as off:
        try_model(session, Settings(api_key="test-api-key-0123456789ab"), "worker")
    assert off.value.code == "model_off"
    good = try_model(
        session, llm_settings(), "worker", FakeService(chat({"town": "Faro"})).transport
    )
    assert good.model == "gpt-test" and good.milliseconds >= 0
    refused = FakeService(httpx.Response(401, content=KEY.encode()))
    with pytest.raises(ApiError) as caught:
        try_model(session, llm_settings(), "worker", refused.transport)
    assert (caught.value.status_code, KEY in caught.value.message) == (502, False)
    assert "401" in caught.value.message
    with pytest.raises(ApiError) as spent:
        try_model(session, llm_settings(budget=0), "worker")
    assert spent.value.code == "llm_budget"


def test_the_log_hides_every_key() -> None:
    """Each variable that holds one is on the list."""
    names = (
        "llm_default_api_key",
        "llm_worker_api_key",
        "llm_regulamento_api_key",
        "llm_prefill_api_key",
        "llm_api_key",
        "llm_analysis_api_key",
        "settings_key",
    )
    cleaned = redact(None, "info", dict.fromkeys(names, KEY))
    assert set(cleaned.values()) == {REDACTED}
