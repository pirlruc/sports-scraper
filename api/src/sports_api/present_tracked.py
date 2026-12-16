"""Watchlist summaries and enrollment calendar rows."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.models import (
    EnrollmentWindow,
    Event,
    RaceDistance,
    RaceResult,
    ResultLink,
    TrackedEntity,
)
from sports_api.present import _window_out
from sports_api.present_results import _result_out
from sports_api.schemas import EnrollmentRowOut, ResultOut, TrackedOut, TrackedSummaryOut


def _tracked_out(row: TrackedEntity) -> TrackedOut:
    """Tracked out."""
    return TrackedOut(
        id=str(row.id),
        entity_type=row.entity_type,
        display_name=row.display_name,
        aliases=list(row.aliases),
        notes=row.notes,
    )


def _tracked_summary(session: Session, entity: TrackedEntity) -> TrackedSummaryOut:
    """Tracked summary."""
    links = session.scalars(
        select(ResultLink).where(
            ResultLink.tracked_entity_id == entity.id, ResultLink.kind == "link"
        ),
    ).all()
    totals = _Totals()
    results: list[ResultOut] = []
    for link in links:
        result = session.get(RaceResult, link.race_result_id)
        if result is None or result.status != "finished":
            continue
        results.append(_result_out(result))
        _add_result_totals(session, result, totals)
    average = int(sum(totals.paces) / len(totals.paces)) if totals.paces else None
    return TrackedSummaryOut(
        entity=_tracked_out(entity),
        results=results,
        races_completed=len(results),
        total_km=totals.km,
        total_elevation_gain_m=totals.elevation,
        podiums=totals.podiums,
        average_pace_sec_per_km=average,
    )


class _Totals:
    """Running totals for one watchlist entity."""

    def __init__(self) -> None:
        """Start every total at zero."""
        self.km = 0.0
        self.elevation = 0
        self.podiums = 0
        self.paces: list[int] = []


def _add_result_totals(session: Session, result: RaceResult, totals: _Totals) -> None:
    """Add result totals."""
    distance = session.get(RaceDistance, result.race_distance_id)
    if distance is not None:
        totals.km += distance.distance_km
        totals.elevation += distance.elevation_gain_m or 0
    if result.overall_rank is not None and result.overall_rank <= 3:
        totals.podiums += 1
    if result.pace_sec_per_km is not None:
        totals.paces.append(result.pace_sec_per_km)


def _enrollment_rows(session: Session) -> list[EnrollmentRowOut]:
    """Enrollment rows."""
    rows: list[EnrollmentRowOut] = []
    for event, window in _enrollment_pairs(session):
        phase = _window_out(window)
        rows.append(
            EnrollmentRowOut(
                event_id=str(event.id),
                name=event.name,
                id=phase.id,
                race_distance_id=phase.race_distance_id,
                phase_name=phase.phase_name,
                opens_at=phase.opens_at,
                closes_at=phase.closes_at,
                price_eur=phase.price_eur,
            ),
        )
    return rows


def _enrollment_pairs(session: Session) -> list[tuple[Event, EnrollmentWindow]]:
    """Enrollment pairs."""
    rows = session.execute(
        select(Event, EnrollmentWindow).join(
            EnrollmentWindow, EnrollmentWindow.event_id == Event.id
        )
    ).all()
    return list(rows)
