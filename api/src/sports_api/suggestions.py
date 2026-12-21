"""Pairs of stored events that may be one race, for an operator to judge."""

import uuid
from dataclasses import dataclass, replace
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from sports_api.matching import NEAR_DAYS, Limits, Match, Race, compare, stored_races
from sports_api.models import Event
from sports_api.models_merge import MergeDismissal
from sports_api.present import ApiError

_PAST = timedelta(days=30)
_MAX_PAIRS = 200


@dataclass(frozen=True)
class Suggestion:
    """Two events that look like one race. The better known one comes first."""

    keep: Event
    duplicate: Event
    keep_sources: tuple[str, ...]
    duplicate_sources: tuple[str, ...]
    score: int
    strong: bool


def ordered(left: uuid.UUID, right: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    """Return two ids with the smaller one first.

    Args:
        left: One id.
        right: The other id.

    Returns:
        Both ids in order.
    """
    return (left, right) if left < right else (right, left)


def suggest_merges(session: Session, today: date, limits: Limits) -> list[Suggestion]:
    """Compare the events of nearby days. The list is made anew, so it is never stale.

    Args:
        session: Open database session.
        today: Races older than a month before this day are left out.
        limits: Score limits.

    Returns:
        At most 200 pairs, the surest first. Dismissed pairs are left out.
    """
    dismissed = {(row.low_id, row.high_id) for row in session.scalars(select(MergeDismissal)).all()}
    races = sorted(stored_races(session, today - _PAST, date.max), key=lambda pair: pair[1].day)
    found: list[Suggestion] = []
    for index, (event, race) in enumerate(races):
        for other, other_race in races[index + 1 :]:
            if other_race.day - race.day > NEAR_DAYS:
                break
            match, score = compare(race, other_race, limits)
            if match is Match.NONE or ordered(event.id, other.id) in dismissed:
                continue
            found.append(_suggestion((event, race), (other, other_race), match, score))
    found = _without_disputed(found)
    found.sort(key=lambda item: (not item.strong, -item.score, item.keep.start_date))
    return found[:_MAX_PAIRS]


def _without_disputed(found: list[Suggestion]) -> list[Suggestion]:
    """Lower the pairs of a race without a town that fits races of several towns."""
    towns: dict[uuid.UUID, set[str]] = {}
    for item in found:
        if item.strong and not item.duplicate.municipality:
            towns.setdefault(item.duplicate.id, set()).add(item.keep.municipality)
    return [
        replace(item, strong=item.strong and len(towns.get(item.duplicate.id, ())) < 2)
        for item in found
    ]


def _suggestion(
    left: tuple[Event, Race], right: tuple[Event, Race], match: Match, score: int
) -> Suggestion:
    """Put first the event with a town, then the one with more sources, then the older one."""
    keep, duplicate = sorted((left, right), key=_standing)
    return Suggestion(
        keep=keep[0],
        duplicate=duplicate[0],
        keep_sources=tuple(sorted(keep[1].sources)),
        duplicate_sources=tuple(sorted(duplicate[1].sources)),
        score=score,
        strong=match is Match.LINK,
    )


def _standing(item: tuple[Event, Race]) -> tuple[bool, int, float]:
    """Return what decides which event stays. The smallest one does."""
    event, race = item
    return not race.municipality, -len(race.sources), event.created_at.timestamp()


def dismiss_pair(session: Session, first: uuid.UUID, second: uuid.UUID) -> None:
    """Remember that two events are different races.

    Args:
        session: Open database session. It is committed.
        first: One event.
        second: The other event.

    Raises:
        ApiError: The ids are equal, or an event does not exist.
    """
    if first == second:
        raise ApiError(400, "same_event", "the two events must differ")
    if len(session.scalars(select(Event.id).where(Event.id.in_((first, second)))).all()) < 2:
        raise ApiError(404, "not_found", "event was not found")
    low, high = ordered(first, second)
    session.execute(
        pg_insert(MergeDismissal).values(low_id=low, high_id=high).on_conflict_do_nothing()
    )
    session.commit()
