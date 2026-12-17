"""Dedup, result stats, and scrape-run isolation."""

import hashlib
import statistics
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters import (
    Adapter,
    AdapterNotImplementedError,
    DistanceDraft,
    EventDraft,
    ResultDraft,
)
from sports_api.httpclient import FetchResult
from sports_api.models import (
    EnrollmentWindow,
    Event,
    EventSource,
    HistoricalEventStats,
    RaceDistance,
    RaceResult,
    ScrapeRun,
    ScrapeRunError,
)
from sports_api.textutil import (
    distance_bucket,
    normalize_name,
    pace_sec_per_km,
    parse_clock,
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
    _replace_children(session, existing, draft)
    return existing


def _find_existing(session: Session, draft: EventDraft) -> Event | None:
    """Find existing."""
    if not draft.municipality:
        return None
    folded = normalize_name(draft.name)
    stmt = select(Event).where(
        Event.normalized_name == folded,
        Event.start_date == draft.start_date,
        Event.municipality == draft.municipality,
    )
    return session.scalars(stmt).first()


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
        status="upcoming",
    )
    session.add(event)
    session.flush()
    _ensure_source(session, event, draft)
    _replace_children(session, event, draft)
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


def _replace_children(session: Session, event: Event, draft: EventDraft) -> None:
    """Replace children."""
    if not draft.distances:
        return
    session.query(EnrollmentWindow).filter(EnrollmentWindow.event_id == event.id).delete()
    session.query(RaceDistance).filter(RaceDistance.event_id == event.id).delete()
    for item in draft.distances:
        _add_distance(session, event, item)


def _add_distance(session: Session, event: Event, item: DistanceDraft) -> None:
    """Add distance."""
    distance = RaceDistance(
        event_id=event.id,
        name=item.name,
        normalized_name=normalize_name(item.name),
        sub_discipline=item.sub_discipline,
        distance_km=item.distance_km,
        distance_bucket=distance_bucket(item.sub_discipline, item.distance_km),
        elevation_gain_m=item.elevation_gain_m,
        elevation_loss_m=item.elevation_loss_m,
        gpx_url=item.gpx_url,
        itra_points=item.itra_points,
        utmb_index_category=item.utmb_index_category,
        spots_remaining=item.spots_remaining,
    )
    session.add(distance)
    session.flush()
    if item.price_cents is None or item.opens_at is None or item.closes_at is None:
        return
    session.add(
        EnrollmentWindow(
            event_id=event.id,
            race_distance_id=distance.id,
            phase_name=item.phase_name,
            opens_at=item.opens_at,
            closes_at=item.closes_at,
            price_cents=item.price_cents,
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
    session: Session, adapter: Adapter, page: FetchResult | None, error: Exception | None
) -> ScrapeRun:
    """Run one adapter and keep a failure from aborting the caller.

    Args:
        session: Open database session.
        adapter: Source adapter.
        page: Fetched document, when the download worked.
        error: Download error, when the download failed.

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
    for draft in drafts:
        upsert_event(session, draft)
    return run


def _fail(session: Session, run: ScrapeRun, message: str) -> ScrapeRun:
    """Fail."""
    run.status = "failed"
    run.error_summary = message
    session.add(ScrapeRunError(scrape_run_id=run.id, message=message))
    return run
