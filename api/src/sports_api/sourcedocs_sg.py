"""StopAndGo calendar documents."""

from datetime import datetime

from pydantic import Field, TypeAdapter

from sports_api.sourcedocs_ld import _Ignore


class StopAndGoDistanceDoc(_Ignore):
    """One StopAndGo distance object."""

    name: str = ""
    km: float = 0
    sub_discipline: str = "road"
    elevation_gain_m: int | None = None
    gpx_url: str = ""
    spots_remaining: int | None = None
    phase_name: str = "Regular"
    price_cents: int | None = None
    opens_at: datetime | None = None
    closes_at: datetime | None = None


class StopAndGoEventDoc(_Ignore):
    """One StopAndGo event object."""

    id: str = ""
    url: str = ""
    name: str = ""
    date: str = ""
    sub_discipline: str = "road"
    event_type: str = "road_running"
    region: str = "mainland"
    municipality: str = ""
    district: str = ""
    registration_url: str = ""
    regulamento_url: str = ""
    results_url: str = ""
    organizer_name: str = ""
    description: str = ""
    distances: list[StopAndGoDistanceDoc | int | str] | str | None = None


class StopAndGoEventsDoc(_Ignore):
    """StopAndGo calendar document."""

    events: list[StopAndGoEventDoc] = Field(default_factory=list)


class StopAndGoResultDoc(_Ignore):
    """One StopAndGo leaderboard row."""

    bib: str = ""
    name: str = ""
    status: str = "finished"
    team: str = ""
    gender: str = ""
    category: str = ""
    rank: int | str | None = None
    time: str = ""
    distance: str = ""


class StopAndGoResultsDoc(_Ignore):
    """StopAndGo leaderboard document."""

    results: list[StopAndGoResultDoc] = Field(default_factory=list)


_STOPANDGO_EVENTS = TypeAdapter(StopAndGoEventsDoc)
_STOPANDGO_RESULTS = TypeAdapter(StopAndGoResultsDoc)
