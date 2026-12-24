"""A stored key is read only by the server that sealed it, and only for its use."""

import pytest
from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from profilekit import NOW, VAULT, choice, shared_settings
from sports_api.config import validate_settings
from sports_api.llm_profiles import model_profile
from sports_api.model_choice import choose_model, profiles_out
from sports_api.models_llm import LlmProfile
from sports_api.present import ApiError


def test_another_provider_needs_another_key(session: Session) -> None:
    """A key of one provider is never sent to the next one."""
    settings = shared_settings()
    choose_model(session, settings, "worker", choice(), NOW)
    with pytest.raises(ApiError) as caught:
        choose_model(session, settings, "worker", choice("openai", None), NOW)
    assert caught.value.code == "key_needed"
    assert model_profile(session, settings, "worker").provider == "anthropic"
    choose_model(session, settings, "worker", choice("anthropic", None), NOW)
    assert model_profile(session, settings, "worker").key.get_secret_value() == "typed-key-1"
    # The environment has a key for Gemini, and the stored one of Claude goes.
    choose_model(session, settings, "worker", choice("gemini", None), NOW)
    gemini = model_profile(session, settings, "worker")
    assert (gemini.key.get_secret_value(), gemini.key_origin) == ("shared-key", "environment")
    assert session.get_one(LlmProfile, "worker").sealed_key == ""


def test_a_server_without_a_settings_key_stores_no_key(session: Session) -> None:
    """It can still choose a model for the key of the environment."""
    settings = shared_settings(settings_key="")
    with pytest.raises(ApiError) as caught:
        choose_model(session, settings, "worker", choice(), NOW)
    assert caught.value.code == "settings_key_missing"
    session.rollback()
    choose_model(session, settings, "worker", choice("gemini", None), NOW)
    assert model_profile(session, settings, "worker").ready
    assert not profiles_out(session, settings, NOW).can_store_keys


def test_a_replaced_settings_key_falls_back_to_the_environment(session: Session) -> None:
    """The page says that the key cannot be read. Two keys at once read both."""
    choose_model(session, shared_settings(), "worker", choice(), NOW)
    fresh = Fernet.generate_key().decode()
    lost = shared_settings(settings_key=fresh)
    assert model_profile(session, lost, "worker").model == "shared-model"
    worker = profiles_out(session, lost, NOW).profiles[0]
    assert (worker.key_unreadable, worker.origin) == (True, "environment")
    rotated = shared_settings(settings_key=f"{fresh}, {VAULT}")
    assert model_profile(session, rotated, "worker").model == "chosen"


def test_a_row_copied_to_another_use_is_not_read(session: Session) -> None:
    """The purpose is part of what is encrypted."""
    settings = shared_settings()
    choose_model(session, settings, "worker", choice(), NOW)
    stolen = session.get_one(LlmProfile, "worker").sealed_key
    session.add(
        LlmProfile(
            use="prefill", provider="anthropic", model="m", sealed_key=stolen, daily_budget=1
        )
    )
    session.commit()
    assert model_profile(session, settings, "prefill").model == "shared-model"


def test_a_settings_key_that_is_none_stops_the_start() -> None:
    """The message does not repeat it."""
    with pytest.raises(SystemExit) as caught:
        validate_settings(shared_settings(settings_key="not-a-key"))
    assert "SETTINGS_KEY" in str(caught.value) and "not-a-key" not in str(caught.value)
    validate_settings(shared_settings())
