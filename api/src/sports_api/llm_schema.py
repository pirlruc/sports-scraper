"""Strict Pydantic validation schemas for server-side LLM extractions."""

import re
from datetime import datetime
from typing import Annotated
from urllib.parse import urlparse

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from sports_api.attributes import TIMING_COMPANIES
from sports_api.httpclient_guard import host_is_denied, is_gdpr_path
from sports_api.textutil import EVENT_TYPES, normalize_name
from sports_api.urls import safe_http_url

SUB_DISCIPLINES = frozenset(
    {
        "road",
        "trail",
        "walk",
        "cross_country",
        "track",
        "ocr",
        "ultra_trail",
        "skyrunning",
        "vertical_km",
    }
)

_PHONE_RE = re.compile(r"(?:\+?351[\s.-]?)?\b(?:9[1236]\d|2\d{2})[\s.-]?\d{3}[\s.-]?\d{3}\b")


def scrub_pii(text: str, max_len: int = 400) -> str:
    """Strip email tokens and phone numbers from extracted prose.

    Args:
        text: Raw prose snippet.
        max_len: Maximum character length.

    Returns:
        Sanitized prose without email or phone tokens.
    """
    tokens = [tok for tok in text.split() if "@" not in tok]
    cleaned = _PHONE_RE.sub("[redacted]", " ".join(tokens)).strip()
    return cleaned[:max_len]


def _clean_url(value: str) -> str:
    """Validate an http/https URL and reject denied or GDPR paths."""
    checked = safe_http_url(value)
    if not checked:
        return ""
    parsed = urlparse(checked)
    if host_is_denied(parsed.hostname or "") or is_gdpr_path(parsed.path):
        return ""
    return checked


def _empty_windows() -> list["LlmWindowOut"]:
    """Return an empty typed window list."""
    return []


def _empty_distances() -> list["LlmDistanceOut"]:
    """Return an empty typed distance list."""
    return []


class LlmWindowOut(BaseModel):
    """Validated enrollment tier returned by an LLM."""

    model_config = ConfigDict(extra="forbid")

    phase_name: Annotated[str, Field(min_length=1, max_length=80)]
    opens_at: datetime
    closes_at: datetime
    price_cents: Annotated[int, Field(ge=0, le=500_000)]
    federated_price_cents: Annotated[int | None, Field(ge=0, le=500_000)] = None
    insurance_cents: Annotated[int | None, Field(ge=0, le=100_000)] = None


def _check_sub(value: str) -> str:
    """Validate non-empty sub_discipline."""
    if value not in SUB_DISCIPLINES:
        raise ValueError(f"unsupported sub_discipline: {value}")
    return value


def _check_opt_sub(value: str) -> str:
    """Validate optional sub_discipline."""
    if value and value not in SUB_DISCIPLINES:
        raise ValueError(f"unsupported sub_discipline: {value}")
    return value


def _check_opt_event_type(value: str) -> str:
    """Validate optional event_type."""
    if value and value not in EVENT_TYPES:
        raise ValueError(f"unsupported event_type: {value}")
    return value


def _known_timing(value: str) -> str:
    """Keep a known timing company. Any other text could name a person."""
    return TIMING_COMPANIES.get(normalize_name(value), "")


class LlmDistanceOut(BaseModel):
    """Validated distance record returned by an LLM."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(min_length=1, max_length=160)]
    distance_km: Annotated[float, Field(gt=0.0, le=500.0)]
    sub_discipline: Annotated[str, AfterValidator(_check_sub)] = "trail"
    elevation_gain_m: Annotated[int | None, Field(ge=0, le=25_000)] = None
    elevation_loss_m: Annotated[int | None, Field(ge=0, le=25_000)] = None
    cutoff_minutes: Annotated[int | None, Field(ge=1, le=10_000)] = None
    aid_stations_count: Annotated[int | None, Field(ge=0, le=100)] = None
    is_youth: bool = False
    min_age: Annotated[int | None, Field(ge=0, le=99)] = None
    itra_points: Annotated[int | None, Field(ge=0, le=6)] = None
    utmb_index_category: Annotated[str, Field(max_length=40)] = ""
    gpx_url: Annotated[str, AfterValidator(_clean_url)] = ""
    windows: Annotated[list[LlmWindowOut], Field(max_length=12)] = Field(
        default_factory=_empty_windows
    )


class LlmExtractionOut(BaseModel):
    """Validated structured extraction returned by a server-side LLM."""

    model_config = ConfigDict(extra="forbid")

    event_type: Annotated[str, AfterValidator(_check_opt_event_type)] = ""
    sub_discipline: Annotated[str, AfterValidator(_check_opt_sub)] = ""
    is_youth: bool = False
    edition_number: Annotated[int | None, Field(ge=1, le=999)] = None
    timing_provider: Annotated[str, AfterValidator(_known_timing)] = ""
    has_chip_timing: bool | None = None
    has_pacers: bool | None = None
    regulamento_url: Annotated[str, AfterValidator(_clean_url)] = ""
    guia_do_atleta_url: Annotated[str, AfterValidator(_clean_url)] = ""
    mandatory_gear_summary: Annotated[str, AfterValidator(scrub_pii)] = ""
    bib_pickup_info: Annotated[str, AfterValidator(scrub_pii)] = ""
    refund_transfer_policy: Annotated[str, AfterValidator(scrub_pii)] = ""
    distances: list[LlmDistanceOut] = Field(default_factory=_empty_distances, max_length=20)
