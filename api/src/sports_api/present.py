"""Response shaping and request filters for the HTTP API."""

import hashlib
import hmac
import uuid
from datetime import UTC, date, datetime

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.models import (
    EnrollmentWindow,
    Event,
    HistoricalEventStats,
    RaceDistance,
    RaceResult,
    ResultLink,
    TrackedEntity,
)
from sports_api.queries import EventFilters
from sports_api.textutil import cents_to_eur, derive_enrollment_status, normalize_name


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


class TrackedBody(BaseModel):
    """Watchlist create or update body."""

    entity_type: str
    display_name: str
    aliases: list[str] = Field(default_factory=list)
    notes: str = ""


class SyncBody(BaseModel):
    """Manual sync request."""

    kind: str
    source_id: str = ""
    event_id: uuid.UUID | None = None


def _api_error(_request: object, exc: Exception) -> JSONResponse:
    error = exc if isinstance(exc, ApiError) else ApiError(500, "error", "error")
    payload = {"code": error.code, "message": error.message}
    return JSONResponse(status_code=error.status_code, content=payload)


def _filters(
    event_type: str = "",
    sub_discipline: str = "",
    region: str = "",
    district: str = "",
    distance_bucket: str = "",
    min_distance_km: float | None = None,
    max_distance_km: float | None = None,
    min_elevation_m: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    enrollment_status: str = "",
    certification: str = "",
    has_gpx: bool | None = None,
    has_regulamento: bool | None = None,
    has_results: bool | None = None,
    q: str = "",
    cursor: str = "",
    limit: int = Query(default=50, le=200),
) -> EventFilters:
    return EventFilters(
        event_type=event_type,
        sub_discipline=sub_discipline,
        region=region,
        district=district,
        distance_bucket=distance_bucket,
        min_distance_km=min_distance_km,
        max_distance_km=max_distance_km,
        min_elevation_m=min_elevation_m,
        date_from=date_from,
        date_to=date_to,
        enrollment_status=enrollment_status,
        certification=certification,
        has_gpx=has_gpx,
        has_regulamento=has_regulamento,
        has_results=has_results,
        q=q,
        cursor=cursor,
        limit=limit,
    )


def _require_key(app: FastAPI, presented: str) -> None:
    expected = app.state.settings.api_key
    left = hashlib.sha256(presented.encode()).digest()
    right = hashlib.sha256(expected.encode()).digest()
    if not hmac.compare_digest(left, right):
        raise ApiError(401, "unauthorized", "API key was rejected")


def _event_or_404(session: Session, event_id: str) -> Event:
    event = _by_slug_or_id(session, event_id)
    if event is None:
        raise ApiError(404, "not_found", "event was not found")
    return event


def _by_slug_or_id(session: Session, event_id: str) -> Event | None:
    try:
        ident = uuid.UUID(event_id)
    except ValueError:
        ident = None
    if ident is not None:
        found = session.get(Event, ident)
        if found is not None:
            return found
    return session.scalars(select(Event).where(Event.slug == event_id)).first()


def _event_summary(session: Session, event: Event) -> dict[str, object]:
    distances = session.scalars(select(RaceDistance).where(RaceDistance.event_id == event.id)).all()
    windows = session.scalars(
        select(EnrollmentWindow).where(EnrollmentWindow.event_id == event.id)
    ).all()
    spots = [row.spots_remaining for row in distances]
    pairs = [(row.opens_at, row.closes_at) for row in windows]
    return {
        "id": str(event.id),
        "slug": event.slug,
        "name": event.name,
        "event_type": event.event_type,
        "sub_discipline": event.sub_discipline,
        "region": event.region,
        "district": event.district,
        "municipality": event.municipality,
        "latitude": event.latitude,
        "longitude": event.longitude,
        "start_date": event.start_date.isoformat(),
        "status": event.status,
        "enrollment_status": derive_enrollment_status(
            event.status, pairs, spots, datetime.now(UTC)
        ),
        "certifications": event.circuits_and_certifications,
    }


def _event_detail(session: Session, event: Event) -> dict[str, object]:
    summary = _event_summary(session, event)
    distances = session.scalars(select(RaceDistance).where(RaceDistance.event_id == event.id)).all()
    windows = session.scalars(
        select(EnrollmentWindow).where(EnrollmentWindow.event_id == event.id)
    ).all()
    stats = session.scalars(
        select(HistoricalEventStats).where(HistoricalEventStats.event_id == event.id)
    ).all()
    summary["distances"] = [_distance_dict(row) for row in distances]
    summary["enrollment_windows"] = [_window_dict(row) for row in windows]
    summary["historical_stats"] = [_stats_dict(row) for row in stats]
    summary["regulamento_url"] = event.regulamento_url
    summary["results_url"] = event.results_url
    summary["logistics"] = {
        "bib_pickup_info": event.bib_pickup_info,
        "mandatory_gear_summary": event.mandatory_gear_summary,
        "has_bag_drop": event.has_bag_drop,
        "has_showers": event.has_showers,
        "has_shuttle": event.has_shuttle,
        "includes_post_race_meal": event.includes_post_race_meal,
        "includes_tshirt": event.includes_tshirt,
        "includes_medal": event.includes_medal,
        "refund_transfer_policy": event.refund_transfer_policy,
    }
    return summary


def _distance_dict(row: RaceDistance) -> dict[str, object]:
    return {
        "id": str(row.id),
        "name": row.name,
        "distance_km": row.distance_km,
        "distance_bucket": row.distance_bucket,
        "elevation_gain_m": row.elevation_gain_m,
        "elevation_loss_m": row.elevation_loss_m,
        "gpx_url": row.gpx_url,
        "itra_points": row.itra_points,
        "utmb_index_category": row.utmb_index_category,
        "spots_remaining": row.spots_remaining,
        "cutoff_minutes": row.cutoff_minutes,
        "aid_stations_count": row.aid_stations_count,
    }


