"""Typed HTTP responses."""

from pydantic import BaseModel, ConfigDict, Field

from sports_api.schema_bits import DistanceOut, LogisticsOut, WindowOut
from sports_api.vocab import (
    CertificationCode,
    CompetitionCode,
    EnrollmentCode,
    EventTypeCode,
    RegionCode,
)


class EventSummaryOut(BaseModel):
    """One row in the event list."""

    model_config = ConfigDict(extra="ignore")

    id: str
    slug: str
    name: str
    event_type: EventTypeCode
    sub_discipline: str
    region: RegionCode
    district: str
    municipality: str
    locality: str = ""
    latitude: float | None = None
    longitude: float | None = None
    start_date: str
    end_date: str | None = None
    status: str
    enrollment_status: EnrollmentCode
    enrollment_closes_at: str | None = None
    certifications: list[CertificationCode] = Field(default_factory=list)
    competitions: list[CompetitionCode] = Field(default_factory=list)
    circuits: list[str] = Field(default_factory=list)
    edition_number: int | None = None
    organizer_slug: str | None = None
    timing_provider: str | None = None
    has_chip_timing: bool | None = None
    has_pacers: bool | None = None
    start_time: str | None = None
    price_min_eur: str | None = None
    price_max_eur: str | None = None
    registration_url: str | None = None
    official_url: str | None = None
    results_url: str | None = None
    guia_do_atleta_url: str | None = None
    news_url: str | None = None
    results_published_at: str | None = None
    coords_precision: str = "none"
    series_key: str = ""
    distance_from_km: float | None = None
    distances: list[DistanceOut] | None = None


class EventDetailOut(EventSummaryOut):
    """An event with distances, windows, and logistics."""

    distances: list[DistanceOut]
    enrollment_windows: list[WindowOut]
    regulamento_url: str
    logistics: LogisticsOut
    series: list[str] | None = None
    sources: list[str] | None = None
    ics_url: str | None = None


class EventPageOut(BaseModel):
    """A keyset page of events."""

    items: list[EventSummaryOut]
    next_cursor: str | None = None
    total: int | None = None
