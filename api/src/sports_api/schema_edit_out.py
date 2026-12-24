"""An event as an operator can correct it, and what a model proposes."""

import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict

from sports_api.schema_edit import EventProposal
from sports_api.vocab import EventTypeCode, RegionCode


class EventFacts(BaseModel):
    """Facts of an event that an operator can correct, as they are stored."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    event_type: EventTypeCode
    sub_discipline: str
    start_date: date
    end_date: date | None
    start_time: time | None
    municipality: str
    locality: str
    district: str
    region: RegionCode
    status: str
    organizer_name: str
    official_url: str
    registration_url: str
    regulamento_url: str
    guia_do_atleta_url: str
    news_url: str
    results_url: str
    edition_number: int | None
    timing_provider: str
    has_chip_timing: bool | None
    has_pacers: bool | None
    is_youth: bool
    bib_pickup_info: str
    start_place: str
    mandatory_gear_summary: str
    refund_transfer_policy: str
    has_shuttle: bool
    includes_medal: bool
    includes_post_race_meal: bool
    has_bag_drop: bool
    has_showers: bool
    includes_tshirt: bool
    circuits: list[str]


class DistanceFacts(BaseModel):
    """Facts of a distance that an operator can correct, as they are stored."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    distance_km: float
    sub_discipline: str
    is_active: bool
    is_youth: bool
    min_age: int | None
    start_datetime: datetime | None
    elevation_gain_m: int | None
    elevation_loss_m: int | None
    cutoff_minutes: int | None
    aid_stations_count: int | None
    itra_points: int | None
    max_participants: int | None
    gpx_url: str


class PhaseFacts(BaseModel):
    """One priced enrollment phase, as it is stored."""

    model_config = ConfigDict(from_attributes=True)

    phase_name: str
    opens_at: datetime
    closes_at: datetime
    price_cents: int
    federated_price_cents: int | None
    insurance_cents: int | None


class DistanceEditOut(BaseModel):
    """A stored distance, also one that is switched off."""

    id: uuid.UUID
    is_locked: bool
    facts: DistanceFacts
    phases: list[PhaseFacts]


class EventEditOut(BaseModel):
    """An event as the operator can correct it."""

    id: uuid.UUID
    slug: str
    locked_fields: list[str]
    facts: EventFacts
    distances: list[DistanceEditOut]


class AnalysisOut(BaseModel):
    """What a model read in the regulations. Nothing is stored.

    The proposal has only what differs from the stored event. Send the accepted part back
    as an edit.
    """

    model: str
    truncated: bool
    proposal: EventProposal
    evidence: dict[str, str] = {}
    distance_evidence: list[str] = []


class ReviewItemOut(BaseModel):
    """An upcoming race to look at.

    ``missing`` names what it lacks: distances, prices, start_place, or regulation. ``model``
    names the model that filled some of its facts.
    """

    id: uuid.UUID
    slug: str
    name: str
    start_date: date
    municipality: str
    missing: list[str]
    model: str


class ReviewPageOut(BaseModel):
    """The soonest races to look at, and how many there are."""

    items: list[ReviewItemOut]
    total: int


class CapabilitiesOut(BaseModel):
    """What this server can do for an operator."""

    analysis: bool
