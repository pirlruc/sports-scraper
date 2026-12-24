"""Process settings. The API key is never logged."""

from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from sports_api.settings_vault import vault

# `openssl rand -base64 24` gives 32. A shorter key can be guessed from outside.
MIN_KEY_LENGTH = 24

type EnvProvider = Literal["openai", "anthropic", "gemini"]


def _renamed(name: str, old: str) -> AliasChoices:
    """Read a variable by its name, or by the one it had before 1.8.0."""
    return AliasChoices(name, old)


class Settings(BaseSettings):
    """Runtime configuration loaded from the environment."""

    # Compose passes a variable that is not set as an empty text.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    # Both hold a secret, so neither is in the printed settings.
    database_url: str = Field(
        default="postgresql+psycopg://sports:sports@127.0.0.1:54330/sports", repr=False
    )
    api_key: str = Field(default="", repr=False)
    environment: str = "production"
    cors_origins: str = "http://127.0.0.1:5173"
    cache_dir: Path = Path(".cache")
    http_delay_seconds: float = 3.0
    sync_interval_hours: int = Field(default=48, ge=24)
    schedule_enabled: bool = True
    refresh_interval_hours: int = Field(default=24, ge=1)
    local_publish: bool = False
    bind_host: str = "127.0.0.1"
    # LLM_DEFAULT_* serves every use without its own. /ops can replace both.
    llm_default_provider: EnvProvider = Field(
        default="openai", validation_alias=_renamed("llm_default_provider", "llm_provider")
    )
    llm_default_base_url: str = Field(
        default="", validation_alias=_renamed("llm_default_base_url", "llm_base_url")
    )
    llm_default_model: str = Field(
        default="", validation_alias=_renamed("llm_default_model", "llm_model")
    )
    llm_default_api_key: SecretStr = Field(
        default=SecretStr(""), validation_alias=_renamed("llm_default_api_key", "llm_api_key")
    )
    llm_default_daily_budget: int = Field(
        default=100, ge=0, validation_alias=_renamed("llm_default_daily_budget", "llm_daily_budget")
    )
    llm_worker_provider: EnvProvider | None = None
    llm_worker_base_url: str = ""
    llm_worker_model: str = ""
    llm_worker_api_key: SecretStr = SecretStr("")
    llm_worker_daily_budget: int | None = Field(default=None, ge=0)
    llm_regulamento_provider: EnvProvider | None = Field(
        default=None, validation_alias=_renamed("llm_regulamento_provider", "llm_analysis_provider")
    )
    llm_regulamento_base_url: str = Field(
        default="", validation_alias=_renamed("llm_regulamento_base_url", "llm_analysis_base_url")
    )
    llm_regulamento_model: str = Field(
        default="", validation_alias=_renamed("llm_regulamento_model", "llm_analysis_model")
    )
    llm_regulamento_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=_renamed("llm_regulamento_api_key", "llm_analysis_api_key"),
    )
    llm_regulamento_daily_budget: int | None = Field(
        default=None,
        ge=0,
        validation_alias=_renamed("llm_regulamento_daily_budget", "llm_analysis_daily_budget"),
    )
    llm_prefill_provider: EnvProvider | None = None
    llm_prefill_base_url: str = ""
    llm_prefill_model: str = ""
    llm_prefill_api_key: SecretStr = SecretStr("")
    # A visitor spends this one, so it is small and never falls back to the shared budget.
    llm_prefill_daily_budget: int = Field(default=10, ge=0)
    llm_max_chars: int = 16_000
    llm_regulamento_max_chars: int = Field(
        default=60_000,
        validation_alias=_renamed("llm_regulamento_max_chars", "llm_analysis_max_chars"),
    )
    # Encrypts the model keys that an operator stores in /ops.
    settings_key: SecretStr = SecretStr("")
    scraper_private_noncommercial: bool = False
    fuzzy_link_threshold: int = 90
    fuzzy_suggest_threshold: int = 80
    page_cap: int = Field(default=20, ge=1)
    detail_page_cap: int = Field(default=60, ge=0)
    body_limit_bytes: int = Field(default=2_000_000)
    search_provider: Literal["tavily", "brave"] = "tavily"
    search_api_key: SecretStr = SecretStr("")
    search_max_queries_per_day: int = Field(default=20, ge=0, le=100)
    search_max_urls_per_run: int = Field(default=40, ge=0, le=200)
    search_min_confidence: int = Field(default=6, ge=1, le=10)
    seed_demo: bool = False

    def origin_list(self) -> list[str]:
        """Return configured browser origins.

        Returns:
            Origins that may call the API from a browser.
        """
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


def load_settings() -> Settings:
    """Load settings from the environment.

    Returns:
        The process settings.
    """
    return Settings()


def validate_settings(settings: Settings) -> None:
    """Refuse a missing, placeholder, or short key, and an undocumented public bind.

    Args:
        settings: Settings about to start a process.

    Raises:
        SystemExit: The process must not start.
    """
    if settings.api_key in {"", "change-me"}:
        raise SystemExit("API_KEY must be set to a value other than change-me")
    if len(settings.api_key) < MIN_KEY_LENGTH:
        raise SystemExit(f"API_KEY must have at least {MIN_KEY_LENGTH} characters")
    if settings.bind_host != "127.0.0.1" and not settings.local_publish:
        raise SystemExit("BIND_HOST other than loopback requires LOCAL_PUBLISH=1")
    try:
        vault(settings.settings_key)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
