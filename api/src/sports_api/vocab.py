"""Code lists of the public contract.

The OpenAPI document publishes them, so a client that forgets a label does not build. They
describe the output and do not validate it: an old row with a retired code is still served.
"""

from typing import Annotated

from pydantic import Field, JsonValue

from sports_api.adapters_types import DISCOVERY_ID, SOURCE_IDS


def _listed(values: tuple[str, ...]) -> dict[str, JsonValue]:
    """Return the schema extra that lists the codes of a field."""
    return {"enum": list(values)}


EVENT_TYPE_CODES = ("road", "trail", "walk", "cross_country", "track", "ocr")
REGION_CODES = ("mainland", "madeira", "azores")
ENROLLMENT_CODES = (
    "open",
    "opening_soon",
    "closing_soon",
    "sold_out",
    "upcoming",
    "unconfirmed",
    "cancelled",
    "completed",
)
CERTIFICATION_CODES = ("ATRP", "FPA_certified", "World_Athletics", "UTMB_Index", "ITRA")
COMPETITION_CODES = (
    "fpa_national_trail_ultra_endurance",
    "fpa_national_trail_ultra",
    "fpa_national_trail",
    "fpa_national_marathon",
    "fpa_national_half_marathon",
    "fpa_national_road",
    "fpa_national_cross_country",
    "atrp_national_trail_ultra_endurance",
    "atrp_national_trail_ultra",
    "atrp_national_trail",
    "regional_championship",
    "regional_circuit",
)
JOB_STATUS_CODES = ("queued", "running", "done", "error")
JOB_KIND_CODES = ("full", "source", "events", "refresh")
RUN_STATUS_CODES = ("running", "success", "warning", "skipped", "error", "failed")
# Why search discovery turned a page down.
REJECTION_CODES = (
    "bad_url",
    "denied",
    "tier_1b_off",
    "personal_path",
    "own_adapter",
    "not_organizer",
    "known",
    "examined",
    "refused",
    "fetch_failed",
    "not_html",
    "listing",
    "not_race",
    "no_date",
    "ambiguous_date",
    "past",
    "no_municipality",
    "foreign",
    "low_confidence",
    "duplicate",
    "error",
)
SUBMISSION_STATUS_CODES = ("pending", "approved", "rejected")

EventTypeCode = Annotated[str, Field(json_schema_extra=_listed(EVENT_TYPE_CODES))]
RegionCode = Annotated[str, Field(json_schema_extra=_listed(REGION_CODES))]
EnrollmentCode = Annotated[str, Field(json_schema_extra=_listed(ENROLLMENT_CODES))]
CertificationCode = Annotated[str, Field(json_schema_extra=_listed(CERTIFICATION_CODES))]
CompetitionCode = Annotated[str, Field(json_schema_extra=_listed(COMPETITION_CODES))]
JobStatusCode = Annotated[str, Field(json_schema_extra=_listed(JOB_STATUS_CODES))]
JobKindCode = Annotated[str, Field(json_schema_extra=_listed(JOB_KIND_CODES))]
RunStatusCode = Annotated[str, Field(json_schema_extra=_listed(RUN_STATUS_CODES))]
RejectionCode = Annotated[str, Field(json_schema_extra=_listed(REJECTION_CODES))]
SubmissionStatusCode = Annotated[str, Field(json_schema_extra=_listed(SUBMISSION_STATUS_CODES))]
# Discovery is not a calendar: its runs have their own list, with their own counters.
CALENDAR_IDS = tuple(code for code in SOURCE_IDS if code != DISCOVERY_ID)
SourceCode = Annotated[str, Field(json_schema_extra=_listed(CALENDAR_IDS))]
