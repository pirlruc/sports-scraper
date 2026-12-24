"""Read, change, and try the model of each use."""

from datetime import UTC, datetime
from time import monotonic

import httpx
from pydantic import BaseModel, SecretStr
from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.llm import ask_about
from sports_api.llm_budget import calls_today
from sports_api.llm_profiles import (
    PUBLIC_ENDPOINTS,
    USES,
    ModelProfile,
    ModelUse,
    environment_profile,
    model_profile,
    purpose_of,
)
from sports_api.llm_transport import LlmBudgetError, LlmError
from sports_api.models_llm import LlmProfile
from sports_api.present import ApiError
from sports_api.schema_models import (
    ModelProfileEdit,
    ModelProfileOut,
    ModelProfilesOut,
    ModelTestOut,
    ProviderCode,
    ProviderOut,
)
from sports_api.settings_vault import seal, vault

# Suggestions. Any other model of the provider can be typed in.
_MODELS: dict[ProviderCode, list[str]] = {
    "gemini": ["gemini-3.1-flash-lite", "gemini-helium", "gemini-3.5-flash-lite"],
    "anthropic": ["claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6"],
    "openai": [],
}


class _Reply(BaseModel):
    """The smallest answer that shows that a model follows a schema."""

    town: str = ""


def profiles_out(session: Session, settings: Settings, now: datetime) -> ModelProfilesOut:
    """Describe the model of every use.

    Args:
        session: Open database session.
        settings: The environment.
        now: Current time.

    Returns:
        The profiles, without any key.
    """
    spent = calls_today(session, now.astimezone(UTC).date())
    return ModelProfilesOut(
        profiles=[_describe(session, settings, use, spent[use]) for use in USES],
        providers=[ProviderOut(code=code, models=names) for code, names in _MODELS.items()],
        can_store_keys=vault(settings.settings_key) is not None,
    )


def _describe(session: Session, settings: Settings, use: ModelUse, calls: int) -> ModelProfileOut:
    """Describe the model of one use."""
    profile = model_profile(session, settings, use)
    code = _code_of(profile.endpoint)
    set_at, unreadable = _stored_key(session.get(LlmProfile, use), profile)
    return ModelProfileOut(
        use=use,
        provider=code or ("anthropic" if profile.provider == "anthropic" else "openai"),
        model=profile.model,
        daily_budget=profile.daily_budget,
        calls_today=calls,
        ready=profile.ready,
        origin=profile.origin if profile.model else "none",
        key_origin=profile.key_origin,
        key_set_at=set_at,
        key_unreadable=unreadable,
        custom_endpoint=bool(profile.endpoint) and code is None,
    )


def _stored_key(row: LlmProfile | None, profile: ModelProfile) -> tuple[datetime | None, bool]:
    """Return when a key was stored, and whether this server cannot read it."""
    if row is None or not row.sealed_key:
        return None, False
    return row.key_set_at, profile.origin != "interface"


def _code_of(endpoint: str) -> ProviderCode | None:
    """Return the provider of a public address."""
    return next((code for code in _MODELS if PUBLIC_ENDPOINTS[code] == endpoint), None)


def choose_model(
    session: Session, settings: Settings, use: ModelUse, body: ModelProfileEdit, now: datetime
) -> None:
    """Store the choice of an operator. The next call uses it.

    Args:
        session: Open database session. It is committed.
        settings: The environment.
        use: What the model is for.
        body: The choice.
        now: Current time.

    Raises:
        ApiError: The server cannot store keys (409), or the provider has no key (409).
    """
    row = session.get(LlmProfile, use, with_for_update=True, populate_existing=True)
    if row is None:
        row = LlmProfile(use=use, provider=body.provider, model=body.model, sealed_key="")
        session.add(row)
    elif row.provider != body.provider:
        # A key never goes to another provider.
        row.sealed_key, row.key_set_at = "", None
    if body.api_key is not None:
        row.sealed_key, row.key_set_at = _sealed(settings, use, body.provider, body.api_key), now
    elif not row.sealed_key and not _environment_has_key(settings, use, body.provider):
        session.rollback()
        raise ApiError(409, "key_needed", "this provider needs a key")
    row.provider, row.model, row.daily_budget = body.provider, body.model, body.daily_budget
    row.updated_at = now
    session.commit()


def _sealed(settings: Settings, use: ModelUse, provider: str, key: SecretStr) -> str:
    """Encrypt a key, or say that the server cannot."""
    box = vault(settings.settings_key)
    if box is None:
        raise ApiError(409, "settings_key_missing", "SETTINGS_KEY is not set on the server")
    return seal(box, purpose_of(use, provider), key)


def _environment_has_key(settings: Settings, use: ModelUse, provider: str) -> bool:
    """Return whether the environment has a key for the public address of a provider."""
    known = environment_profile(settings, use)
    return known.key_origin != "none" and known.endpoint == PUBLIC_ENDPOINTS[provider]


def forget_model(session: Session, use: ModelUse) -> None:
    """Delete the choice of an operator and its key. The environment decides again.

    Args:
        session: Open database session. It is committed.
        use: What the model is for.
    """
    row = session.get(LlmProfile, use)
    if row is not None:
        session.delete(row)
        session.commit()


def try_model(
    session: Session,
    settings: Settings,
    use: ModelUse,
    transport: httpx.BaseTransport | None = None,
) -> ModelTestOut:
    """Ask the model of a use one small question. It spends one call of the budget.

    Args:
        session: Open database session.
        settings: The environment.
        use: What the model is for.
        transport: Optional transport for offline tests.

    Returns:
        The model and how long it took.

    Raises:
        ApiError: No model is configured (409), the budget is spent (429), or the call failed (502).
    """
    profile = model_profile(session, settings, use)
    if not profile.ready:
        raise ApiError(409, "model_off", "no language model is configured for this use")
    started = monotonic()
    prompt = "Answer with the town that the text names."
    try:
        ask_about(session, "A corrida parte de Faro.", prompt, _Reply, profile, transport=transport)
    except LlmBudgetError as exc:
        raise ApiError(429, "llm_budget", "the daily budget of the model is spent") from exc
    except LlmError as exc:
        raise ApiError(502, "llm_failed", str(exc)) from exc
    return ModelTestOut(model=profile.model, milliseconds=round((monotonic() - started) * 1000))
