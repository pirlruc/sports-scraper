"""Routes that let an operator correct the catalog."""

from fastapi import APIRouter

from sports_api.guard import GUARDED, SessionDep
from sports_api.matching import limits_from
from sports_api.merging import merge_events
from sports_api.models import Event
from sports_api.routes_edit import edit_router
from sports_api.routes_models import models_router
from sports_api.runtime import current_settings, current_time
from sports_api.schema_merge import (
    DismissBody,
    MergeBody,
    MergeOut,
    MergeSideOut,
    MergeSuggestionOut,
    MergeSuggestionsOut,
)
from sports_api.schemas import ErrorOut
from sports_api.suggestions import dismiss_pair, suggest_merges
from sports_api.urls import safe_http_url

admin_router = APIRouter(
    dependencies=GUARDED,
    responses={
        400: {"model": ErrorOut},
        401: {"model": ErrorOut},
        404: {"model": ErrorOut},
        409: {"model": ErrorOut},
        429: {"model": ErrorOut},
    },
)


@admin_router.get("/api/v1/admin/merge-suggestions", response_model=MergeSuggestionsOut)
def merge_suggestions(session: SessionDep) -> MergeSuggestionsOut:
    """List pairs of events that may be one race.

    Args:
        session: Database session.

    Returns:
        At most 200 pairs, the surest first.
    """
    found = suggest_merges(session, current_time().date(), limits_from(current_settings()))
    return MergeSuggestionsOut(
        items=[
            MergeSuggestionOut(
                keep=_side(item.keep, item.keep_sources),
                duplicate=_side(item.duplicate, item.duplicate_sources),
                score=item.score,
                strong=item.strong,
            )
            for item in found
        ]
    )


def _side(event: Event, sources: tuple[str, ...]) -> MergeSideOut:
    """Describe one event of a pair."""
    return MergeSideOut(
        id=str(event.id),
        slug=event.slug,
        name=event.title,
        start_date=event.start_date.isoformat(),
        municipality=event.municipality,
        event_type=event.event_type,
        organizer_name=event.organizer_name,
        official_url=safe_http_url(event.official_url) or None,
        sources=list(sources),
    )


@admin_router.post("/api/v1/admin/merge-suggestions/dismiss", status_code=204)
def dismiss_suggestion(body: DismissBody, session: SessionDep) -> None:
    """Say that two events are different races, so they are not suggested again.

    Args:
        body: The two events.
        session: Database session.
    """
    dismiss_pair(session, body.first_id, body.second_id)


@admin_router.post("/api/v1/admin/events/merge", response_model=MergeOut)
def merge_duplicate(body: MergeBody, session: SessionDep) -> MergeOut:
    """Merge a duplicate event into the one that is kept.

    The id and slug of the duplicate keep working. While a crawl runs the answer is 409.

    Args:
        body: Which event stays and which one goes.
        session: Database session.

    Returns:
        The kept event.
    """
    kept = merge_events(session, body.keep_id, body.duplicate_id)
    return MergeOut(event_id=str(kept.id), slug=kept.slug, source_count=kept.source_count)


admin_router.include_router(edit_router)
admin_router.include_router(models_router)
