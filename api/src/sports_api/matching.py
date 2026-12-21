"""Tell whether two events are the same race.

Race names share most of their words: every town has a ``São Silvestre``. A high text
score alone would merge the races of Mourão and Mogadouro, so the town, the numbers in
the name, and the words that are not common to all races can each refuse a match.
"""

import re
from dataclasses import dataclass, replace
from datetime import date, timedelta
from enum import IntEnum
from functools import cached_property

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters_types import EventDraft
from sports_api.discovery_place import place_in_name
from sports_api.editions import edition_and_key
from sports_api.modalities import is_youth_name
from sports_api.models import Event, EventSource
from sports_api.places import region_of
from sports_api.settings import Settings
from sports_api.textutil import normalize_name, without_pending

NEAR_DAYS = timedelta(days=2)
_LINK_DAYS = timedelta(days=1)
# Two rows with the same name on one day, in towns that differ, deserve a look.
_SAME_NAME = 95
# How close the distinctive words must be before an unknown town is worth a question.
_WORDS_ALIKE = 70
_ROMAN = re.compile(r"^[LXVI]{2,}(?=\s)")
_GLUED_YEAR = re.compile(r"(?<=[^\W\d_])20\d{2}\b")
_SAO = re.compile(r"\bs(?:\.|º)\s*(?=[^\W\d_]{2})", re.IGNORECASE)
_NUMBER = re.compile(r"\d+")
_SPELLED = {"sto": "santo", "sta": "santa", "gp": "grande premio", "gpa": "grande premio"}
# Words that many races share. They say what a race is, not which one.
_COMMON_TEXT = (
    "a ao as atletismo caminhada campeonato campeonatos cidade circuito corrida corridas "
    "corta d da das de do dos e em freguesia gala grande km maratona mato meia milha na "
    "nacionais nacional natal no noturna noturno o os por portugal premio prova race "
    "regionais regional run s sao silvestre sky street taca trail trilho trilhos ultra urban "
    "vila volta"
)
_COMMON = frozenset(_COMMON_TEXT.split())
# With one of these on one side only, two names on one day are often two races.
_QUALIFIERS = frozenset({"meia", "mini", "estafeta", "veteranos", "vertical"})


class Match(IntEnum):
    """How sure it is that two events are one race."""

    NONE = 0
    SUGGEST = 1
    LINK = 2


@dataclass(frozen=True)
class Limits:
    """Scores, from 0 to 100, for a link and for a suggestion."""

    link: int = 90
    suggest: int = 80


@dataclass(frozen=True)
class Race:
    """The facts that identify a race."""

    name: str
    day: date
    municipality: str
    region: str
    sources: frozenset[str] = frozenset()

    @cached_property
    def words(self) -> tuple[str, ...]:
        """Words of the name without year and edition, with short forms spelled out."""
        text = without_pending(self.name)
        text = _GLUED_YEAR.sub(" ", _SAO.sub("São ", _ROMAN.sub("", text)))
        key = re.sub(r"[ªº°]", " ", edition_and_key(text)[1])
        return tuple(" ".join(_SPELLED.get(word, word) for word in key.split()).split())

    @cached_property
    def key(self) -> str:
        """The words as one text."""
        return " ".join(self.words)

    @cached_property
    def own_words(self) -> str:
        """The words that few other races use."""
        return " ".join(word for word in self.words if word not in _COMMON)

    @cached_property
    def numbers(self) -> tuple[str, ...]:
        """Numbers left in the name: a stage, a division, or a length."""
        return tuple(sorted(_NUMBER.findall(self.key)))

    @cached_property
    def kind(self) -> tuple[frozenset[str], bool]:
        """What sets a race apart from another one of the same organizer and day."""
        return _QUALIFIERS.intersection(self.words), is_youth_name(self.name)

    @cached_property
    def town(self) -> str:
        """The municipality, or the one the name gives. It is only used to compare."""
        if self.municipality:
            return normalize_name(self.municipality)
        place = place_in_name(without_pending(self.name))
        # Lagoa is in the Algarve and in the Azores, so the region must agree.
        if place is None or region_of(place.district) != self.region:
            return ""
        return normalize_name(place.name)


@dataclass(frozen=True)
class Found:
    """A stored event that may be the same race."""

    event: Event
    match: Match
    score: int
    same_town: bool
    town: str


def limits_from(settings: Settings) -> Limits:
    """Read the score limits.

    Args:
        settings: Process settings.

    Returns:
        The limits for a link and for a suggestion.
    """
    return Limits(settings.fuzzy_link_threshold, settings.fuzzy_suggest_threshold)


def race_of_draft(draft: EventDraft) -> Race:
    """Return the identifying facts of a draft.

    Args:
        draft: Parsed event.

    Returns:
        Its facts, with the one source it comes from.
    """
    return Race(
        draft.name,
        draft.start_date,
        draft.municipality,
        draft.region,
        frozenset({draft.source_id}),
    )


