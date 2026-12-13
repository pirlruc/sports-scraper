"""HTTP routes for the versioned API."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.icsfeed import enrollment_ics, events_ics
from sports_api.matching import refresh_links
from sports_api.models import ScrapeRun, SyncJob, TrackedEntity
from sports_api.present import (
    ApiError,
    SyncBody,
    TrackedBody,
    _event_detail,
    _event_or_404,
    _event_summary,
    _filters,
    _require_key,
)
from sports_api.present_results import (
    _filter_results,
    _result_dict,
    _search_results,
)
from sports_api.present_tracked import (
    _enrollment_pairs,
    _enrollment_rows,
    _tracked_dict,
    _tracked_summary,
)
from sports_api.queries import EventFilters, list_events

router = APIRouter()


def open_session(request: Request) -> Iterator[Session]:
    """Yield a database session for one request.

    Args:
        request: Incoming request. The app stores the session factory.

    Yields:
        An open session.
    """
    session = request.app.state.sessions()
    try:
        yield session
    finally:
        session.close()


def _guard(request: Request, api_key: str = Header(alias="X-API-Key")) -> None:
    """Guard."""
    _require_key(request.app, api_key)


@router.get("/api/v1/health")
def health(session: Session = Depends(open_session)) -> dict[str, object]:
    """Report database reachability and the last successful scrape per source.

    Args:
        session: Database session.

    Returns:
        Health payload.
    """
    session.execute(select(1))
    runs = session.scalars(select(ScrapeRun).order_by(ScrapeRun.started_at.desc())).all()
    latest: dict[str, str] = {}
    for run in runs:
        if run.source_id not in latest and run.status == "success":
            finished = run.finished_at.isoformat() if run.finished_at else ""
            latest[run.source_id] = finished
    return {"database": "ok", "adapters": latest}


@router.get("/api/v1/events")
def events(
    session: Session = Depends(open_session),
    filters: EventFilters = Depends(_filters),
) -> dict[str, object]:
    """List events that match the filters.

    Args:
        session: Database session.
        filters: Query filters.

    Returns:
        A page of events.
    """
    try:
        rows, cursor = list_events(session, filters, datetime.now(UTC))
    except ValueError as exc:
        raise ApiError(400, "bad_cursor", "cursor is invalid") from exc
    items = [_event_summary(session, row) for row in rows]
    return {"items": items, "next_cursor": cursor}


@router.get("/api/v1/events/{event_id}")
def event_detail(event_id: str, session: Session = Depends(open_session)) -> dict[str, object]:
    """Return one event with distances, windows, and stats.

    Args:
        event_id: UUID or slug.
        session: Database session.

    Returns:
        The event document.
    """
    return _event_detail(session, _event_or_404(session, event_id))


@router.get("/api/v1/calendar/enrollments")
def enrollments(session: Session = Depends(open_session)) -> dict[str, object]:
    """List enrollment windows.

    Args:
        session: Database session.

    Returns:
        Enrollment rows.
    """
    return {"items": _enrollment_rows(session)}


@router.get("/api/v1/calendar/enrollments.ics")
def enrollments_ics(session: Session = Depends(open_session)) -> Response:
    """Return enrollment deadlines as an iCalendar document.

    Args:
        session: Database session.

    Returns:
        A calendar response.
    """
    body = enrollment_ics(_enrollment_pairs(session))
    return Response(content=body, media_type="text/calendar")


@router.get("/api/v1/calendar/events.ics")
def events_feed(
    session: Session = Depends(open_session),
    filters: EventFilters = Depends(_filters),
) -> Response:
    """Return race dates as an iCalendar document.

    Args:
        session: Database session.
        filters: The same filters as the event list.

    Returns:
        A calendar response.
    """
    rows, _cursor = list_events(session, filters, datetime.now(UTC))
    return Response(content=events_ics(rows), media_type="text/calendar")


@router.get("/api/v1/events/{event_id}/results")
def event_results(
    event_id: str,
    session: Session = Depends(open_session),
    race_distance_id: uuid.UUID | None = None,
    athlete: str = "",
    team: str = "",
    gender: str = "",
    category: str = "",
    status: str = "",
    limit: int = 50,
) -> dict[str, object]:
    """List results for one event.

    Args:
        event_id: UUID or slug.
        session: Database session.
        race_distance_id: Optional distance filter.
        athlete: Athlete name fragment.
        team: Team name fragment.
        gender: Gender code.
        category: Age category.
        status: Result status.
        limit: Page size, capped at 200.

    Returns:
        Result rows.
    """
    event = _event_or_404(session, event_id)
    rows = _filter_results(
        session,
        event.id,
        race_distance_id,
        athlete,
        team,
        gender,
        category,
        status,
    )
    return {"items": [_result_dict(row) for row in rows[: min(limit, 200)]]}


@router.get("/api/v1/results/search")
def search_results(
    session: Session = Depends(open_session),
    athlete_name: str = "",
    team_name: str = "",
    limit: int = 50,
) -> dict[str, object]:
    """Search results by athlete or team.

    Args:
        session: Database session.
        athlete_name: Athlete fragment.
        team_name: Team fragment.
        limit: Page size, capped at 200.

    Returns:
        Matching result rows.
    """
    rows = _search_results(session, athlete_name, team_name)
    capped = rows[: min(limit, 200)]
    return {"items": [_result_dict(row) for row in capped]}


@router.get("/api/v1/tracked", dependencies=[Depends(_guard)])
def list_tracked(session: Session = Depends(open_session)) -> dict[str, object]:
    """List watchlist entities.

    Args:
        session: Database session.

    Returns:
        Tracked entities.
    """
    rows = session.scalars(select(TrackedEntity).order_by(TrackedEntity.created_at)).all()
    return {"items": [_tracked_dict(row) for row in rows]}


@router.post("/api/v1/tracked", status_code=201, dependencies=[Depends(_guard)])
def create_tracked(
    body: TrackedBody,
    request: Request,
    session: Session = Depends(open_session),
) -> dict[str, object]:
    """Add a watchlist entity and rebuild links.

    Args:
        body: Entity fields.
        request: Used to read settings.
        session: Database session.

    Returns:
        The stored entity.
    """
    row = TrackedEntity(
        entity_type=body.entity_type,
        display_name=body.display_name,
        aliases=body.aliases,
        notes=body.notes,
    )
    session.add(row)
    session.commit()
    refresh_links(session, request.app.state.settings)
    session.commit()
    return _tracked_dict(row)


@router.patch("/api/v1/tracked/{entity_id}", dependencies=[Depends(_guard)])
def update_tracked(
    entity_id: uuid.UUID,
    body: TrackedBody,
    request: Request,
    session: Session = Depends(open_session),
) -> dict[str, object]:
    """Replace a watchlist entity and rebuild links.

    Args:
        entity_id: Entity UUID.
        body: Replacement fields.
        request: Used to read settings.
        session: Database session.

    Returns:
        The updated entity.
    """
    row = session.get(TrackedEntity, entity_id)
    if row is None:
        raise ApiError(404, "not_found", "tracked entity was not found")
    row.entity_type = body.entity_type
    row.display_name = body.display_name
    row.aliases = body.aliases
    row.notes = body.notes
    session.commit()
    refresh_links(session, request.app.state.settings)
    session.commit()
    return _tracked_dict(row)


@router.delete("/api/v1/tracked/{entity_id}", status_code=204, dependencies=[Depends(_guard)])
def delete_tracked(
    entity_id: uuid.UUID,
    session: Session = Depends(open_session),
) -> Response:
    """Delete a watchlist entity.

    Args:
        entity_id: Entity UUID.
        session: Database session.

    Returns:
        An empty response.
    """
    row = session.get(TrackedEntity, entity_id)
    if row is None:
        raise ApiError(404, "not_found", "tracked entity was not found")
    session.delete(row)
    session.commit()
    return Response(status_code=204)


@router.get("/api/v1/tracked/{entity_id}/results", dependencies=[Depends(_guard)])
def tracked_results(
    entity_id: uuid.UUID,
    session: Session = Depends(open_session),
) -> dict[str, object]:
    """Return linked results and the cross-event summary.

    Args:
        entity_id: Entity UUID.
        session: Database session.

    Returns:
        Summary payload.
    """
    row = session.get(TrackedEntity, entity_id)
    if row is None:
        raise ApiError(404, "not_found", "tracked entity was not found")
    return _tracked_summary(session, row)


@router.post("/api/v1/admin/sync", status_code=202, dependencies=[Depends(_guard)])
def admin_sync(body: SyncBody, session: Session = Depends(open_session)) -> dict[str, str]:
    """Queue a sync job.

    Args:
        body: Job kind and optional source or event.
        session: Database session.

    Returns:
        The queued job id.
    """
    job = SyncJob(
        kind=body.kind,
        source_id=body.source_id,
        event_id=body.event_id,
        status="queued",
    )
    session.add(job)
    session.commit()
    return {"job_id": str(job.id)}
