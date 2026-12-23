"""HTTP routes for the versioned API."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select

from sports_api.changes import list_event_changes
from sports_api.elevation import elevation_response
from sports_api.enrollments import enrollment_pairs, list_enrollments
from sports_api.gazetteer import search
from sports_api.guard import ApiKey, SessionDep, guard, limit_rate
from sports_api.health import health_report
from sports_api.icsfeed import enrollment_ics, events_ics
from sports_api.models import SyncJob
from sports_api.present import (
    ApiError,
    SyncBody,
    _event_detail,
    _event_or_404,
    _event_summary,
    _filters,
)
from sports_api.present_links import calendar_events, events_for_ids
from sports_api.queries import EventFilters, count_events, km_between, list_events, origin
from sports_api.queries_facets import event_facets
from sports_api.queries_series import list_series
from sports_api.runs import list_discovery_runs, list_runs
from sports_api.runtime import current_settings
from sports_api.schema_health import DiscoveryRunsPageOut
from sports_api.schema_series import SeriesPageOut
from sports_api.schema_submissions import SubmissionPrefillIn, SubmissionPrefillOut
from sports_api.schemas import (
    ElevationOut,
    EnrollmentPageOut,
    ErrorOut,
    EventChangePageOut,
    EventDetailOut,
    EventPageOut,
    FacetsOut,
    HealthOut,
    JobOut,
    JobsPageOut,
    JobStateOut,
    MunicipalityOut,
    RunsPageOut,
    SubmissionIn,
    SubmissionOut,
    SubmissionPageOut,
    SubmissionReviewBody,
)
from sports_api.submission_prefill import prefill_submission
from sports_api.submissions import (
    approve_submission,
    create_submission,
    list_submissions,
    reject_submission,
)
from sports_api.syncjobs import queue_job

router = APIRouter(
    responses={
        400: {"model": ErrorOut},
        401: {"model": ErrorOut},
        404: {"model": ErrorOut},
        429: {"model": ErrorOut},
    },
)

NameQuery = Annotated[str, Query(max_length=80)]
FiltersDep = Annotated[EventFilters, Depends(_filters)]
PageSize = Annotated[int, Query(ge=1, le=200)]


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


@router.get("/api/v1/series", response_model=SeriesPageOut)
def series(
    session: SessionDep, q: NameQuery = "", limit: PageSize = 50, cursor: str = ""
) -> SeriesPageOut:
    """List race series, which group the editions of a race by name.

    Args:
        session: Database session.
        q: Text to find in the name. Blank lists every series.
        limit: Page size, capped at 200.
        cursor: Value from a previous page.

    Returns:
        A page of series in name order.

    Raises:
        ApiError: The cursor is invalid.
    """
    try:
        items, following, total = list_series(session, q, limit, cursor)
    except ValueError as exc:
        raise ApiError(400, "bad_cursor", "cursor is invalid") from exc
    return SeriesPageOut(items=items, next_cursor=following, total=total)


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


@router.get(
    "/api/v1/events/changes",
    response_model=EventChangePageOut,
    response_model_exclude_unset=True,
)
def event_changes(
    session: SessionDep,
    since: datetime | None = None,
    event_ids: str = "",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str = "",
) -> EventChangePageOut:
    """Return incremental event changes for downstream consumers.

    Args:
        session: Database session.
        since: Optional inclusive timestamp lower bound.
        event_ids: Optional comma-separated event UUID filter (max 200).
        limit: Page size, capped at 200.
        cursor: Optional opaque pagination cursor.

    Returns:
        A page of event changes.
    """
    try:
        page = list_event_changes(
            session, since=since, event_ids_raw=event_ids, limit=limit, cursor=cursor
        )
    except ValueError as exc:
        raise ApiError(400, "bad_query", "event_ids or cursor is invalid") from exc
    return EventChangePageOut(
        items=page.items, next_cursor=page.next_cursor, resume_cursor=page.resume_cursor
    )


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
def distance_elevation(distance_id: str, session: SessionDep, request: Request) -> ElevationOut:
    """Return a sampled elevation profile for one distance.

    Args:
        distance_id: Distance UUID.
        session: Database session.
        request: Incoming HTTP request.

    Returns:
        At most 200 kilometres-and-elevation samples.
    """
    limit_rate(request, "elevation", 60)
    return elevation_response(session, distance_id, current_settings())


@router.get(
    "/api/v1/events/{event_id}",
    response_model=EventDetailOut,
    response_model_exclude_unset=True,
)
def event_detail(event_id: str, session: SessionDep) -> EventDetailOut:
    """Return one event with distances and enrollment windows.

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


