"""Alias and fuzzy linking of public results to the watchlist."""

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.models import RaceResult, ResultLink, TrackedEntity
from sports_api.settings import Settings
from sports_api.textutil import normalize_name


def name_score(candidate: str, aliases: list[str]) -> int:
    """Score a result name against watchlist aliases.

    Args:
        candidate: Athlete or team text from a result.
        aliases: Accepted names, including the display name.

    Returns:
        100 for an exact folded alias, otherwise the best token-sort ratio.
    """
    folded = normalize_name(candidate)
    best = 0
    for alias in aliases:
        if normalize_name(alias) == folded and folded:
            return 100
        best = max(best, int(fuzz.token_sort_ratio(folded, normalize_name(alias))))
    return best


def link_kind(score: int, settings: Settings) -> str | None:
    """Classify a score as a link, a suggestion, or nothing.

    Args:
        score: Ratio from `name_score`.
        settings: Configured thresholds.

    Returns:
        `link`, `suggestion`, or None.
    """
    if score >= settings.fuzzy_link_threshold:
        return "link"
    if score >= settings.fuzzy_suggest_threshold:
        return "suggestion"
    return None


def refresh_links(session: Session, settings: Settings) -> int:
    """Rebuild watchlist links from current results and aliases.

    Args:
        session: Open database session.
        settings: Fuzzy thresholds.

    Returns:
        The number of link rows written.
    """
    session.query(ResultLink).delete()
    written = 0
    entities = session.scalars(select(TrackedEntity)).all()
    results = session.scalars(select(RaceResult)).all()
    for entity in entities:
        aliases = [entity.display_name, *entity.aliases]
        written += _link_entity(session, entity, aliases, list(results), settings)
    return written


def _link_entity(
    session: Session,
    entity: TrackedEntity,
    aliases: list[str],
    results: list[RaceResult],
    settings: Settings,
) -> int:
    """Link entity."""
    written = 0
    for result in results:
        candidate = (
            result.normalized_team_name if entity.entity_type == "team" else result.athlete_name
        )
        kind = link_kind(name_score(candidate, aliases), settings)
        if kind is None:
            continue
        session.add(
            ResultLink(
                tracked_entity_id=entity.id,
                race_result_id=result.id,
                score=name_score(candidate, aliases),
                kind=kind,
            ),
        )
        written += 1
    return written
