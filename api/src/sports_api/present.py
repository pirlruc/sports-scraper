"""Response shaping and request filters for the HTTP API."""

import hmac
import uuid
from datetime import UTC, date, datetime, time
from typing import Annotated

from fastapi import Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from sports_api.aliases import kept_id
from sports_api.changes import parse_uuid_list
from sports_api.models import (
    EnrollmentWindow,
    Event,
    RaceDistance,
)
from sports_api.phases import offered
from sports_api.present_links import ics_path, series_labels, source_labels
from sports_api.queries import EventFilters
from sports_api.runtime import current_settings
from sports_api.schemas import (
    DistanceOut,
    EventDetailOut,
    EventSummaryOut,
    LogisticsOut,
    WindowOut,
)
from sports_api.signup import signup_state
from sports_api.textutil import (
    cents_to_eur,
    slugify,
)
from sports_api.urls import safe_http_url

# No race comes near these. They keep a filter within what a column can hold.
_MOST_KM = 10_000
_MOST_METRES = 100_000
_MOST_EUR = 100_000


class ApiError(Exception):
    """A mapped HTTP error."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        """Store the status and a stable code.

        Args:
            status_code: HTTP status.
            code: Machine-readable code.
            message: Short public message.
        """
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(message)


class SyncBody(BaseModel):
    """Manual sync request."""

    kind: str
    source_id: str = ""
    event_id: uuid.UUID | None = None


def _api_error(_request: Request, exc: Exception) -> JSONResponse:
    """Api error."""
    error = exc if isinstance(exc, ApiError) else ApiError(500, "error", "error")
    payload = {"code": error.code, "message": error.message}
    return JSONResponse(status_code=error.status_code, content=payload)


def _filters(
    event_type: Annotated[list[str] | str | None, Query()] = None,
    sub_discipline: str = "",
    region: str = "",
    district: Annotated[list[str] | str | None, Query()] = None,
    municipality: str = "",
    near_lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    near_lon: Annotated[float | None, Query(ge=-180, le=180)] = None,
    radius_km: Annotated[int | None, Query()] = None,
    distance_bucket: Annotated[list[str] | str | None, Query()] = None,
    min_distance_km: Annotated[float | None, Query(ge=0, le=_MOST_KM)] = None,
    max_distance_km: Annotated[float | None, Query(ge=0, le=_MOST_KM)] = None,
    min_elevation_m: Annotated[int | None, Query(ge=0, le=_MOST_METRES)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    year: Annotated[int | None, Query(ge=1990, le=2100)] = None,
    month: Annotated[int | None, Query(ge=1, le=12)] = None,
    weekend: Annotated[bool, Query()] = False,
    enrollment_status: str = "",
    certification: str = "",
    circuit: str = "",
    has_gpx: bool | None = None,
    has_regulamento: bool | None = None,
    has_results_link: Annotated[bool | None, Query()] = None,
    price_max_eur: Annotated[float | None, Query(ge=0, le=_MOST_EUR)] = None,
    youth: Annotated[bool | None, Query()] = None,
    q: str = "",
    ids: str = "",
    updated_since: datetime | None = None,
    sort: str = "date",
    cursor: str = "",
    limit: Annotated[int, Query(le=200)] = 50,
) -> EventFilters:
    """Filters."""
    if radius_km is not None and radius_km not in {25, 50, 100}:
        raise ApiError(400, "bad_radius", "radius must be 25, 50, or 100")
    if sort not in {"date", "-date", "distance_km", "price", "name", "near"}:
        raise ApiError(400, "bad_sort", "sort is not supported")
    try:
        parsed_ids = parse_uuid_list(ids)
    except ValueError as exc:
        raise ApiError(400, "bad_ids", "ids must be at most 200 uuids") from exc
    return EventFilters(
        event_type=_choices(event_type),
        sub_discipline=sub_discipline,
        region=region,
        district=_choices(district),
        municipality=municipality,
        near_lat=near_lat,
        near_lon=near_lon,
        radius_km=radius_km,
        distance_bucket=_choices(distance_bucket),
        min_distance_km=min_distance_km,
        max_distance_km=max_distance_km,
        min_elevation_m=min_elevation_m,
        date_from=date_from,
        date_to=date_to,
        year=year,
        month=month,
        weekend=weekend,
        enrollment_status=enrollment_status,
        certification=certification,
        circuit=circuit,
        has_gpx=has_gpx,
        has_regulamento=has_regulamento,
        has_results_link=has_results_link,
        price_max_eur=price_max_eur,
        youth=youth,
        q=q,
        ids=parsed_ids,
        updated_since=updated_since,
        sort=sort,
        cursor=cursor,
        limit=limit,
    )


def _choices(values: list[str] | str | None) -> tuple[str, ...]:
    """Choices."""
    if not values:
        return ()
    if isinstance(values, str):
        return (values,)
    return tuple(item for item in values if item)


def _require_key(presented: str) -> None:
    """Require key."""
    expected = current_settings().api_key
    if not hmac.compare_digest(presented.encode("utf-8"), expected.encode("utf-8")):
        raise ApiError(401, "unauthorized", "API key was rejected")


def _event_or_404(session: Session, event_id: str) -> Event:
    """Event or 404."""
    event = _by_slug_or_id(session, event_id)
    if event is None:
        raise ApiError(404, "not_found", "event was not found")
    return event


def _by_slug_or_id(session: Session, event_id: str) -> Event | None:
    """By slug or id."""
    opts = (
        selectinload(Event.distances),
        selectinload(Event.windows),
        selectinload(Event.sources),
    )
    try:
        ident = uuid.UUID(event_id)
    except ValueError:
        ident = None
    if ident is not None:
        found = session.scalars(select(Event).options(*opts).where(Event.id == ident)).first()
        if found is not None:
            return found
    stmt = select(Event).options(*opts)
    found = session.scalars(stmt.where(Event.slug == event_id)).first()
    kept = None if found is not None else kept_id(session, ident, event_id)
    return found if kept is None else session.scalars(stmt.where(Event.id == kept)).first()


def _event_summary(session: Session, event: Event) -> EventSummaryOut:
    """Event summary."""
    _ = session
    enrollment, deadline = signup_state(event, datetime.now(UTC))
    return EventSummaryOut(
        id=str(event.id),
        slug=event.slug,
        name=event.title,
        event_type=event.event_type,
        sub_discipline=event.sub_discipline,
        region=event.region,
        district=event.district,
        municipality=event.municipality,
        locality=event.locality,
        latitude=event.latitude,
        longitude=event.longitude,
        start_date=event.start_date.isoformat(),
        end_date=(event.end_date or event.start_date).isoformat(),
        status=event.status,
        enrollment_status=enrollment,
        enrollment_closes_at=deadline,
        certifications=list(event.circuits_and_certifications),
        competitions=list(event.competitions),
        circuits=list(event.circuits),
        edition_number=event.edition_number,
        organizer_slug=_text(slugify(event.organizer_name)),
        timing_provider=_text(event.timing_provider),
        has_chip_timing=event.has_chip_timing,
        has_pacers=event.has_pacers,
        start_time=_clock(event.start_time),
        price_min_eur=_money(event.price_min_cents),
        price_max_eur=_money(event.price_max_cents),
        registration_url=_url(event.registration_url),
        official_url=_url(event.official_url),
        results_url=_url(event.results_url),
        guia_do_atleta_url=_url(event.guia_do_atleta_url),
        news_url=_url(event.news_url),
        results_published_at=(
            event.results_published_at.isoformat() if event.results_published_at else None
        ),
        coords_precision=event.coords_precision,
        series_key=event.series_key,
        distances=[_distance_out(row) for row in event.distances if row.is_active],
    )


def _event_detail(session: Session, event: Event) -> EventDetailOut:
    """Event detail."""
    summary = _event_summary(session, event)
    return _detail_from_summary(
        summary,
        event,
        list(summary.distances or ()),
        [_window_out(row) for row in offered(event)],
        series_labels(session, event),
        source_labels(session, event),
        ics_path(event),
    )


def _detail_from_summary(
    summary: EventSummaryOut,
    event: Event,
    distances: list[DistanceOut],
    windows: list[WindowOut],
    series: list[str],
    sources: list[str],
    calendar_url: str,
) -> EventDetailOut:
    """Detail from summary."""
    return EventDetailOut(
        id=summary.id,
        slug=summary.slug,
        name=summary.name,
        event_type=summary.event_type,
        sub_discipline=summary.sub_discipline,
        region=summary.region,
        district=summary.district,
        municipality=summary.municipality,
        locality=summary.locality,
        latitude=summary.latitude,
        longitude=summary.longitude,
        start_date=summary.start_date,
        end_date=summary.end_date,
        status=summary.status,
        enrollment_status=summary.enrollment_status,
        enrollment_closes_at=summary.enrollment_closes_at,
        certifications=summary.certifications,
        competitions=summary.competitions,
        circuits=summary.circuits,
        edition_number=summary.edition_number,
        organizer_slug=summary.organizer_slug,
        timing_provider=summary.timing_provider,
        has_chip_timing=summary.has_chip_timing,
        has_pacers=summary.has_pacers,
        start_time=summary.start_time,
        price_min_eur=summary.price_min_eur,
        price_max_eur=summary.price_max_eur,
        registration_url=summary.registration_url,
        official_url=summary.official_url,
        distances=distances,
        enrollment_windows=windows,
        regulamento_url=safe_http_url(event.regulamento_url),
        results_url=summary.results_url,
        guia_do_atleta_url=summary.guia_do_atleta_url,
        news_url=summary.news_url,
        results_published_at=summary.results_published_at,
        coords_precision=summary.coords_precision,
        series_key=summary.series_key,
        logistics=_logistics(event),
        series=series,
        sources=sources,
        ics_url=calendar_url,
    )


def _logistics(event: Event) -> LogisticsOut:
    """Logistics."""
    return LogisticsOut(
        bib_pickup_info=event.bib_pickup_info,
        start_place=event.start_place,
        mandatory_gear_summary=event.mandatory_gear_summary,
        has_bag_drop=event.has_bag_drop,
        has_showers=event.has_showers,
        has_shuttle=event.has_shuttle,
        includes_post_race_meal=event.includes_post_race_meal,
        includes_tshirt=event.includes_tshirt,
        includes_medal=event.includes_medal,
        refund_transfer_policy=event.refund_transfer_policy,
    )


def _distance_out(row: RaceDistance) -> DistanceOut:
    """Distance out."""
    return DistanceOut(
        id=str(row.id),
        name=row.title,
        distance_km=row.distance_km,
        distance_bucket=row.distance_bucket,
        elevation_gain_m=row.elevation_gain_m,
        elevation_loss_m=row.elevation_loss_m,
        gpx_url=safe_http_url(row.gpx_url),
        itra_points=row.itra_points,
        utmb_index_category=row.utmb_index_category,
        spots_remaining=row.spots_remaining,
        cutoff_minutes=row.cutoff_minutes,
        aid_stations_count=row.aid_stations_count,
        sub_discipline=_text(row.sub_discipline),
        results_url=_url(row.results_url),
        start_datetime=row.start_datetime.isoformat() if row.start_datetime else None,
        max_altitude_m=row.max_altitude_m,
        surface_type=row.surface_type,
        course_map_url=safe_http_url(row.course_map_url),
        max_participants=row.max_participants,
        is_youth=row.is_youth,
        min_age=row.min_age,
        results_published_at=(
            row.results_published_at.isoformat() if row.results_published_at else None
        ),
        is_active=row.is_active,
    )


def _clock(value: time | None) -> str | None:
    """Clock."""
    if value is None:
        return None
    return value.isoformat(timespec="minutes")


def _money(cents: int | None) -> str | None:
    """Money."""
    if cents is None:
        return None
    return cents_to_eur(cents)


def _text(value: str) -> str | None:
    """Text."""
    return value or None


def _url(value: str) -> str | None:
    """Sanitize an optional http/https URL for API output."""
    return safe_http_url(value) or None


def _window_out(row: EnrollmentWindow) -> WindowOut:
    """Window out."""
    distance_id = str(row.race_distance_id) if row.race_distance_id else None
    return WindowOut(
        id=str(row.id),
        race_distance_id=distance_id,
        phase_name=row.phase_name,
        opens_at=row.opens_at.isoformat(),
        closes_at=row.closes_at.isoformat(),
        price_eur=cents_to_eur(row.price_cents),
        federated_price_cents=row.federated_price_cents,
        insurance_cents=row.insurance_cents,
    )
