"""Which model answers: the interface first, then the variables of the use, then the shared ones."""

from pydantic import SecretStr
from sqlalchemy.orm import Session

from profilekit import NOW, choice, shared_settings
from sports_api.llm_profiles import environment_profile, model_profile
from sports_api.model_choice import choose_model, forget_model, profiles_out
from sports_api.models_llm import LlmProfile


def test_every_use_starts_with_the_shared_variables() -> None:
    """One key and one model are enough for all three."""
    worker = environment_profile(shared_settings(), "worker")
    assert (worker.model, worker.key.get_secret_value(), worker.daily_budget) == (
        "shared-model",
        "shared-key",
        100,
    )
    assert worker.ready and worker.effort == "low" and worker.timeout > 60
    prefill = environment_profile(shared_settings(), "prefill")
    assert (prefill.daily_budget, prefill.timeout < 25) == (10, True)
    analysis = environment_profile(shared_settings(), "analysis")
    assert (analysis.effort, analysis.max_chars > worker.max_chars) == ("medium", True)


def test_a_use_can_have_its_own_variables() -> None:
    """The shared key never goes to another address, and neither does the shared model."""
    own = shared_settings(
        llm_regulamento_provider="anthropic",
        llm_regulamento_model="claude-sonnet-5-6",
        llm_regulamento_daily_budget=3,
    )
    analysis = environment_profile(own, "analysis")
    assert (analysis.endpoint, analysis.daily_budget) == ("https://api.anthropic.com", 3)
    assert not analysis.ready and analysis.key_origin == "none"
    assert environment_profile(own, "worker").model == "shared-model"
    ready = own.model_copy(update={"llm_regulamento_api_key": SecretStr("claude-key")})
    assert environment_profile(ready, "analysis").key.get_secret_value() == "claude-key"
    moved = shared_settings(
        llm_worker_base_url="https://other.example.test/v1", llm_worker_model="m"
    )
    assert not environment_profile(moved, "worker").ready
    same = shared_settings(llm_worker_provider="gemini", llm_worker_model="m")
    assert environment_profile(same, "worker").key.get_secret_value() == "shared-key"


def test_the_interface_comes_first(session: Session) -> None:
    """The key is stored encrypted, and only its own use changes."""
    settings = shared_settings()
    choose_model(session, settings, "worker", choice(), NOW)
    worker = model_profile(session, settings, "worker")
    assert (worker.endpoint, worker.model, worker.daily_budget) == (
        "https://api.anthropic.com",
        "chosen",
        7,
    )
    assert (worker.key.get_secret_value(), worker.origin) == ("typed-key-1", "interface")
    row = session.get_one(LlmProfile, "worker")
    assert "typed-key-1" not in row.sealed_key and row.key_set_at == NOW
    assert "typed-key-1" not in repr(worker)
    assert model_profile(session, settings, "analysis").model == "shared-model"
    forget_model(session, "worker")
    forget_model(session, "worker")
    assert model_profile(session, settings, "worker").model == "shared-model"


def test_a_custom_address_is_named_as_one(session: Session) -> None:
    """The interface cannot choose it, and says that the environment did."""
    custom = shared_settings(llm_default_base_url="https://gateway.example.test/v1")
    assert profiles_out(session, custom, NOW).profiles[0].custom_endpoint
    off = profiles_out(
        session, shared_settings(llm_default_model="", llm_default_api_key=""), NOW
    ).profiles[0]
    assert (off.ready, off.origin, off.key_origin) == (False, "none", "none")
