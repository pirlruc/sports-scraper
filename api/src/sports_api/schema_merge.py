"""Payloads for merging duplicate events."""

import uuid

from pydantic import BaseModel

from sports_api.vocab import EventTypeCode


class MergeBody(BaseModel):
    """Which event stays and which one goes."""

    keep_id: uuid.UUID
    duplicate_id: uuid.UUID


class DismissBody(BaseModel):
    """Two events that are different races."""

    first_id: uuid.UUID
    second_id: uuid.UUID


class MergeOut(BaseModel):
    """The event that was kept."""

    event_id: str
    slug: str
    source_count: int


class MergeSideOut(BaseModel):
    """What an operator needs to compare one event with another."""

    id: str
    slug: str
    name: str
    start_date: str
    municipality: str
    event_type: EventTypeCode
    organizer_name: str
    official_url: str | None = None
    sources: list[str]


class MergeSuggestionOut(BaseModel):
    """Two events that may be one race. ``keep`` is only the proposal."""

    keep: MergeSideOut
    duplicate: MergeSideOut
    score: int
    strong: bool


class MergeSuggestionsOut(BaseModel):
    """Pairs to judge, the surest first."""

    items: list[MergeSuggestionOut]