def compare(left: Race, right: Race, limits: Limits) -> tuple[Match, int]:
    """Compare two races.

    Args:
        left: One race.
        right: The other race.
        limits: Score limits.

    Returns:
        The verdict and the score from 0 to 100.
    """
    score = int(fuzz.token_set_ratio(left.key, right.key))
    if _never_one(left, right):
        return Match.NONE, score
    if _places_differ(left, right):
        same_name = fuzz.token_sort_ratio(left.key, right.key) >= _SAME_NAME
        return Match.SUGGEST if same_name and left.day == right.day else Match.NONE, score
    judge = _in_one_town if left.town and right.town else _in_unknown_town
    return min(judge(left, right, score, limits), _ceiling(left, right)), score


def _never_one(left: Race, right: Race) -> bool:
    """Return whether the dates, or the numbers in the names, rule out one race."""
    if abs(left.day - right.day) > NEAR_DAYS or not left.key or not right.key:
        return True
    return bool(left.numbers and right.numbers) and left.numbers != right.numbers


def _places_differ(left: Race, right: Race) -> bool:
    """Return whether the two races are known to be in different places."""
    if left.region != right.region:
        return True
    return bool(left.town and right.town) and left.town != right.town


def _ceiling(left: Race, right: Race) -> Match:
    """Return the best verdict the names allow. One source rarely lists a race twice."""
    if left.sources & right.sources and not (left.key == right.key and left.town and right.town):
        return Match.NONE
    if left.numbers != right.numbers or left.kind != right.kind:
        return Match.SUGGEST
    return Match.LINK


def _in_one_town(left: Race, right: Race, score: int, limits: Limits) -> Match:
    """Judge two races of one town."""
    if score >= limits.link and abs(left.day - right.day) <= _LINK_DAYS:
        return Match.LINK
    return Match.SUGGEST if score >= limits.suggest else Match.NONE


def _in_unknown_town(left: Race, right: Race, score: int, limits: Limits) -> Match:
    """Judge two races when a town is missing. The day must agree, and so must the own words."""
    if score < limits.suggest or left.day != right.day:
        return Match.NONE
    if "" in (left.own_words, right.own_words):
        return Match.SUGGEST if score >= limits.link else Match.NONE
    own = fuzz.token_sort_ratio(left.own_words, right.own_words)
    if min(own, score) >= limits.link:
        return Match.LINK
    return Match.SUGGEST if own >= _WORDS_ALIKE else Match.NONE


def find_matches(session: Session, race: Race, limits: Limits) -> list[Found]:
    """Find stored events that may be a race, the best one first.

    Args:
        session: Open database session.
        race: The race to look for.
        limits: Score limits.

    Returns:
        Links and suggestions. A race without a town that fits several towns gives
        suggestions only, because nothing says which one it is.
    """
    near = stored_races(session, race.day - NEAR_DAYS, race.day + NEAR_DAYS)
    others = [stored for _, stored in near]
    judged = [_judge(event, stored, race, others, limits) for event, stored in near]
    if not race.town and _fits_several_towns(judged):
        judged = [replace(item, match=min(item.match, Match.SUGGEST)) for item in judged]
    judged.sort(key=lambda item: (-item.match, not item.same_town, -item.score))
    return [item for item in judged if item.match is not Match.NONE]


def _fits_several_towns(judged: list[Found]) -> bool:
    """Return whether the links are in more than one town."""
    return len({item.town for item in judged if item.match is Match.LINK}) > 1


def _judge(event: Event, stored: Race, race: Race, others: list[Race], limits: Limits) -> Found:
    """Compare a race with a stored one. A link that another race disputes is a suggestion."""
    match, score = compare(race, stored, limits)
    if match is Match.LINK and _is_claimed(stored, race, others, limits):
        match = Match.SUGGEST
    same_town = bool(race.town) and race.town == stored.town
    return Found(event, match, score, same_town, stored.town)


def _is_claimed(stored: Race, race: Race, near: list[Race], limits: Limits) -> bool:
    """Return whether a race of another town fits a stored race without a town as well."""
    if stored.town or not race.town:
        return False
    rivals = (item for item in near if item.town not in ("", race.town))
    return any(compare(item, stored, limits)[0] is Match.LINK for item in rivals)


def linked_event(session: Session, race: Race, limits: Limits) -> Event | None:
    """Return the stored event that is surely the same race.

    Args:
        session: Open database session.
        race: The race to look for.
        limits: Score limits.

    Returns:
        The event, or None.
    """
    best = next(iter(find_matches(session, race, limits)), None)
    return best.event if best is not None and best.match is Match.LINK else None


def stored_races(session: Session, first: date, last: date) -> list[tuple[Event, Race]]:
    """Load the events of a period with the facts that identify them.

    Args:
        session: Open database session.
        first: First race day.
        last: Last race day.

    Returns:
        Events in the order they were stored.
    """
    events = session.scalars(
        select(Event)
        .where(Event.start_date >= first, Event.start_date <= last)
        .order_by(Event.created_at, Event.id)
    ).all()
    sources: dict[object, set[str]] = {event.id: set() for event in events}
    rows = session.execute(
        select(EventSource.event_id, EventSource.source_id).where(EventSource.event_id.in_(sources))
    )
    for ident, source_id in rows:
        sources[ident].add(source_id)
    return [
        (
            event,
            Race(
                event.name,
                event.start_date,
                event.municipality,
                event.region,
                frozenset(sources[event.id]),
            ),
        )
        for event in events
    ]
