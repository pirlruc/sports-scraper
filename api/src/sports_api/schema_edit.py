"""Corrections of an event by an operator.

A field that is not sent is left alone. An empty text or a null clears a value.
"""

import uuid
from collections.abc import Callable, Iterable
from datetime import date, datetime, time
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from pydantic.config import JsonDict

from sports_api.attributes import TIMING_COMPANIES
from sports_api.llm_schema import SUB_DISCIPLINES
from sports_api.locks import LOCKS
from sports_api.vocab import EVENT_TYPE_CODES, _listed


def _one_of(codes: Iterable[str]) -> Callable[[str], str]:
    """Return a check that refuses any code outside a list."""
    known = frozenset(codes)

    def check(value: str) -> str:
        """Check."""
        if value not in known:
            raise ValueError("unknown code")
        return value

    return check


_REGIONS = ("mainland", "madeira", "azores")
_STATUSES = ("upcoming", "unconfirmed", "cancelled", "completed")
_TIMING = ("", *sorted(set(TIMING_COMPANIES.values())))
_SUBS = tuple(sorted(SUB_DISCIPLINES))
_LOCKS = tuple(sorted(LOCKS))

_check_types = _one_of(EVENT_TYPE_CODES)
_check_subs = _one_of(_SUBS)
_check_regions = _one_of(_REGIONS)
_check_statuses = _one_of(_STATUSES)
_check_timing = _one_of(_TIMING)
_check_locks = _one_of(_LOCKS)

EventType = Annotated[
    str,
    AfterValidator(_check_types),
    Field(json_schema_extra=_listed(EVENT_TYPE_CODES)),
]
SubDiscipline = Annotated[str, AfterValidator(_check_subs), Field(json_schema_extra=_listed(_SUBS))]
Region = Annotated[str, AfterValidator(_check_regions), Field(json_schema_extra=_listed(_REGIONS))]
Status = Annotated[
    str, AfterValidator(_check_statuses), Field(json_schema_extra=_listed(_STATUSES))
]
Timing = Annotated[str, AfterValidator(_check_timing), Field(json_schema_extra=_listed(_TIMING))]
LockCode = Annotated[str, AfterValidator(_check_locks), Field(json_schema_extra=_listed(_LOCKS))]

_Cents = Annotated[int, Field(ge=0, le=500_000)]
_Metres = Annotated[int | None, Field(ge=0, le=25_000)]
_Prose = Annotated[str, Field(max_length=2_000)]
_Link = Annotated[str, Field(max_length=2_000)]
_Circuit = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
MAX_CIRCUITS = 20
_MAX_DISTANCES = 40
_MAX_WINDOWS = 20


def _without_defaults(schema: JsonDict) -> None:
    """Hide the defaults. A client that sent them would overwrite what is stored."""
    fields = schema.get("properties")
    for field in fields.values() if isinstance(fields, dict) else ():
        if isinstance(field, dict):
            field.pop("default", None)


class EventFactsEdit(BaseModel):
    """Corrections of an event. Each one locks its field."""

    model_config = ConfigDict(extra="forbid", json_schema_extra=_without_defaults)

    name: Annotated[str, Field(min_length=3, max_length=300)] = ""
    event_type: EventType = "road"
    sub_discipline: SubDiscipline = "road"
    region: Region = "mainland"
    district: Annotated[str, Field(max_length=80)] = ""
    municipality: Annotated[str, Field(max_length=120)] = ""
    locality: Annotated[str, Field(max_length=120)] = ""
    start_date: date = date.min
    end_date: date | None = None
    start_time: time | None = None
    status: Status = "upcoming"
    organizer_name: Annotated[str, Field(max_length=200)] = ""
    official_url: _Link = ""
    registration_url: _Link = ""
    regulamento_url: _Link = ""
    guia_do_atleta_url: _Link = ""
    news_url: _Link = ""
    results_url: _Link = ""
    edition_number: Annotated[int | None, Field(ge=1, le=999)] = None
    timing_provider: Timing = ""
    has_chip_timing: bool | None = None
    has_pacers: bool | None = None
    is_youth: bool = False
    bib_pickup_info: _Prose = ""
    start_place: Annotated[str, Field(max_length=200)] = ""
    mandatory_gear_summary: _Prose = ""
    refund_transfer_policy: _Prose = ""
    has_bag_drop: bool = False
    has_showers: bool = False
    has_shuttle: bool = False
    includes_post_race_meal: bool = False
    includes_tshirt: bool = False
    includes_medal: bool = False
    circuits: Annotated[list[_Circuit], Field(max_length=MAX_CIRCUITS)] = Field(
        default_factory=list
    )


class DistanceFactsEdit(BaseModel):
    """Corrections of a distance. A new one needs a name and a length."""

    model_config = ConfigDict(extra="forbid", json_schema_extra=_without_defaults)

    name: Annotated[str, Field(min_length=1, max_length=110)] = ""
    distance_km: Annotated[float, Field(gt=0, le=500)] = 1
    sub_discipline: SubDiscipline = "road"
    is_active: bool = True
    is_youth: bool = False
    min_age: Annotated[int | None, Field(ge=0, le=99)] = None
    start_datetime: datetime | None = None
    elevation_gain_m: _Metres = None
    elevation_loss_m: _Metres = None
    cutoff_minutes: Annotated[int | None, Field(ge=1, le=10_000)] = None
    aid_stations_count: Annotated[int | None, Field(ge=0, le=100)] = None
    itra_points: Annotated[int | None, Field(ge=0, le=6)] = None
    max_participants: Annotated[int | None, Field(ge=0, le=100_000)] = None
    gpx_url: _Link = ""


class PhaseEdit(BaseModel):
    """One priced enrollment phase. Without an opening it is open from now on."""

    model_config = ConfigDict(extra="forbid", json_schema_extra=_without_defaults)

    phase_name: Annotated[str, Field(min_length=1, max_length=80)]
    opens_at: datetime | None = None
    closes_at: datetime
    price_cents: _Cents
    federated_price_cents: _Cents | None = None
    insurance_cents: _Cents | None = None

    @model_validator(mode="after")
    def _in_order(self) -> Self:
        """Refuse times without a zone, and a phase that closes before it opens."""
        if self.closes_at.tzinfo is None:
            raise ValueError("closes_at needs a time zone")
        if self.opens_at is not None and self.opens_at.tzinfo is None:
            raise ValueError("opens_at needs a time zone")
        if self.opens_at is not None and self.opens_at >= self.closes_at:
            raise ValueError("the phase closes before it opens")
        return self


class DistanceEdit(BaseModel):
    """One distance to correct, or to add when it has no id.

    The phases replace the stored ones. Without them, the stored ones stay.
    """

    model_config = ConfigDict(extra="forbid", json_schema_extra=_without_defaults)

    id: uuid.UUID | None = None
    facts: DistanceFactsEdit = DistanceFactsEdit()
    phases: Annotated[list[PhaseEdit] | None, Field(max_length=_MAX_WINDOWS)] = None
    unlock: bool = False


class EventProposal(BaseModel):
    """Corrections of one event that a model proposes. A proposal never unlocks a field."""

    model_config = ConfigDict(extra="forbid", json_schema_extra=_without_defaults)

    facts: EventFactsEdit = EventFactsEdit()
    distances: Annotated[list[DistanceEdit], Field(max_length=_MAX_DISTANCES)] = []


class EventEdit(EventProposal):
    """Corrections of one event. ``unlock`` lets the sources decide again."""

    unlock: list[LockCode] = []
