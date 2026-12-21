"""Routes that correct one event, and that analyse its regulations."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Body, Query, Request

from sports_api.analysis import analyse_event
from sports_api.edits import edit_event, editable
from sports_api.guard import ApiKey, SessionDep, guard
from sports_api.review import review_list
from sports_api.runtime import current_settings
from sports_api.schema_edit import EventEdit
from sports_api.schema_edit_out import AnalysisOut, CapabilitiesOut, EventEditOut, ReviewPageOut
from sports_api.schemas import ErrorOut

# Part of ``admin_router``, which adds the errors that every operator route can give.
edit_router = APIRouter()


@edit_router.get("/api/v1/admin/capabilities", response_model=CapabilitiesOut)
def capabilities(request: Request, api_key: ApiKey = "") -> CapabilitiesOut:
    """Say what this server can do. The analysis needs a language model.

    Args:
        request: Incoming HTTP request.
        api_key: Operator key.

    Returns:
        The capabilities.
    """
    guard(request, api_key)
    return CapabilitiesOut(analysis=bool(current_settings().llm_in_use()))


@edit_router.get("/api/v1/admin/review", response_model=ReviewPageOut)
def races_to_review(
    session: SessionDep,
    request: Request,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    api_key: ApiKey = "",
) -> ReviewPageOut:
    """List upcoming races that lack distances or prices, or that a model filled.

    Args:
        session: Database session.
        request: Incoming HTTP request.
        limit: Most rows to return.
        api_key: Operator key.

    Returns:
        The soonest races first.
    """
    guard(request, api_key)
    return review_list(session, datetime.now(UTC).date(), limit)


@edit_router.get("/api/v1/admin/events/{event_id}", response_model=EventEditOut)
def editable_event(
    event_id: str, session: SessionDep, request: Request, api_key: ApiKey = ""
) -> EventEditOut:
    """Return an event as it can be corrected, with its locks.

    Args:
        event_id: Id or slug.
        session: Database session.
        request: Incoming HTTP request.
        api_key: Operator key.

    Returns:
        The stored values.
    """
    guard(request, api_key)
    return editable(session, event_id)


@edit_router.patch("/api/v1/admin/events/{event_id}", response_model=EventEditOut)
def correct_event(
    event_id: str, body: EventEdit, session: SessionDep, request: Request, api_key: ApiKey = ""
) -> EventEditOut:
    """Correct an event. A crawl no longer changes what was corrected.

    Args:
        event_id: Id or slug.
        body: Only the values to change.
        session: Database session.
        request: Incoming HTTP request.
        api_key: Operator key.

    Returns:
        The event after the edit.
    """
    guard(request, api_key)
    return edit_event(session, event_id, body)


@edit_router.post(
    "/api/v1/admin/events/{event_id}/analysis",
    response_model=AnalysisOut,
    response_model_exclude_unset=True,
    responses={502: {"model": ErrorOut}},
)
def analyse_regulations(
    event_id: str,
    session: SessionDep,
    request: Request,
    document: Annotated[bytes, Body(media_type="application/pdf")] = b"",
    api_key: ApiKey = "",
) -> AnalysisOut:
    """Read the regulations with the language model, and propose corrections.

    Nothing is stored, also not the document. Without a body, the stored link is read.

    Args:
        event_id: Id or slug.
        session: Database session.
        request: Incoming HTTP request.
        document: A PDF of at most 10 MB.
        api_key: Operator key.

    Returns:
        What differs from the stored event, in the shape of an edit.
    """
    guard(request, api_key)
    return analyse_event(session, event_id, document, current_settings())
