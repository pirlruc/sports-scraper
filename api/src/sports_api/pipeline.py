"""Dedup, result stats, and scrape-run isolation."""

import hashlib
import statistics
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sports_api.adapters import (
    Adapter,
    AdapterNotImplementedError,
    EventDraft,
    ResultDraft,
)
from sports_api.gazetteer import fill_missing
from sports_api.httpclient import FetchResult
from sports_api.models import (
    Event,
    EventSource,
    HistoricalEventStats,
    RaceDistance,
    RaceResult,
    ScrapeRun,
    ScrapeRunError,
)
from sports_api.pipeline_children import replace_children
from sports_api.pipeline_status import source_says_cancelled
from sports_api.textutil import (
    normalize_name,
    pace_sec_per_km,
    parse_clock,
    series_key,
    slug_for,
)

TIMING_SOURCES = frozenset({"stopandgo", "lap2go", "acorrer", "xistarca"})


def upsert_event(session: Session, draft: EventDraft) -> Event:
    """Insert an event or merge it into the matching row.

    Args:
        session: Open database session.
        draft: Parsed event.

    Returns:
        The stored event.
    """
    existing = _find_existing(session, draft)
    if existing is None:
        return _insert_event(session, draft)
    _merge(existing, draft)
    _ensure_source(session, existing, draft)
    replace_children(session, existing, draft.distances)
    return existing


def _find_existing(session: Session, draft: EventDraft) -> Event | None:
    """Find the source row first, then a similar name on a nearby date."""
    linked = _find_by_source(session, draft)
    if linked is not None:
        return linked
    return _find_by_name(session, draft)


def _find_by_source(session: Session, draft: EventDraft) -> Event | None:
    """Find by source."""
    stmt = (
        select(Event)
        .join(EventSource)
        .where(
            EventSource.source_id == draft.source_id,
            EventSource.external_id == draft.external_id,
        )
    )
    return session.scalars(stmt).first()


def _find_by_name(session: Session, draft: EventDraft) -> Event | None:
    """Find by name."""
    if not draft.municipality and not draft.district:
        return None
    folded = normalize_name(draft.name)
    start = draft.start_date
    stmt = select(Event).where(
        func.similarity(Event.normalized_name, folded) >= 0.6,
        Event.start_date >= start - timedelta(days=1),
        Event.start_date <= start + timedelta(days=1),
    )
    if draft.district:
        stmt = stmt.where(Event.district == draft.district)
    else:
        stmt = stmt.where(Event.municipality == draft.municipality)
    return session.scalars(stmt).first()


def _price_span(draft: EventDraft) -> tuple[int | None, int | None]:
    """Price span."""
    cents = [item.price_cents for item in draft.distances if item.price_cents is not None]
    if not cents:
        return None, None
    return min(cents), max(cents)


def _insert_event(session: Session, draft: EventDraft) -> Event:
    """Insert event."""
    event = Event(
        name=draft.name,
        slug=_unique_slug(session, draft),
        normalized_name=normalize_name(draft.name),
        search_text=_search_text(draft),
        event_type=draft.event_type,
        sub_discipline=draft.sub_discipline,
        region=draft.region,
        district=draft.district,
        municipality=draft.municipality,
        latitude=draft.latitude,
        longitude=draft.longitude,
        start_date=draft.start_date,
        end_date=draft.end_date or draft.start_date,
        edition_year=draft.start_date.year,
        official_url=draft.official_url,
        registration_url=draft.registration_url,
        regulamento_url=draft.regulamento_url,
        results_url=draft.results_url,
        organizer_name=draft.organizer_name,
        circuits_and_certifications=list(draft.certifications),
        status="cancelled" if source_says_cancelled(draft) else "upcoming",
        series_key=series_key(draft.name),
        last_seen_at=datetime.now(UTC),
        price_min_cents=_price_span(draft)[0],
        price_max_cents=_price_span(draft)[1],
    )
    event.district, event.latitude, event.longitude = fill_missing(
        event.district, event.latitude, event.longitude, draft.municipality
    )
    session.add(event)
    session.flush()
    _ensure_source(session, event, draft)
    replace_children(session, event, draft.distances)
    return event


