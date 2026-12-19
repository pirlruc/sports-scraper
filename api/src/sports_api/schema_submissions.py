"""Typed HTTP responses and payloads for event changes and submissions."""

from datetime import date

from pydantic import BaseModel

from sports_api.vocab import SubmissionStatusCode


class EventChangeOut(BaseModel):
    """One tracked change on an event."""

    id: str
    event_id: str
    change_type: str
    old_value: str
    new_value: str
    detected_at: str


class EventChangePageOut(BaseModel):
    """A cursor page of event changes."""

    items: list[EventChangeOut]
    next_cursor: str | None = None


class SubmissionIn(BaseModel):
    """Public race submission payload."""

    name: str
    start_date: date
    end_date: date | None = None
    event_type: str
    sub_discipline: str = ""
    region: str
    district: str = ""
    municipality: str = ""
    official_url: str = ""
    registration_url: str = ""
    regulamento_url: str = ""
    guia_do_atleta_url: str = ""
    organizer_name: str = ""
    notes: str = ""


class SubmissionOut(BaseModel):
    """Stored race submission."""

    id: str
    name: str
    start_date: str
    end_date: str | None = None
    event_type: str
    sub_discipline: str
    region: str
    status: SubmissionStatusCode
    district: str
    municipality: str
    official_url: str
    registration_url: str
    regulamento_url: str
    guia_do_atleta_url: str
    organizer_name: str
    notes: str
    review_note: str
    created_at: str
    reviewed_at: str | None = None
    approved_event_id: str | None = None


class SubmissionPageOut(BaseModel):
    """Recent submissions for operator review."""

    items: list[SubmissionOut]


class SubmissionReviewBody(BaseModel):
    """Optional operator note when approving or rejecting a submission."""

    review_note: str = ""
