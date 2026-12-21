"""Typed HTTP responses."""

from pydantic import BaseModel


class MunicipalityOut(BaseModel):
    """One municipality in the typeahead."""

    name: str
    district: str
    latitude: float
    longitude: float


class ErrorOut(BaseModel):
    """A stable error body."""

    code: str
    message: str


class DistanceOut(BaseModel):
    """One distance on an event card or detail page."""

    id: str
    name: str
    distance_km: float
    distance_bucket: str
    elevation_gain_m: int | None = None
    spots_remaining: int | None = None
    elevation_loss_m: int | None = None
    gpx_url: str = ""
    itra_points: int | None = None
    utmb_index_category: str = ""
    cutoff_minutes: int | None = None
    aid_stations_count: int | None = None
    sub_discipline: str | None = None
    results_url: str | None = None
    start_datetime: str | None = None
    max_altitude_m: int | None = None
    surface_type: str = "mixed"
    course_map_url: str = ""
    max_participants: int | None = None
    is_youth: bool = False
    min_age: int | None = None
    results_published_at: str | None = None
    is_active: bool = True


class WindowOut(BaseModel):
    """One priced registration phase."""

    id: str
    race_distance_id: str | None = None
    phase_name: str
    opens_at: str
    closes_at: str
    price_eur: str
    federated_price_cents: int | None = None
    insurance_cents: int | None = None


class ElevationOut(BaseModel):
    """At most 200 distance and elevation samples from a GPX track."""

    samples: list[tuple[float, float]]


class LogisticsOut(BaseModel):
    """Organiser logistics copied onto the event."""

    bib_pickup_info: str
    mandatory_gear_summary: str
    start_place: str = ""
    has_bag_drop: bool
    has_showers: bool
    has_shuttle: bool
    includes_post_race_meal: bool
    includes_tshirt: bool
    includes_medal: bool
    refund_transfer_policy: str
