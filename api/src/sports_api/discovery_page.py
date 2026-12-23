"""Decide whether a page of an unknown site announces one race, and read it."""

import re
from dataclasses import dataclass, replace
from datetime import date

from sports_api.adapters_dates import build_distances
from sports_api.adapters_html import extract_doc_links, node_attr, node_lines, node_text
from sports_api.adapters_jsonld import jsonld_events
from sports_api.adapters_races import races_from_lines
from sports_api.adapters_types import DISCOVERY_ID, EventDraft, HTMLParser
from sports_api.discovery_dates import race_days
from sports_api.discovery_place import labelled_place, place_in_name
from sports_api.discovery_score import (
    DATA_DATE,
    LABELLED_PLACE,
    MODEL_DATE,
    MODEL_PLACE,
    NAMED_PLACE,
    TEXT_DATE,
    Signals,
    confidence,
)
from sports_api.discovery_urls import bare_host, url_digest
from sports_api.gazetteer import Place
from sports_api.httpclient import FetchResult
from sports_api.modalities import classify_event, sounds_like_running
from sports_api.pipeline_status import text_says_cancelled
from sports_api.places import find_municipality, region_of
from sports_api.textutil import normalize_name

SOURCE_ID = DISCOVERY_ID
_FOREIGN = re.compile(r"r\$ ?\d|\bbrasil\b|\bbrazil\b|\bangola\b|\bmocambique\b")
_PORTUGAL = re.compile(r"\bportugal\b|\+351")
_TITLE_END = re.compile(r"\s+[|\u2013\u2014-]\s+")


@dataclass(frozen=True)
class Verdict:
    """The race of a page, or why the page was turned down."""

    draft: EventDraft | None = None
    reason: str = ""


_NOWHERE = Place(name="", district="", latitude=0.0, longitude=0.0)


@dataclass(frozen=True)
class _Facts:
    """The least a race needs, and where each part was found."""

    name: str
    first: date
    last: date
    place: Place | None
    date_points: int
    place_points: int


def verify(
    page: FetchResult,
    today: date,
    minimum: int,
    known: EventDraft | None = None,
    *,
    by_model: bool = False,
    townless: bool = False,
) -> Verdict:
    """Read one race from a page, or say why it is not one.

    Args:
        page: Fetched page.
        today: Earliest race day accepted.
        minimum: Lowest confidence accepted, from 0 to 10.
        known: What the adapter of the site or the language model read.
        by_model: ``known`` comes from the model, so it counts for less.
        townless: Accept a race whose town the page does not name, for a person to fill in.

    Returns:
        A draft under the identity of the page, or a reason code.
    """
    if b"<" not in page.body[:2000] or page.body.startswith(b"%PDF"):
        return Verdict(reason="not_html")
    parser = HTMLParser(page.body)
    lines = node_lines(parser.body)
    text = normalize_name(" ".join(lines))
    if _is_foreign(text, page.url):
        return Verdict(reason="foreign")
    facts = _facts(page, parser, lines, today, known)
    if isinstance(facts, str):
        return Verdict(reason=facts)
    place = _where(facts.place, townless)
    if place is None:
        return Verdict(reason="no_municipality")
    draft = _draft(page, parser, lines, facts, place, known)
    if by_model:
        facts = replace(facts, date_points=MODEL_DATE, place_points=MODEL_PLACE)
    if confidence(_signals(page, text, facts, draft)) < minimum:
        return Verdict(reason="low_confidence")
    return Verdict(draft)


def _where(place: Place | None, townless: bool) -> Place | None:
    """Return the town of the race, a blank one when none is needed, or None."""
    if place is not None:
        return place
    return _NOWHERE if townless else None


def _is_foreign(text: str, url: str) -> bool:
    """Return whether the race is abroad. A list of phone prefixes names many countries."""
    if bare_host(url).endswith(".pt") or _PORTUGAL.search(text) is not None:
        return False
    return _FOREIGN.search(text) is not None