def _unique_slug(session: Session, draft: EventDraft) -> str:
    """Unique slug."""
    base = slug_for(draft.name, draft.start_date.year, draft.municipality)
    slug = base
    suffix = 2
    while session.scalars(select(Event).where(Event.slug == slug)).first() is not None:
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


def _search_text(draft: EventDraft) -> str:
    """Search text."""
    return normalize_name(" ".join([draft.name, draft.municipality, draft.organizer_name]))


def _merge(event: Event, draft: EventDraft) -> None:
    """Merge."""
    if draft.source_id == "atrp" and draft.certifications:
        event.circuits_and_certifications = sorted(
            set(event.circuits_and_certifications) | set(draft.certifications),
        )
    if draft.source_id in TIMING_SOURCES:
        _copy_timing(event, draft)
    event.official_url = _keep(event.official_url, draft.official_url)
    event.registration_url = _keep(event.registration_url, draft.registration_url)
    event.regulamento_url = _keep(event.regulamento_url, draft.regulamento_url)
    event.results_url = _keep(event.results_url, draft.results_url)
    event.organizer_name = _keep(event.organizer_name, draft.organizer_name)
    event.district = _keep(event.district, draft.district)
    event.search_text = _search_text(draft)
    event.last_seen_at = datetime.now(UTC)
    event.series_key = series_key(draft.name)
    low, high = _price_span(draft)
    event.price_min_cents = low
    event.price_max_cents = high
    if source_says_cancelled(draft):
        event.status = "cancelled"
    event.district, event.latitude, event.longitude = fill_missing(
        event.district, event.latitude, event.longitude, draft.municipality
    )


def _keep(current: str, incoming: str) -> str:
    """Keep."""
    if current:
        return current
    return incoming


def _copy_timing(event: Event, draft: EventDraft) -> None:
    """Copy timing."""
    if draft.registration_url:
        event.registration_url = draft.registration_url
    if draft.results_url:
        event.results_url = draft.results_url


def _ensure_source(session: Session, event: Event, draft: EventDraft) -> None:
    """Ensure source."""
    stmt = select(EventSource).where(
        EventSource.source_id == draft.source_id,
        EventSource.external_id == draft.external_id,
    )
    if session.scalars(stmt).first() is not None:
        return
    session.add(
        EventSource(
            event_id=event.id,
            source_id=draft.source_id,
            source_url=draft.source_url,
            external_id=draft.external_id,
        ),
    )


def store_results(
    session: Session,
    event: Event,
    distance: RaceDistance,
    rows: list[ResultDraft],
    source_url: str,
) -> str:
    """Replace results for one distance and recompute stats.

    Args:
        session: Open database session.
        event: Parent event.
        distance: Distance the rows belong to.
        rows: Parsed leaderboard.
        source_url: Page the rows came from.

    Returns:
        A checksum of the stored rows.
    """
    session.query(RaceResult).filter(RaceResult.race_distance_id == distance.id).delete()
    for row in rows:
        session.add(_result_row(event, distance, row, source_url))
    session.flush()
    _recompute_stats(session, event.id, distance)
    checksum = hashlib.sha256(
        repr([(row.athlete_name, row.finish_clock) for row in rows]).encode()
    ).hexdigest()
    now = datetime.now(UTC)
    if checksum == event.results_checksum and event.results_stable_at is not None:
        return checksum
    event.results_checksum = checksum
    event.results_stable_at = now
    if rows:
        event.status = "completed"
    return checksum


def results_are_stable(event: Event, now: datetime) -> bool:
    """Return whether a completed checksum has been unchanged for a day.

    Args:
        event: Event under consideration.
        now: Current clock.

    Returns:
        True when polling can stop.
    """
    if event.results_stable_at is None or not event.results_checksum:
        return False
    return now - event.results_stable_at >= timedelta(hours=24)


