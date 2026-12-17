"""HTTP routes for the versioned API."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.elevation import elevation_response
from sports_api.enrollments import enrollment_pairs, list_enrollments
from sports_api.gazetteer import search
from sports_api.health import health_report
from sports_api.icsfeed import enrollment_ics, events_ics
from sports_api.matching import refresh_links
from sports_api.models import SyncJob, TrackedEntity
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
from sports_api.present_links import calendar_events, events_for_ids
from sports_api.present_results import (
    _filter_results,
    _result_out,
    _search_results,
)
from sports_api.present_tracked import (
    _tracked_out,
    _tracked_summary,
)
from sports_api.queries import EventFilters, count_events, km_between, list_events, origin
from sports_api.queries_facets import event_facets
from sports_api.runtime import current_settings, open_session
from sports_api.schemas import (
    ElevationOut,
    EnrollmentPageOut,
    ErrorOut,
    EventDetailOut,
    EventPageOut,
    FacetsOut,
    HealthOut,
    JobOut,
    JobsPageOut,
    JobStateOut,
    MunicipalityOut,
    ResultPageOut,
    TrackedOut,
    TrackedPageOut,
    TrackedSummaryOut,
)

router = APIRouter(
    responses={
        400: {"model": ErrorOut},
        401: {"model": ErrorOut},
        404: {"model": ErrorOut},
    },
)

SessionDep = Annotated[Session, Depends(open_session)]
NameQuery = Annotated[str, Query(max_length=80)]
FiltersDep = Annotated[EventFilters, Depends(_filters)]
ApiKey = Annotated[str, Header(alias="X-API-Key")]
LimitQuery = Annotated[int, Query(le=200)]


def _guard(api_key: ApiKey = "") -> None:
    """Guard."""
    _require_key(api_key)


@router.get("/api/v1/geo/municipalities", response_model=list[MunicipalityOut])
def municipalities(q: NameQuery = "") -> list[MunicipalityOut]:
    """Return municipality centroids whose name contains the query.

    Args:
        q: Typeahead text. Empty returns nothing.

    Returns:
        At most 20 places.
    """
    return [
        MunicipalityOut(
            name=place.name,
            district=place.district,
            latitude=place.latitude,
            longitude=place.longitude,
        )
        for place in search(q)
    ]


@router.get("/api/v1/health", response_model=HealthOut, response_model_exclude_unset=True)
def health(session: SessionDep) -> HealthOut:
    """Report database reachability and the last successful scrape per source.

    Args:
        session: Database session.

    Returns:
        Health payload.
    """
    return health_report(session)


@router.get("/api/v1/events", response_model=EventPageOut, response_model_exclude_unset=True)
def events(session: SessionDep, filters: FiltersDep) -> EventPageOut:
    """List events that match the filters.

    Args:
        session: Database session.
        filters: Query filters.

    Returns:
        A page of events.
    """
    try:
        clock = datetime.now(UTC)
        rows, cursor = list_events(session, filters, clock)
        total = count_events(session, filters, clock)
    except ValueError as exc:
        raise ApiError(400, "bad_cursor", "cursor is invalid") from exc
    point = origin(filters)
    items = [_event_summary(session, row) for row in rows]
    for row, item in zip(rows, items, strict=True):
        if point is None or row.latitude is None or row.longitude is None:
            continue
        item.distance_from_km = round(
            km_between(point[0], point[1], row.latitude, row.longitude),
            1,
        )
    return EventPageOut(items=items, next_cursor=cursor, total=total)


@router.get("/api/v1/events/facets", response_model=FacetsOut)
def event_facet_counts(session: SessionDep, filters: FiltersDep) -> FacetsOut:
    """Count events for the explorer badges.

    Args:
        session: Database session.
        filters: The same filters as the event list.

    Returns:
        Counts per modality, district, distance, month, and region.
    """
    return event_facets(session, filters, datetime.now(UTC))


@router.get("/api/v1/events/{event_id}.ics")
def event_ics(event_id: str, session: SessionDep) -> Response:
    """Return one race date as an iCalendar document.

    Args:
        event_id: UUID or slug.
        session: Database session.

    Returns:
        A calendar response.
    """
    event = _event_or_404(session, event_id)
    return Response(content=events_ics([event]), media_type="text/calendar")


@router.get("/api/v1/distances/{distance_id}/elevation", response_model=ElevationOut)
def distance_elevation(distance_id: str, session: SessionDep) -> ElevationOut:
    """Return a sampled elevation profile for one distance.

    Args:
        distance_id: Distance UUID.
        session: Database session.

    Returns:
        At most 200 kilometres-and-elevation samples.
    """
    return elevation_response(session, distance_id, current_settings())


@router.get(
    "/api/v1/events/{event_id}",
    response_model=EventDetailOut,
    response_model_exclude_unset=True,
)
def event_detail(event_id: str, session: SessionDep) -> EventDetailOut:
    """Return one event with distances, windows, and stats.

    Args:
        event_id: UUID or slug.
        session: Database session.

    Returns:
        The event document.
    """
    return _event_detail(session, _event_or_404(session, event_id))


@router.get(
    "/api/v1/calendar/enrollments",
    response_model=EnrollmentPageOut,
    response_model_exclude_unset=True,
)
def enrollments(
    session: SessionDep,
    filters: FiltersDep,
    include_closed: Annotated[bool, Query()] = False,
) -> EnrollmentPageOut:
    """List enrollment windows that match the event filters.

    Args:
        session: Database session.
        filters: The same filters as the event list.
        include_closed: When false, windows that already closed are omitted.

    Returns:
        A page of enrollment rows.
    """
    try:
        items, cursor, total = list_enrollments(
            session,
            filters,
            datetime.now(UTC),
            include_closed=include_closed,
        )
    except ValueError as exc:
        raise ApiError(400, "bad_cursor", "cursor is invalid") from exc
    return EnrollmentPageOut(items=items, next_cursor=cursor, total=total)


@router.get("/api/v1/calendar/enrollments.ics")
def enrollments_ics(
    session: SessionDep,
    filters: FiltersDep,
    include_closed: Annotated[bool, Query()] = False,
) -> Response:
    """Return enrollment deadlines as an iCalendar document.

    Args:
        session: Database session.
        filters: The same filters as the event list. Paging is ignored.
        include_closed: When false, windows that already closed are omitted.

    Returns:
        A calendar response.
    """
    pairs = enrollment_pairs(
        session,
        filters,
        datetime.now(UTC),
        include_closed=include_closed,
    )
    return Response(content=enrollment_ics(pairs), media_type="text/calendar")


@router.get("/api/v1/calendar/events.ics")
def events_feed(
    session: SessionDep,
    filters: FiltersDep,
    ids: Annotated[str, Query()] = "",
) -> Response:
    """Return race dates as an iCalendar document.

    Args:
        session: Database session.
        filters: The same filters as the event list.
        ids: Comma-separated event ids for a favourites agenda. At most 200.

    Returns:
        A calendar response.
    """
    if ids:
        try:
            chosen = events_for_ids(session, ids)
        except ValueError as exc:
            raise ApiError(400, "bad_ids", "ids must be at most 200 uuids") from exc
        return Response(content=events_ics(chosen), media_type="text/calendar")
    try:
        rows = calendar_events(session, filters, datetime.now(UTC))
    except ValueError as exc:
        raise ApiError(400, "bad_cursor", "cursor is invalid") from exc
    return Response(content=events_ics(rows), media_type="text/calendar")


@router.get(
    "/api/v1/events/{event_id}/results",
    response_model=ResultPageOut,
    response_model_exclude_unset=True,
)
def event_results(
    event_id: str,
    session: SessionDep,
    race_distance_id: uuid.UUID | None = None,
    athlete: str = "",
    team: str = "",
    gender: str = "",
    category: str = "",
    status: str = "",
    limit: LimitQuery = 50,
) -> ResultPageOut:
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
    return ResultPageOut(items=[_result_out(row) for row in rows[:limit]])


@router.get(
    "/api/v1/results/search",
    response_model=ResultPageOut,
    response_model_exclude_unset=True,
)
def search_results(
    session: SessionDep,
    athlete_name: str = "",
    team_name: str = "",
    limit: LimitQuery = 50,
) -> ResultPageOut:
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
    return ResultPageOut(items=[_result_out(row) for row in rows[:limit]])


@router.get("/api/v1/tracked", response_model=TrackedPageOut, response_model_exclude_unset=True)
def list_tracked(session: SessionDep, api_key: ApiKey = "") -> TrackedPageOut:
    """List watchlist entities.

    Args:
        session: Database session.
        api_key: Operator key.

    Returns:
        Tracked entities.
    """
    _guard(api_key)
    rows = session.scalars(select(TrackedEntity).order_by(TrackedEntity.created_at)).all()
    return TrackedPageOut(items=[_tracked_out(row) for row in rows])


@router.post(
    "/api/v1/tracked",
    status_code=201,
    response_model=TrackedOut,
    response_model_exclude_unset=True,
)
def create_tracked(body: TrackedBody, session: SessionDep, api_key: ApiKey = "") -> TrackedOut:
    """Add a watchlist entity and rebuild links.

    Args:
        body: Entity fields.
        session: Database session.
        api_key: Operator key.

    Returns:
        The stored entity.
    """
    _guard(api_key)
    row = TrackedEntity(
        entity_type=body.entity_type,
        display_name=body.display_name,
        aliases=body.aliases,
        notes=body.notes,
    )
    session.add(row)
    session.commit()
    refresh_links(session, current_settings())
    session.commit()
    return _tracked_out(row)


@router.patch(
    "/api/v1/tracked/{entity_id}",
    response_model=TrackedOut,
    response_model_exclude_unset=True,
)
def update_tracked(
    entity_id: uuid.UUID,
    body: TrackedBody,
    session: SessionDep,
    api_key: ApiKey = "",
) -> TrackedOut:
    """Replace a watchlist entity and rebuild links.

    Args:
        entity_id: Entity UUID.
        body: Replacement fields.
        session: Database session.
        api_key: Operator key.

    Returns:
        The updated entity.
    """
    _guard(api_key)
    row = session.get(TrackedEntity, entity_id)
    if row is None:
        raise ApiError(404, "not_found", "tracked entity was not found")
    row.entity_type = body.entity_type
    row.display_name = body.display_name
    row.aliases = body.aliases
    row.notes = body.notes
    session.commit()
    refresh_links(session, current_settings())
    session.commit()
    return _tracked_out(row)


@router.delete("/api/v1/tracked/{entity_id}", status_code=204)
def delete_tracked(entity_id: uuid.UUID, session: SessionDep, api_key: ApiKey = "") -> Response:
    """Delete a watchlist entity.

    Args:
        entity_id: Entity UUID.
        session: Database session.
        api_key: Operator key.

    Returns:
        An empty response.
    """
    _guard(api_key)
    row = session.get(TrackedEntity, entity_id)
    if row is None:
        raise ApiError(404, "not_found", "tracked entity was not found")
    session.delete(row)
    session.commit()
    return Response(status_code=204)


@router.get(
    "/api/v1/tracked/{entity_id}/results",
    response_model=TrackedSummaryOut,
    response_model_exclude_unset=True,
)
def tracked_results(
    entity_id: uuid.UUID,
    session: SessionDep,
    api_key: ApiKey = "",
) -> TrackedSummaryOut:
    """Return linked results and the cross-event summary.

    Args:
        entity_id: Entity UUID.
        session: Database session.
        api_key: Operator key.

    Returns:
        Summary payload.
    """
    _guard(api_key)
    row = session.get(TrackedEntity, entity_id)
    if row is None:
        raise ApiError(404, "not_found", "tracked entity was not found")
    return _tracked_summary(session, row)


@router.get("/api/v1/admin/jobs", response_model=JobsPageOut)
def admin_jobs(session: SessionDep, api_key: ApiKey = "") -> JobsPageOut:
    """List recent sync jobs.

    Args:
        session: Database session.
        api_key: Operator key.

    Returns:
        Up to 200 jobs, newest first.
    """
    _guard(api_key)
    rows = session.scalars(select(SyncJob).order_by(SyncJob.created_at.desc()).limit(200)).all()
    return JobsPageOut(items=[_job_state(row) for row in rows])


def _job_state(job: SyncJob) -> JobStateOut:
    """Job state."""
    return JobStateOut(
        id=str(job.id),
        kind=job.kind,
        source_id=job.source_id,
        status=job.status,
        error=job.error,
        created_at=_when(job.created_at),
        started_at=_when(job.started_at) or None,
        finished_at=_when(job.finished_at) or None,
    )


def _when(moment: datetime | None) -> str:
    """When."""
    if moment is None:
        return ""
    return moment.isoformat()


@router.post("/api/v1/admin/sync", status_code=202, response_model=JobOut)
def admin_sync(body: SyncBody, session: SessionDep, api_key: ApiKey = "") -> JobOut:
    """Queue a sync job.

    Args:
        body: Job kind and optional source or event.
        session: Database session.
        api_key: Operator key.

    Returns:
        The queued job id.
    """
    _guard(api_key)
    job = SyncJob(
        kind=body.kind,
        source_id=body.source_id,
        event_id=body.event_id,
        status="queued",
    )
    session.add(job)
    session.commit()
    return JobOut(job_id=str(job.id))
