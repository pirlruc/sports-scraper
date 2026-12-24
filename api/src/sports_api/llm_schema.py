"""What a language model may say about a race. Unknown fields and codes are dropped."""

import re
from datetime import datetime, time
from typing import Annotated, Self
from urllib.parse import urlparse

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    OnErrorOmit,
    WithJsonSchema,
    model_validator,
)

from sports_api.adapters_races import LISBON
from sports_api.attributes import TIMING_COMPANIES
from sports_api.httpclient_guard import host_is_denied, is_gdpr_path
from sports_api.llm_evidence import QUOTED_FACTS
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

_TYPES = frozenset(EVENT_TYPES)
# Length of the name column of a distance.
NAME_LENGTH = 120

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


def _code(value: str, known: frozenset[str]) -> str:
    """Keep a known code. Any other answer is no answer."""
    return value if value in known else ""


def _known_sub(value: str) -> str:
    """Keep a known sub-discipline."""
    return _code(value, SUB_DISCIPLINES)


def _known_type(value: str) -> str:
    """Keep a known event type."""
    return _code(value, _TYPES)


def _known_timing(value: str) -> str:
    """Keep a known timing company. Any other text could name a person."""
    return TIMING_COMPANIES.get(normalize_name(value), "")


def _known_edition(value: int | None) -> int | None:
    """Keep an edition that can be one."""
    return value if value is not None and 1 <= value <= 999 else None


def _in_lisbon(value: datetime | None) -> datetime | None:
    """Read a time without a zone as Lisbon time."""
    return value.replace(tzinfo=LISBON) if value is not None and value.tzinfo is None else value


def _closing(value: datetime) -> datetime:
    """Read a closing day without a time as the end of that day."""
    if value.tzinfo is None and value.time() == time.min:
        value = datetime.combine(value.date(), time(23, 59, 59))
    return value if value.tzinfo is not None else value.replace(tzinfo=LISBON)


def _place(value: str) -> str:
    """Keep a short place without contacts."""
    return scrub_pii(" ".join(value.split()), 200)


def _one_line(value: str) -> str:
    """Cut a name to the length of its column."""
    return " ".join(value.split())[:NAME_LENGTH].strip()


def _title(value: str) -> str:
    """Cut the name of a race to the length of its column."""
    return " ".join(value.split())[:300].strip()


def _six(value: list[str]) -> list[str]:
    """Keep the first circuits."""
    return value[:6]


_Circuit = Annotated[str, AfterValidator(_one_line), Field(min_length=3, max_length=80)]


type _Codes = dict[str, str | list[str]]


def _codes(known: frozenset[str]) -> _Codes:
    """Tell the model which codes exist. An empty text means that none fits."""
    return {"type": "string", "enum": ["", *sorted(known)]}


_Quote = Annotated[str, Field(max_length=400)]


class LlmEvidenceOut(BaseModel):
    """The words of the document that state one fact of the event."""

    model_config = ConfigDict(extra="ignore")

    field: Annotated[str, WithJsonSchema(_codes(QUOTED_FACTS))]
    quote: _Quote


def _empty_evidence() -> list[LlmEvidenceOut]:
    """Return an empty typed evidence list."""
    return []


class LlmWindowOut(BaseModel):
    """Enrollment phase that a model read."""

    model_config = ConfigDict(extra="ignore")

    evidence: _Quote = ""
    phase_name: Annotated[str, Field(min_length=1, max_length=80)]
    opens_at: Annotated[datetime | None, AfterValidator(_in_lisbon)] = None
    closes_at: Annotated[datetime, AfterValidator(_closing)]
    price_cents: Annotated[int, Field(ge=0, le=500_000)]
    federated_price_cents: Annotated[int | None, Field(ge=0, le=500_000)] = None
    insurance_cents: Annotated[int | None, Field(ge=0, le=100_000)] = None

    @model_validator(mode="after")
    def _opens_first(self) -> Self:
        """Refuse a phase that closes before it opens."""
        if self.opens_at is not None and self.opens_at >= self.closes_at:
            raise ValueError("the phase closes before it opens")
        return self