def _result_row(
    event: Event, distance: RaceDistance, row: ResultDraft, source_url: str
) -> RaceResult:
    """Result row."""
    finish = parse_clock(row.finish_clock) if row.finish_clock else None
    pace = None
    if finish is not None:
        pace = pace_sec_per_km(finish, distance.distance_km)
    return RaceResult(
        event_id=event.id,
        race_distance_id=distance.id,
        bib_number=row.bib_number,
        athlete_name=row.athlete_name,
        normalized_athlete_name=normalize_name(row.athlete_name),
        team_name=row.team_name,
        normalized_team_name=normalize_name(row.team_name),
        gender=row.gender,
        age_category=row.age_category,
        overall_rank=row.overall_rank,
        gender_rank=row.gender_rank,
        category_rank=row.category_rank,
        finish_time_seconds=finish,
        chip_time_seconds=finish,
        pace_sec_per_km=pace,
        status=row.status,
        source_result_url=source_url,
    )


def _recompute_stats(session: Session, event_id: uuid.UUID, distance: RaceDistance) -> None:
    """Recompute stats."""
    rows = session.scalars(
        select(RaceResult).where(RaceResult.race_distance_id == distance.id)
    ).all()
    finished = _finish_times(rows)
    dnf = [row for row in rows if row.status == "dnf"]
    total = len(rows) or 1
    stats = session.scalars(
        select(HistoricalEventStats).where(HistoricalEventStats.race_distance_id == distance.id),
    ).first()
    if stats is None:
        stats = HistoricalEventStats(event_id=event_id, race_distance_id=distance.id)
        session.add(stats)
    stats.finisher_count = len(finished)
    stats.dnf_rate_pct = round(100 * len(dnf) / total, 2)
    stats.winning_time_seconds = min(finished) if finished else None
    stats.median_time_seconds = int(statistics.median(finished)) if finished else None


def _finish_times(rows: Sequence[RaceResult]) -> list[int]:
    """Finish times."""
    found: list[int] = []
    for row in rows:
        if row.status == "finished" and row.finish_time_seconds:
            found.append(row.finish_time_seconds)
    return found


def run_adapter(
    session: Session,
    adapter: Adapter,
    page: FetchResult | None,
    error: Exception | None,
    *,
    within_days: int | None = None,
    now: datetime | None = None,
) -> ScrapeRun:
    """Run one adapter and keep a failure from aborting the caller.

    Args:
        session: Open database session.
        adapter: Source adapter.
        page: Fetched document, when the download worked.
        error: Download error, when the download failed.
        within_days: When set, only drafts in this many days are stored.
        now: Clock used for that window.

    Returns:
        The recorded scrape run.
    """
    run = ScrapeRun(source_id=adapter.source_id, status="success", finished_at=datetime.now(UTC))
    session.add(run)
    session.flush()
    if error is not None:
        return _fail(session, run, str(error))
    if page is None:
        return _fail(session, run, "missing page")
    try:
        drafts = adapter.discover(page)
    except AdapterNotImplementedError as exc:
        run.status = "skipped"
        run.error_summary = str(exc)
        return run
    except Exception as exc:
        return _fail(session, run, str(exc))
    for draft in _within(drafts, within_days, now):
        upsert_event(session, draft)
    return run


def _within(
    drafts: list[EventDraft], within_days: int | None, now: datetime | None
) -> list[EventDraft]:
    """Within."""
    if within_days is None:
        return drafts
    clock = now or datetime.now(UTC)
    start = clock.date()
    end = start + timedelta(days=within_days)
    return [item for item in drafts if start <= item.start_date <= end]


def _fail(session: Session, run: ScrapeRun, message: str) -> ScrapeRun:
    """Fail."""
    run.status = "failed"
    run.error_summary = message
    session.add(ScrapeRunError(scrape_run_id=run.id, message=message))
    return run