def _window_dict(row: EnrollmentWindow) -> dict[str, object]:
    return {
        "id": str(row.id),
        "race_distance_id": str(row.race_distance_id) if row.race_distance_id else None,
        "phase_name": row.phase_name,
        "opens_at": row.opens_at.isoformat(),
        "closes_at": row.closes_at.isoformat(),
        "price_eur": cents_to_eur(row.price_cents),
    }


def _stats_dict(row: HistoricalEventStats) -> dict[str, object]:
    return {
        "race_distance_id": str(row.race_distance_id),
        "finisher_count": row.finisher_count,
        "dnf_rate_pct": row.dnf_rate_pct,
        "winning_time_seconds": row.winning_time_seconds,
        "median_time_seconds": row.median_time_seconds,
    }


def _result_dict(row: RaceResult) -> dict[str, object]:
    return {
        "id": str(row.id),
        "event_id": str(row.event_id),
        "race_distance_id": str(row.race_distance_id),
        "bib_number": row.bib_number,
        "athlete_name": row.athlete_name,
        "team_name": row.team_name,
        "gender": row.gender,
        "age_category": row.age_category,
        "overall_rank": row.overall_rank,
        "gender_rank": row.gender_rank,
        "category_rank": row.category_rank,
        "finish_time_seconds": row.finish_time_seconds,
        "pace_sec_per_km": row.pace_sec_per_km,
        "status": row.status,
    }


def _filter_results(
    session: Session,
    event_id: uuid.UUID,
    race_distance_id: uuid.UUID | None,
    athlete: str,
    team: str,
    gender: str,
    category: str,
    status: str,
) -> list[RaceResult]:
    stmt = select(RaceResult).where(RaceResult.event_id == event_id)
    if race_distance_id is not None:
        stmt = stmt.where(RaceResult.race_distance_id == race_distance_id)
    rows = list(session.scalars(stmt))
    return [row for row in rows if _result_matches(row, athlete, team, gender, category, status)]


def _result_matches(
    row: RaceResult, athlete: str, team: str, gender: str, category: str, status: str
) -> bool:
    return _names_match(row, athlete, team) and _codes_match(row, gender, category, status)


def _names_match(row: RaceResult, athlete: str, team: str) -> bool:
    if athlete and normalize_name(athlete) not in row.normalized_athlete_name:
        return False
    return not (team and normalize_name(team) not in row.normalized_team_name)


def _codes_match(row: RaceResult, gender: str, category: str, status: str) -> bool:
    if gender and row.gender != gender:
        return False
    if category and row.age_category != category:
        return False
    return not (status and row.status != status)


def _search_results(session: Session, athlete_name: str, team_name: str) -> list[RaceResult]:
    rows = list(session.scalars(select(RaceResult)))
    athlete = normalize_name(athlete_name)
    team = normalize_name(team_name)
    found = []
    for row in rows:
        if athlete and athlete not in row.normalized_athlete_name:
            continue
        if team and team not in row.normalized_team_name:
            continue
        if athlete or team:
            found.append(row)
    return found


def _tracked_dict(row: TrackedEntity) -> dict[str, object]:
    return {
        "id": str(row.id),
        "entity_type": row.entity_type,
        "display_name": row.display_name,
        "aliases": row.aliases,
        "notes": row.notes,
    }


def _tracked_summary(session: Session, entity: TrackedEntity) -> dict[str, object]:
    links = session.scalars(
        select(ResultLink).where(
            ResultLink.tracked_entity_id == entity.id, ResultLink.kind == "link"
        ),
    ).all()
    totals = _Totals()
    results = []
    for link in links:
        result = session.get(RaceResult, link.race_result_id)
        if result is None or result.status != "finished":
            continue
        results.append(_result_dict(result))
        _add_result_totals(session, result, totals)
    average = int(sum(totals.paces) / len(totals.paces)) if totals.paces else None
    return {
        "entity": _tracked_dict(entity),
        "results": results,
        "races_completed": len(results),
        "total_km": totals.km,
        "total_elevation_gain_m": totals.elevation,
        "podiums": totals.podiums,
        "average_pace_sec_per_km": average,
    }


class _Totals:
    """Running totals for one watchlist entity."""

    def __init__(self) -> None:
        """Start every total at zero."""
        self.km = 0.0
        self.elevation = 0
        self.podiums = 0
        self.paces: list[int] = []


def _add_result_totals(session: Session, result: RaceResult, totals: _Totals) -> None:
    distance = session.get(RaceDistance, result.race_distance_id)
    if distance is not None:
        totals.km += distance.distance_km
        totals.elevation += distance.elevation_gain_m or 0
    if result.overall_rank is not None and result.overall_rank <= 3:
        totals.podiums += 1
    if result.pace_sec_per_km is not None:
        totals.paces.append(result.pace_sec_per_km)


def _enrollment_rows(session: Session) -> list[dict[str, object]]:
    return [
        {"event_id": str(event.id), "name": event.name, **_window_dict(window)}
        for event, window in _enrollment_pairs(session)
    ]


def _enrollment_pairs(session: Session) -> list[tuple[Event, EnrollmentWindow]]:
    rows = session.execute(
        select(Event, EnrollmentWindow).join(
            EnrollmentWindow, EnrollmentWindow.event_id == Event.id
        )
    ).all()
    return list(rows)
