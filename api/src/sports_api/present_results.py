"""Result and watchlist response rows."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.models import (
    RaceResult,
)
from sports_api.textutil import normalize_name


def _result_dict(row: RaceResult) -> dict[str, object]:
    """Result dict."""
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
    """Filter results."""
    stmt = select(RaceResult).where(RaceResult.event_id == event_id)
    if race_distance_id is not None:
        stmt = stmt.where(RaceResult.race_distance_id == race_distance_id)
    rows = list(session.scalars(stmt))
    return [row for row in rows if _result_matches(row, athlete, team, gender, category, status)]


def _result_matches(
    row: RaceResult, athlete: str, team: str, gender: str, category: str, status: str
) -> bool:
    """Result matches."""
    return _names_match(row, athlete, team) and _codes_match(row, gender, category, status)


def _names_match(row: RaceResult, athlete: str, team: str) -> bool:
    """Names match."""
    if athlete and normalize_name(athlete) not in row.normalized_athlete_name:
        return False
    return not (team and normalize_name(team) not in row.normalized_team_name)


def _codes_match(row: RaceResult, gender: str, category: str, status: str) -> bool:
    """Codes match."""
    if gender and row.gender != gender:
        return False
    if category and row.age_category != category:
        return False
    return not (status and row.status != status)


def _search_results(session: Session, athlete_name: str, team_name: str) -> list[RaceResult]:
    """Search results."""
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
