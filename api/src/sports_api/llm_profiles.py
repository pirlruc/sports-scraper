"""Which model answers for each use: the worker, the analysis of the operator, and the pre-fill.

The choice of an operator in the database comes first, then the variables of the use
(``LLM_WORKER_*``, ``LLM_REGULAMENTO_*``, ``LLM_PREFILL_*``), then ``LLM_DEFAULT_*``. It is read
for each call, so a change needs no restart. A key only ever goes to the
address that it was given for.
"""

from dataclasses import dataclass, field
from typing import Literal

from pydantic import SecretStr
from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.models_llm import LlmProfile
from sports_api.settings_vault import unseal, vault

type ModelUse = Literal["worker", "analysis", "prefill"]
type Origin = Literal["interface", "environment", "none"]

USES: tuple[ModelUse, ...] = ("worker", "analysis", "prefill")
# The only addresses that an operator can choose. A custom one needs the environment.
PUBLIC_ENDPOINTS = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "anthropic": "https://api.anthropic.com",
    "openai": "https://api.openai.com/v1",
}
# A model that thinks first needs longer than a web page does. The pre-fill has a person waiting.
_TIMEOUT = 120.0
_PREFILL_TIMEOUT = 20.0


@dataclass(frozen=True)
class ModelProfile:
    """The model of one use, with its key, limits, and address."""

    use: ModelUse
    provider: str
    endpoint: str
    model: str
    key: SecretStr = field(repr=False)
    daily_budget: int
    max_chars: int
    origin: Origin = "environment"
    key_origin: Origin = "environment"

    @property
    def ready(self) -> bool:
        """Whether the use can ask a model."""
        return bool(self.endpoint and self.model and self.key.get_secret_value())

    @property
    def effort(self) -> str:
        """How long the model may think. The regulations are long, and few."""
        return "medium" if self.use == "analysis" else "low"

    @property
    def timeout(self) -> float:
        """Seconds to wait for an answer."""
        return _PREFILL_TIMEOUT if self.use == "prefill" else _TIMEOUT


@dataclass(frozen=True)
class _Given:
    """What the environment says for one use."""

    provider: str | None
    base_url: str
    model: str
    key: SecretStr
    budget: int | None


def model_profile(session: Session, settings: Settings, use: ModelUse) -> ModelProfile:
    """Return the model of a use.

    Args:
        session: Open database session.
        settings: The environment.
        use: What the model is for.

    Returns:
        The profile. It is not ``ready`` when nothing usable is configured.
    """
    fallback = environment_profile(settings, use)
    row = session.get(LlmProfile, use, populate_existing=True)
    if row is None:
        return fallback
    endpoint = PUBLIC_ENDPOINTS[row.provider]
    key, origin = _key_of(row, settings), "interface"
    if key is None and row.sealed_key:
        # The key was stored under another SETTINGS_KEY.
        return fallback
    if key is None:
        key, origin = _same_address(fallback, endpoint), "environment"
    return ModelProfile(
        use=use,
        provider=row.provider,
        endpoint=endpoint,
        model=row.model,
        key=key,
        daily_budget=row.daily_budget,
        max_chars=fallback.max_chars,
        origin="interface",
        key_origin=_origin(key, origin),
    )


def environment_profile(settings: Settings, use: ModelUse) -> ModelProfile:
    """Return what the environment says about a use.

    Args:
        settings: The environment.
        use: What the model is for.

    Returns:
        The profile. The shared model and key count only at the shared address.
    """
    own = _given(settings, use)
    provider = own.provider or settings.llm_default_provider
    endpoint = _own_address(settings, own, provider)
    same = endpoint == _address(settings.llm_default_provider, settings.llm_default_base_url)
    key = own.key if own.key.get_secret_value() or not same else settings.llm_default_api_key
    return ModelProfile(
        use=use,
        provider=provider,
        endpoint=endpoint,
        model=own.model or (settings.llm_default_model if same else ""),
        key=key,
        daily_budget=settings.llm_default_daily_budget if own.budget is None else own.budget,
        max_chars=(
            settings.llm_regulamento_max_chars if use == "analysis" else settings.llm_max_chars
        ),
        key_origin=_origin(key, "environment"),
    )


def purpose_of(use: str, provider: str) -> str:
    """Name what a stored key is for.

    Args:
        use: Use of the model.
        provider: Provider that the key belongs to.

    Returns:
        The purpose for ``seal`` and ``unseal``.
    """
    return f"{use}:{provider}"


def _key_of(row: LlmProfile, settings: Settings) -> SecretStr | None:
    """Decrypt the key of a row. None when it has none, or when it cannot be read."""
    if not row.sealed_key:
        return None
    return unseal(vault(settings.settings_key), purpose_of(row.use, row.provider), row.sealed_key)


def _same_address(profile: ModelProfile, endpoint: str) -> SecretStr:
    """Return the key of the environment, if it belongs to an address."""
    return profile.key if profile.endpoint == endpoint else SecretStr("")


def _origin(key: SecretStr, origin: str) -> Origin:
    """Say where a key comes from."""
    if not key.get_secret_value():
        return "none"
    return "interface" if origin == "interface" else "environment"


def _own_address(settings: Settings, own: _Given, provider: str) -> str:
    """Return the address of a use. It inherits the shared one from the same provider only."""
    inherited = settings.llm_default_base_url if provider == settings.llm_default_provider else ""
    return _address(provider, own.base_url or inherited)


def _address(provider: str, base_url: str) -> str:
    """Return the address of a provider. The openai format needs one, as many servers use it."""
    public = "" if provider == "openai" else PUBLIC_ENDPOINTS[provider]
    return (base_url or public).rstrip("/")


def _given(settings: Settings, use: ModelUse) -> _Given:
    """Collect the variables of one use."""
    if use == "worker":
        return _Given(
            settings.llm_worker_provider,
            settings.llm_worker_base_url,
            settings.llm_worker_model,
            settings.llm_worker_api_key,
            settings.llm_worker_daily_budget,
        )
    if use == "analysis":
        return _Given(
            settings.llm_regulamento_provider,
            settings.llm_regulamento_base_url,
            settings.llm_regulamento_model,
            settings.llm_regulamento_api_key,
            settings.llm_regulamento_daily_budget,
        )
    return _Given(
        settings.llm_prefill_provider,
        settings.llm_prefill_base_url,
        settings.llm_prefill_model,
        settings.llm_prefill_api_key,
        settings.llm_prefill_daily_budget,
    )
