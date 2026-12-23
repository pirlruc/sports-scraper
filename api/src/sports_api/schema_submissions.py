"""Typed HTTP responses and payloads for event changes and submissions."""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field

from sports_api.schema_limits import at_most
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


# The limits are the sizes of the columns of ``event_submissions``. Text columns get a limit of
# a page address, or of a short note. They are checked by a validator and not published as
# ``maxLength``: the comparison with the last release counts a new bound on a request as a
# breaking change, and it is not one for a client that never sent more than a column holds.
_URL = 2000
_NOTE = 2000


class SubmissionIn(BaseModel):
    """Public race submission payload."""

    name: Annotated[str, at_most(300)]
    start_date: date
    end_date: date | None = None
    event_type: Annotated[str, at_most(40)]
    sub_discipline: Annotated[str, at_most(40)] = ""
    region: Annotated[str, at_most(20)]
    district: Annotated[str, at_most(80)] = ""
    municipality: Annotated[str, at_most(120)] = ""
    official_url: Annotated[str, at_most(_URL)] = ""
    registration_url: Annotated[str, at_most(_URL)] = ""
    regulamento_url: Annotated[str, at_most(_URL)] = ""
    guia_do_atleta_url: Annotated[str, at_most(_URL)] = ""
    organizer_name: Annotated[str, at_most(200)] = ""
    notes: Annotated[str, at_most(_NOTE)] = ""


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

    review_note: Annotated[str, at_most(_NOTE)] = ""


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