def _facts(
    page: FetchResult,
    parser: HTMLParser,
    lines: list[str],
    today: date,
    known: EventDraft | None,
) -> _Facts | str:
    """Take the facts from structured data first, then from the text."""
    listed = [known] if known is not None else jsonld_events(page.body, SOURCE_ID, page.url)
    ahead = {(item.name, item.start_date): item for item in listed if item.start_date >= today}
    if len(ahead) > 1:
        return "listing"
    if ahead:
        return _structured(next(iter(ahead.values())), lines)
    if listed:
        return "past"
    return _written(parser, lines, today)


def _structured(item: EventDraft, lines: list[str]) -> _Facts | str:
    """Use a race that the page or its adapter describes field by field."""
    if not _is_race(item.name):
        return "not_race"
    place, points = find_municipality(item.municipality), LABELLED_PLACE
    if place is None:
        place, points = _place(lines, item.name)
    last = item.end_date or item.start_date
    return _Facts(item.name, item.start_date, last, place, DATA_DATE, points)


def _written(parser: HTMLParser, lines: list[str], today: date) -> _Facts | str:
    """Read the facts from headings and lines."""
    title = node_text(parser.css_first("title"))
    name = _heading(parser, title)
    if not _is_race(name):
        return "not_race"
    found = race_days(lines, f"{name} {title}", today)
    if found.days is None:
        return found.reason
    place, points = _place(lines, name)
    return _Facts(name, *found.days, place, TEXT_DATE, points)


def _heading(parser: HTMLParser, title: str) -> str:
    """Return the race name: the heading, or the title without the site name."""
    shared = node_attr(parser.css_first('meta[property="og:title"]'), "content")
    names = [node_text(node) for node in parser.css("h1")]
    names += [_TITLE_END.split(text.strip())[0] for text in (shared, title)]
    return next((name for name in names if _is_race(name)), "")


def _is_race(name: str) -> bool:
    """Return whether a name has a plausible length and says running."""
    return 5 <= len(name) <= 150 and sounds_like_running(name)


def _place(lines: list[str], name: str) -> tuple[Place | None, int]:
    """Find the municipality behind a label, else in the name."""
    place = labelled_place(lines)
    return (place, LABELLED_PLACE) if place is not None else (place_in_name(name), NAMED_PLACE)


def _draft(
    page: FetchResult,
    parser: HTMLParser,
    lines: list[str],
    facts: _Facts,
    place: Place,
    known: EventDraft | None,
) -> EventDraft:
    """Build the event. Names of people are never taken from an unknown site."""
    links = extract_doc_links(parser, page.url)
    event_type, sub, is_youth = classify_event(facts.name)
    races = known.distances if known is not None else []
    races = races or races_from_lines(lines, facts.first, sub)
    draft = EventDraft(
        source_id=SOURCE_ID,
        external_id=f"{url_digest(page.url)}:{facts.first.year}",
        source_url=page.url,
        name=facts.name,
        start_date=facts.first,
        end_date=facts.last,
        event_type=event_type,
        sub_discipline=sub,
        region=region_of(place.district),
        municipality=place.name,
        district=place.district,
        official_url=page.url,
        is_youth=is_youth,
        distances=races or build_distances(facts.name, "", sub),
        # Only what the status needs. The page text can name people.
        description="prova cancelada" if text_says_cancelled(" ".join(lines)) else "",
    )
    return replace(
        draft,
        registration_url=links.get("registration_url", ""),
        regulamento_url=links.get("regulamento_url", ""),
        guia_do_atleta_url=links.get("guia_do_atleta_url", ""),
        results_url=links.get("results_url", ""),
    )


def _signals(page: FetchResult, text: str, facts: _Facts, draft: EventDraft) -> Signals:
    """Collect what speaks for the page."""
    portuguese = bare_host(page.url).endswith(".pt") or _PORTUGAL.search(text) is not None
    return Signals(
        date_points=facts.date_points,
        place_points=facts.place_points,
        portugal=portuguese,
        distances=bool(draft.distances),
        regulamento=bool(draft.regulamento_url),
        registration=bool(draft.registration_url),
        year_named=str(facts.first.year) in f"{facts.name} {page.url}",
    )
