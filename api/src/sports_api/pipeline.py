"""Dedup and scrape-run isolation."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sports_api.adapters import (
    Adapter,
    AdapterNotImplementedError,
    EventDraft,
)
from sports_api.gazetteer import fill_missing
from sports_api.httpclient import FetchResult
from sports_api.models import (
    Event,
    EventSource,
    ScrapeRun,
    ScrapeRunError,
)
from sports_api.pipeline_children import replace_children
from sports_api.pipeline_status import source_says_cancelled
from sports_api.textutil import (
    normalize_name,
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
    had_coords = draft.latitude is not None and draft.longitude is not None
    event.district, event.latitude, event.longitude = fill_missing(
        event.district, event.latitude, event.longitude, draft.municipality
    )
    event.coords_precision = _coords_precision(had_coords, event.latitude, event.longitude)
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
    _update_coords_precision(event, draft)


def _update_coords_precision(event: Event, draft: EventDraft) -> None:
    """Fill missing coordinates and keep ``coords_precision`` consistent."""
    had_coords = event.latitude is not None and event.longitude is not None
    event.district, event.latitude, event.longitude = fill_missing(
        event.district, event.latitude, event.longitude, draft.municipality
    )
    draft_has_coords = draft.latitude is not None and draft.longitude is not None
    if event.coords_precision == "none" or draft_has_coords:
        event.coords_precision = _coords_precision(
            draft_has_coords or had_coords,
            event.latitude,
            event.longitude,
        )


def _coords_precision(had_exact: bool, lat: float | None, lon: float | None) -> str:
    """Return the coordinate precision label for stored coordinates."""
    if lat is None or lon is None:
        return "none"
    return "exact" if had_exact else "municipality"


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