def _empty_windows() -> list[LlmWindowOut]:
    """Return an empty typed window list."""
    return []


def _twelve(value: list[LlmWindowOut]) -> list[LlmWindowOut]:
    """Keep the first phases."""
    return value[:12]


class LlmDistanceOut(BaseModel):
    """Distance that a model read. A phase that is not valid is left out."""

    model_config = ConfigDict(extra="ignore")

    evidence: _Quote = ""
    name: Annotated[str, AfterValidator(_one_line), Field(min_length=1)]
    distance_km: Annotated[float, Field(gt=0.0, le=500.0)]
    sub_discipline: Annotated[
        str, AfterValidator(_known_sub), WithJsonSchema(_codes(SUB_DISCIPLINES))
    ] = ""
    elevation_gain_m: Annotated[int | None, Field(ge=0, le=25_000)] = None
    elevation_loss_m: Annotated[int | None, Field(ge=0, le=25_000)] = None
    cutoff_minutes: Annotated[int | None, Field(ge=1, le=10_000)] = None
    aid_stations_count: Annotated[int | None, Field(ge=0, le=100)] = None
    is_youth: bool = False
    min_age: Annotated[int | None, Field(ge=0, le=99)] = None
    itra_points: Annotated[int | None, Field(ge=0, le=6)] = None
    utmb_index_category: Annotated[str, Field(max_length=40)] = ""
    gpx_url: Annotated[str, AfterValidator(_clean_url)] = ""
    windows: Annotated[list[OnErrorOmit[LlmWindowOut]], AfterValidator(_twelve)] = Field(
        default_factory=_empty_windows
    )


def _empty_distances() -> list[LlmDistanceOut]:
    """Return an empty typed distance list."""
    return []


def _twenty(value: list[LlmDistanceOut]) -> list[LlmDistanceOut]:
    """Keep the first distances."""
    return value[:20]


class LlmExtractionOut(BaseModel):
    """Facts that a model read. One wrong distance does not cost the others."""

    model_config = ConfigDict(extra="ignore")

    display_name: Annotated[str, AfterValidator(_title)] = ""
    locality: Annotated[str, AfterValidator(_one_line)] = ""
    circuits: Annotated[list[OnErrorOmit[_Circuit]], AfterValidator(_six)] = Field(
        default_factory=list[str]
    )
    event_type: Annotated[str, AfterValidator(_known_type), WithJsonSchema(_codes(_TYPES))] = ""
    sub_discipline: Annotated[
        str, AfterValidator(_known_sub), WithJsonSchema(_codes(SUB_DISCIPLINES))
    ] = ""
    is_youth: bool = False
    edition_number: Annotated[int | None, AfterValidator(_known_edition)] = None
    timing_provider: Annotated[str, AfterValidator(_known_timing)] = ""
    has_chip_timing: bool | None = None
    has_pacers: bool | None = None
    regulamento_url: Annotated[str, AfterValidator(_clean_url)] = ""
    guia_do_atleta_url: Annotated[str, AfterValidator(_clean_url)] = ""
    start_place: Annotated[str, AfterValidator(_place)] = ""
    mandatory_gear_summary: Annotated[str, AfterValidator(scrub_pii)] = ""
    bib_pickup_info: Annotated[str, AfterValidator(scrub_pii)] = ""
    refund_transfer_policy: Annotated[str, AfterValidator(scrub_pii)] = ""
    distances: Annotated[list[OnErrorOmit[LlmDistanceOut]], AfterValidator(_twenty)] = Field(
        default_factory=_empty_distances
    )
    evidence: list[OnErrorOmit[LlmEvidenceOut]] = Field(default_factory=_empty_evidence)

    def quotes(self) -> dict[str, str]:
        """Return the quote of each fact.

        Returns:
            Quotes by fact.
        """
        return {item.field: item.quote for item in self.evidence}
