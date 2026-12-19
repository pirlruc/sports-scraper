"""Typed HTTP responses. Optional fields stay unset until a later phase fills them."""

from sports_api.schema_bits import (
    DistanceOut,
    ElevationOut,
    ErrorOut,
    LogisticsOut,
    MunicipalityOut,
    WindowOut,
)
from sports_api.schema_enrollments import EnrollmentPageOut, EnrollmentRowOut
from sports_api.schema_events import (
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
    RunsPageOut,
    ScrapeRunOut,
)
from sports_api.schema_submissions import (
    EventChangeOut,
    EventChangePageOut,
    SubmissionIn,
    SubmissionOut,
    SubmissionPageOut,
    SubmissionReviewBody,
)

__all__ = [
    "DistanceOut",
    "ElevationOut",
    "EnrollmentPageOut",
    "EnrollmentRowOut",
    "ErrorOut",
    "EventChangeOut",
    "EventChangePageOut",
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
    "RunsPageOut",
    "ScrapeRunOut",
    "SubmissionIn",
    "SubmissionOut",
    "SubmissionPageOut",
    "SubmissionReviewBody",
    "WindowOut",
]