@router.get("/api/v1/admin/jobs", response_model=JobsPageOut)
def admin_jobs(session: SessionDep, request: Request, api_key: ApiKey = "") -> JobsPageOut:
    """List recent sync jobs.

    Args:
        session: Database session.
        request: Incoming HTTP request.
        api_key: Operator key.

    Returns:
        Up to 200 jobs, newest first.
    """
    guard(request, api_key)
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
def admin_sync(
    body: SyncBody, session: SessionDep, request: Request, api_key: ApiKey = ""
) -> JobOut:
    """Queue a sync job.

    Args:
        body: Job kind and optional source or event.
        session: Database session.
        request: Incoming HTTP request.
        api_key: Operator key.

    Returns:
        The queued job id. A kind or source that does not exist answers 400.
    """
    guard(request, api_key)
    job = queue_job(session, body.kind, body.source_id, body.event_id)
    return JobOut(job_id=str(job.id))


@router.post("/api/v1/submissions", status_code=201, response_model=SubmissionOut)
def submit_event(body: SubmissionIn, session: SessionDep, request: Request) -> SubmissionOut:
    """Submit a race for operator moderation.

    Args:
        body: Race details without personal contact PII.
        session: Database session.
        request: Incoming HTTP request.

    Returns:
        The created pending submission.
    """
    limit_rate(request, "submissions", 10)
    return create_submission(session, body)


@router.post(
    "/api/v1/submissions/prefill",
    response_model=SubmissionPrefillOut,
    responses={422: {"model": ErrorOut}, 502: {"model": ErrorOut}, 504: {"model": ErrorOut}},
)
def prefill(
    body: SubmissionPrefillIn, session: SessionDep, request: Request
) -> SubmissionPrefillOut:
    """Read the race of a page to fill the submission form. Nothing is stored.

    Args:
        body: The page of the race.
        session: Database session.
        request: Incoming HTTP request.

    Returns:
        The facts that the page states.
    """
    limit_rate(request, "prefill", 5)
    return prefill_submission(session, body.url, current_settings(), datetime.now(UTC).date())


@router.get("/api/v1/admin/submissions", response_model=SubmissionPageOut)
def admin_submissions(
    session: SessionDep,
    request: Request,
    status: str = "",
    api_key: ApiKey = "",
) -> SubmissionPageOut:
    """List community race submissions for moderation.

    Args:
        session: Database session.
        request: Incoming HTTP request.
        status: Optional status filter.
        api_key: Operator key.

    Returns:
        Submissions newest-first.
    """
    guard(request, api_key)
    return SubmissionPageOut(items=list_submissions(session, status=status))


@router.post("/api/v1/admin/submissions/{submission_id}/approve", response_model=SubmissionOut)
def admin_approve_submission(
    submission_id: uuid.UUID,
    session: SessionDep,
    request: Request,
    body: SubmissionReviewBody | None = None,
    api_key: ApiKey = "",
) -> SubmissionOut:
    """Approve a pending submission and create a catalog event.

    Args:
        submission_id: Submission UUID.
        session: Database session.
        request: Incoming HTTP request.
        body: Optional review note.
        api_key: Operator key.

    Returns:
        Updated submission.
    """
    guard(request, api_key)
    return approve_submission(session, submission_id, body.review_note if body else "")


@router.post("/api/v1/admin/submissions/{submission_id}/reject", response_model=SubmissionOut)
def admin_reject_submission(
    submission_id: uuid.UUID,
    session: SessionDep,
    request: Request,
    body: SubmissionReviewBody | None = None,
    api_key: ApiKey = "",
) -> SubmissionOut:
    """Reject a pending submission.

    Args:
        submission_id: Submission UUID.
        session: Database session.
        request: Incoming HTTP request.
        body: Optional rejection reason.
        api_key: Operator key.

    Returns:
        Updated submission.
    """
    guard(request, api_key)
    return reject_submission(session, submission_id, body.review_note if body else "")


@router.get("/api/v1/admin/runs", response_model=RunsPageOut)
def admin_runs(session: SessionDep, request: Request, api_key: ApiKey = "") -> RunsPageOut:
    """List recent scrape runs and their recorded errors.

    Args:
        session: Database session.
        request: Incoming HTTP request.
        api_key: Operator key.

    Returns:
        Up to 100 scrape runs, newest first.
    """
    guard(request, api_key)
    return RunsPageOut(items=list_runs(session))


@router.get("/api/v1/admin/discovery-runs", response_model=DiscoveryRunsPageOut)
def admin_discovery_runs(
    session: SessionDep, request: Request, api_key: ApiKey = ""
) -> DiscoveryRunsPageOut:
    """List recent search discovery runs, with the reasons pages were turned down.

    Args:
        session: Database session.
        request: Incoming HTTP request.
        api_key: Operator key.

    Returns:
        Up to 100 search discovery runs, newest first.
    """
    guard(request, api_key)
    return DiscoveryRunsPageOut(items=list_discovery_runs(session))
