"""The model of each use, as an operator sees and changes it. No answer holds a key."""

import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, SecretStr

from sports_api.llm_profiles import ModelUse, Origin

type ProviderCode = Literal["gemini", "anthropic", "openai"]

_KEY = re.compile(r"[\x21-\x7e]{8,400}")


def _a_key(value: SecretStr) -> SecretStr:
    """Refuse what cannot be a header value. The text does not repeat it."""
    if _KEY.fullmatch(value.get_secret_value()) is None:
        raise ValueError("a key has 8 to 400 printable characters and no spaces")
    return value


class ModelProfileOut(BaseModel):
    """The model of one use."""

    use: ModelUse
    provider: ProviderCode
    model: str
    daily_budget: int
    calls_today: int
    ready: bool
    # Where the model and the key come from.
    origin: Origin
    key_origin: Origin
    key_set_at: datetime | None = None
    # A stored key that this server cannot decrypt. The environment is in use instead.
    key_unreadable: bool = False
    # The environment names an address of its own, which the interface cannot choose.
    custom_endpoint: bool = False


class ProviderOut(BaseModel):
    """A provider that can be chosen, with models that were checked."""

    code: ProviderCode
    models: list[str]


class ModelProfilesOut(BaseModel):
    """The model of every use."""

    profiles: list[ModelProfileOut]
    providers: list[ProviderOut]
    # False without SETTINGS_KEY.
    can_store_keys: bool


class ModelProfileEdit(BaseModel):
    """A new choice for one use. Without a key, the stored one stays if the provider does."""

    model_config = ConfigDict(extra="forbid")

    provider: ProviderCode
    model: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}$")]
    daily_budget: Annotated[int, Field(ge=0, le=10_000)]
    api_key: Annotated[SecretStr, AfterValidator(_a_key)] | None = None


class ModelTestOut(BaseModel):
    """The model answered."""

    model: str
    milliseconds: int
