"""The names of the model variables, and the ones they had before 1.8.0."""

import pytest

from sports_api.config import Settings
from sports_api.llm_profiles import environment_profile


def test_the_names_before_1_8_0_still_count(monkeypatch: pytest.MonkeyPatch) -> None:
    """An .env of an earlier release keeps its models. A new name wins, unless it is empty."""
    old = {
        "LLM_PROVIDER": "gemini",
        "LLM_MODEL": "old-shared",
        "LLM_API_KEY": "old-key",
        "LLM_DAILY_BUDGET": "9",
        "LLM_ANALYSIS_PROVIDER": "anthropic",
        "LLM_ANALYSIS_MODEL": "old-claude",
        "LLM_ANALYSIS_API_KEY": "old-claude-key",
    }
    for name, value in old.items():
        monkeypatch.setenv(name, value)
    worker = environment_profile(Settings(), "worker")
    assert (worker.model, worker.key.get_secret_value()) == ("old-shared", "old-key")
    assert (worker.provider, worker.daily_budget) == ("gemini", 9)
    analysis = environment_profile(Settings(), "analysis")
    assert (analysis.model, analysis.key.get_secret_value()) == ("old-claude", "old-claude-key")
    monkeypatch.setenv("LLM_DEFAULT_MODEL", "new-shared")
    monkeypatch.setenv("LLM_REGULAMENTO_MODEL", "")
    assert environment_profile(Settings(), "worker").model == "new-shared"
    assert environment_profile(Settings(), "analysis").model == "old-claude"


def test_only_the_regulamento_can_have_a_key() -> None:
    """Its key serves no other use, so the crawler and the pre-fill stay off."""
    only = Settings.model_validate(
        {
            "llm_regulamento_provider": "anthropic",
            "llm_regulamento_model": "claude-sonnet-5-6",
            "llm_regulamento_api_key": "claude-key",
        }
    )
    assert environment_profile(only, "analysis").ready
    assert not environment_profile(only, "worker").ready
    assert not environment_profile(only, "prefill").ready
