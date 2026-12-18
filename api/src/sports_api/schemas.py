"""Typed HTTP responses. Optional fields stay unset until a later phase fills them."""

from sports_api.schema_bits import (
    DistanceOut,
    ElevationOut,
    ErrorOut,
    LogisticsOut,
    MunicipalityOut,
    WindowOut,
)
from sports_api.schema_events import (
    EnrollmentPageOut,
    EnrollmentRowOut,
    EventDetailOut,
    EventPageOut,
    EventSummaryOut,
)
from sports_api.schema_health import (
    FacetCountOut,
    FacetsOut,
    HealthOut,
    JobOut,
    JobsPageOut,
    JobStateOut,
)

__all__ = [
    "DistanceOut",
    "ElevationOut",
    "EnrollmentPageOut",
    "EnrollmentRowOut",
    "ErrorOut",
    "EventDetailOut",
    "EventPageOut",
    "EventSummaryOut",
    "FacetCountOut",
    "FacetsOut",
    "HealthOut",
    "JobOut",
    "JobStateOut",
    "JobsPageOut",
    "LogisticsOut",
    "MunicipalityOut",
    "WindowOut",
]
