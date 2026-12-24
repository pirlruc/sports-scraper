"""An environment with one shared model, and a choice of the operator."""

from datetime import UTC, datetime

from cryptography.fernet import Fernet

from sports_api.config import Settings
from sports_api.llm_profiles import PUBLIC_ENDPOINTS
from sports_api.schema_models import ModelProfileEdit

NOW = datetime(2026, 12, 24, 9, tzinfo=UTC)
VAULT = Fernet.generate_key().decode()
GEMINI = PUBLIC_ENDPOINTS["gemini"]


def shared_settings(**values: object) -> Settings:
    """Return an environment that shares one Gemini model, as before the profiles."""
    shared: dict[str, object] = {
        "api_key": "test-api-key-0123456789ab",
        "llm_default_base_url": f"{GEMINI}/",
        "llm_default_model": "shared-model",
        "llm_default_api_key": "shared-key",
        "settings_key": VAULT,
    }
    return Settings.model_validate(shared | values)


def choice(provider: str = "anthropic", key: str | None = "typed-key-1") -> ModelProfileEdit:
    """Return a choice of the operator."""
    return ModelProfileEdit.model_validate(
        {"provider": provider, "model": "chosen", "daily_budget": 7, "api_key": key}
    )
