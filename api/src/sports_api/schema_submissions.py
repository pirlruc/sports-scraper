"""Typed HTTP responses and payloads for event changes and submissions."""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field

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
    # Where to read next, also after an empty page. Keep it instead of a timestamp.
    resume_cursor: str | None = None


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


class SubmissionPrefillIn(BaseModel):
    """The page of a race whose facts should fill the submission form."""

    url: Annotated[str, Field(max_length=2000)]


class SubmissionPrefillOut(BaseModel):
    """What the page says about its race. Nothing is stored.

    ``read_by`` is ``rules`` when the page itself was enough, or ``model`` when a language
    model found the day or the town, which the page then had to state.
    """

    name: str
    start_date: date
    end_date: date | None = None
    event_type: str
    sub_discipline: str
    region: str
    district: str
    municipality: str
    official_url: str
    registration_url: str
    regulamento_url: str
    guia_do_atleta_url: str
    read_by: str = "rules"
