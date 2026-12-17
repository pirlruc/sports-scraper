"""Typed HTTP responses."""

from pydantic import BaseModel, Field

from sports_api.schema_bits import WindowOut


class EnrollmentRowOut(WindowOut):
    """An enrollment window joined to its event name."""

    event_id: str
    name: str


class EnrollmentPageOut(BaseModel):
    """Enrollment windows for the calendar page."""

    items: list[EnrollmentRowOut]
    next_cursor: str | None = None
    total: int | None = None


class ResultOut(BaseModel):
    """One stored result row. Written by the future athlete component."""

    id: str
    event_id: str
    race_distance_id: str
    bib_number: str
    athlete_name: str
    team_name: str
    gender: str
    age_category: str
    overall_rank: int | None = None
    gender_rank: int | None = None
    category_rank: int | None = None
    finish_time_seconds: int | None = None
    pace_sec_per_km: int | None = None
    status: str


class ResultPageOut(BaseModel):
    """A page of result rows."""

    items: list[ResultOut]
    next_cursor: str | None = None
    total: int | None = None


class TrackedOut(BaseModel):
    """A watchlist entity."""

    id: str
    entity_type: str
    display_name: str
    aliases: list[str] = Field(default_factory=list)
    notes: str = ""


class TrackedPageOut(BaseModel):
    """Watchlist entities."""

    items: list[TrackedOut]


class TrackedSummaryOut(BaseModel):
    """Linked results and totals for one watchlist entity."""

    entity: TrackedOut
    results: list[ResultOut]
    races_completed: int
    total_km: float
    total_elevation_gain_m: int
    podiums: int
    average_pace_sec_per_km: int | None = None
