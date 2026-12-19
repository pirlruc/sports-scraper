"""Typed HTTP responses for enrollment windows."""

from pydantic import BaseModel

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
