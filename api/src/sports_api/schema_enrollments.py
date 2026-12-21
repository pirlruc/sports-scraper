"""Typed HTTP responses for enrollment windows."""

from pydantic import BaseModel

from sports_api.schema_bits import WindowOut
from sports_api.vocab import EventTypeCode


class EnrollmentRowOut(WindowOut):
    """An enrollment window with what a list needs to show and link its event."""

    event_id: str
    name: str
    event_type: EventTypeCode
    slug: str = ""
    start_date: str = ""
    municipality: str = ""
    distance_name: str = ""


class EnrollmentPageOut(BaseModel):
    """Enrollment windows for the calendar page."""

    items: list[EnrollmentRowOut]
    next_cursor: str | None = None
    total: int | None = None
