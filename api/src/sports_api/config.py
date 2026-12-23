"""Process settings. The API key is never logged."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


# `openssl rand -base64 24` gives 32. A shorter key can be guessed from outside.
MIN_KEY_LENGTH = 24


class Settings(BaseSettings):
    """Runtime configuration loaded from the environment."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://sports:sports@127.0.0.1:54330/sports"
    api_key: str = ""
    environment: str = "production"
    cors_origins: str = "http://127.0.0.1:5173"
    cache_dir: Path = Path(".cache")
    http_delay_seconds: float = 3.0
    sync_interval_hours: int = Field(default=48, ge=24)
    schedule_enabled: bool = True
    refresh_interval_hours: int = Field(default=24, ge=1)
    local_publish: bool = False
    bind_host: str = "127.0.0.1"
    llm_provider: Literal["openai", "anthropic"] = "openai"
    llm_base_url: str = ""
    llm_model: str = ""
    llm_api_key: str = ""
    llm_daily_budget: int = 100
    # The public pre-fill has its own, small budget. A visitor cannot spend the operator's.
    llm_prefill_daily_budget: int = Field(default=10, ge=0)
    llm_max_chars: int = 16_000
    llm_analysis_max_chars: int = 60_000
    # The worker fills empty facts with the model only when this is on.
    llm_worker: bool = False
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

    def llm_endpoint(self) -> str:
        """Return the address of the language model.

        Returns:
            The configured address without a final slash, or the public one of Anthropic.
        """
        public = "https://api.anthropic.com" if self.llm_provider == "anthropic" else ""
        return (self.llm_base_url or public).rstrip("/")

    def llm_in_use(self) -> str:
        """Return the model that answers.

        Returns:
            Its name, or an empty string when the address, the name, or the key is missing.
        """
        ready = self.llm_endpoint() and self.llm_model and self.llm_api_key
        return self.llm_model if ready else ""

    def llm_for_worker(self) -> str:
        """Return the model that the worker may ask.

        Returns:
            Its name, or an empty string when the switch is off or the model is missing.
        """
        return self.llm_in_use() if self.llm_worker else ""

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
    """Refuse a missing, placeholder, or short API key, and an undocumented public bind.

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
