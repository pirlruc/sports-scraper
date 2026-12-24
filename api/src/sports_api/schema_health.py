"""Typed HTTP responses."""

from pydantic import BaseModel, Field

from sports_api.vocab import JobKindCode, JobStatusCode, RejectionCode, RunStatusCode, SourceCode


class SourceHealthOut(BaseModel):
    """The latest successful scrape for one source."""

    last_success: str
    events_seen: int
    events_new: int = 0
    raw_cards_found: int = 0
    pages_fetched: int = 0


class HealthOut(BaseModel):
    """Database reachability and the latest successful scrape per source."""

    database: str
    adapters: dict[str, str]
    events_total: int | None = None
    last_full_sync: str | None = None
    sources: dict[str, SourceHealthOut] = Field(default_factory=dict)


class JobOut(BaseModel):
    """A queued sync job."""

    job_id: str


class JobStateOut(BaseModel):
    """One sync job and its current state."""

    id: str
    kind: JobKindCode
    source_id: str
    status: JobStatusCode
    error: str
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None


class JobsPageOut(BaseModel):
    """Recent sync jobs for the operator."""

    items: list[JobStateOut]


class ScrapeRunOut(BaseModel):
    """One scrape run and its recorded errors."""

    id: str
    source_id: SourceCode
    started_at: str
    finished_at: str | None = None
    status: RunStatusCode
    error_summary: str
    events_seen: int
    events_new: int
    raw_cards_found: int = 0
    pages_fetched: int = 0
    errors: list[str] = Field(default_factory=list)


class RunsPageOut(BaseModel):
    """Recent scrape runs for the operator."""

    items: list[ScrapeRunOut]


class RejectionOut(BaseModel):
    """How many pages search discovery turned down for one reason."""

    reason: RejectionCode
    pages: int


class DiscoveryRunOut(BaseModel):
    """One search discovery run: what it found, read, and turned down."""

    id: str
    started_at: str
    finished_at: str | None = None
    status: RunStatusCode
    error_summary: str
    queries_used: int
    candidates: int
    pages_fetched: int
    events_seen: int
    events_new: int
    rejected: list[RejectionOut]
    errors: list[str]


class DiscoveryRunsPageOut(BaseModel):
    """Recent search discovery runs for the operator."""

    items: list[DiscoveryRunOut]


class FacetCountOut(BaseModel):
    """One facet bucket and its count."""

    key: str
    count: int


class FacetsOut(BaseModel):
    """Counts that drive filter badges. Filled by the explorer API."""

    total: int = 0
    missing_coordinates: int = 0
    event_type: list[FacetCountOut] = Field(default_factory=list)
    district: list[FacetCountOut] = Field(default_factory=list)
    distance_bucket: list[FacetCountOut] = Field(default_factory=list)
    month: list[FacetCountOut] = Field(default_factory=list)
    region: list[FacetCountOut] = Field(default_factory=list)
    circuit: list[FacetCountOut] = Field(default_factory=list)
