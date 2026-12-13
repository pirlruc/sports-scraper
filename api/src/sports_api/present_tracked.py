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
from sports_api.present import _window_dict
from sports_api.present_results import _result_dict


def _tracked_dict(row: TrackedEntity) -> dict[str, object]:
    """Tracked dict."""
    return {
        "id": str(row.id),
        "entity_type": row.entity_type,
        "display_name": row.display_name,
        "aliases": row.aliases,
        "notes": row.notes,
    }


def _tracked_summary(session: Session, entity: TrackedEntity) -> dict[str, object]:
    """Tracked summary."""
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
    """Add result totals."""
    distance = session.get(RaceDistance, result.race_distance_id)
    if distance is not None:
        totals.km += distance.distance_km
        totals.elevation += distance.elevation_gain_m or 0
    if result.overall_rank is not None and result.overall_rank <= 3:
        totals.podiums += 1
    if result.pace_sec_per_km is not None:
        totals.paces.append(result.pace_sec_per_km)


def _enrollment_rows(session: Session) -> list[dict[str, object]]:
    """Enrollment rows."""
    return [
        {"event_id": str(event.id), "name": event.name, **_window_dict(window)}
        for event, window in _enrollment_pairs(session)
    ]


def _enrollment_pairs(session: Session) -> list[tuple[Event, EnrollmentWindow]]:
    """Enrollment pairs."""
    rows = session.execute(
        select(Event, EnrollmentWindow).join(
            EnrollmentWindow, EnrollmentWindow.event_id == Event.id
        )
    ).all()
    return list(rows)
