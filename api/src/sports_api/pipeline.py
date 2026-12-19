"""Dedup, change tracking, and scrape-run isolation."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sports_api.adapters import Adapter, AdapterNotImplementedError, EventDraft
from sports_api.gazetteer import fill_missing
from sports_api.httpclient import FetchResult
from sports_api.models import Event, EventSource, ScrapeRun, ScrapeRunError
from sports_api.pipeline_changes import record_event_changes, snapshot_event
from sports_api.pipeline_children import replace_children
from sports_api.pipeline_merge import (
    coords_precision,
    merge_event_draft,
    merge_search_text,
    price_span,
)
from sports_api.pipeline_status import source_says_cancelled
from sports_api.textutil import normalize_name, series_key, slug_for
from sports_api.urls import safe_http_url


def upsert_event(session: Session, draft: EventDraft) -> Event:
    """Insert an event or merge it into the matching row.

    Args:
        session: Open database session.
        draft: Parsed event.

    Returns:
        The stored event.
    """
    event, _ = upsert_event_with_flag(session, draft)
    return event


def upsert_event_with_flag(session: Session, draft: EventDraft) -> tuple[Event, bool]:
    """Insert an event or merge it, returning ``(event, is_new)``.

    Args:
        session: Open database session.
        draft: Parsed event.

    Returns:
        Stored event and whether it was newly inserted.
    """
    existing = _find_existing(session, draft)
    if existing is None:
        return _insert_event(session, draft), True
    before = snapshot_event(existing)
    merge_event_draft(existing, draft)
    _ensure_source(session, existing, draft)
    child_changes = replace_children(session, existing, draft.distances)
    record_event_changes(session, existing, before, child_changes)
    return existing, False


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
    """Find by normalized name, start date, and municipality (matching events_dedup)."""
    if not draft.municipality:
        return None
    folded = normalize_name(draft.name)
    start = draft.start_date
    stmt = select(Event).where(
        func.similarity(Event.normalized_name, folded) >= 0.6,
        Event.start_date >= start - timedelta(days=1),
        Event.start_date <= start + timedelta(days=1),
        func.unaccent(func.lower(Event.municipality))
        == func.unaccent(func.lower(draft.municipality)),
    )
    return session.scalars(stmt).first()


def _insert_event(session: Session, draft: EventDraft) -> Event:
    """Insert event."""
    low, high = price_span(draft)
    event = Event(
        name=draft.name,
        slug=_unique_slug(session, draft),
        normalized_name=normalize_name(draft.name),
        search_text=merge_search_text("", draft),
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
        official_url=safe_http_url(draft.official_url),
        registration_url=safe_http_url(draft.registration_url),
        regulamento_url=safe_http_url(draft.regulamento_url),
        guia_do_atleta_url=safe_http_url(draft.guia_do_atleta_url),
        news_url=safe_http_url(draft.news_url),
        results_url=safe_http_url(draft.results_url),
        results_published_at=draft.results_published_at,
        organizer_name=draft.organizer_name,
        is_youth=draft.is_youth,
        circuits_and_certifications=sorted(set(draft.certifications)),
        status="cancelled" if source_says_cancelled(draft) else "upcoming",
        series_key=series_key(draft.name),
        last_seen_at=datetime.now(UTC),
        price_min_cents=low,
        price_max_cents=high,
    )
    had_coords = draft.latitude is not None and draft.longitude is not None
    event.district, event.latitude, event.longitude = fill_missing(
        event.district, event.latitude, event.longitude, draft.municipality
    )
    event.coords_precision = coords_precision(had_coords, event.latitude, event.longitude)
    session.add(event)
    session.flush()
    _ensure_source(session, event, draft)
    replace_children(session, event, draft.distances)
    return event


def unique_event_slug(session: Session, base: str) -> str:
    """Return a unique event slug derived from ``base``."""
    slug = base
    suffix = 2
    while session.scalars(select(Event.id).where(Event.slug == slug)).first() is not None:
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


def _unique_slug(session: Session, draft: EventDraft) -> str:
    """Unique slug."""
    base = slug_for(draft.name, draft.start_date.year, draft.municipality)
    return unique_event_slug(session, base)


def _ensure_source(session: Session, event: Event, draft: EventDraft) -> None:
    """Ensure source link exists and refresh ``Event.source_count``."""
    stmt = select(EventSource).where(
        EventSource.source_id == draft.source_id,
        EventSource.external_id == draft.external_id,
    )
    if session.scalars(stmt).first() is None:
        session.add(
            EventSource(
                event_id=event.id,
                source_id=draft.source_id,
                source_url=safe_http_url(draft.source_url),
                external_id=draft.external_id,
            ),
        )
        session.flush()
    counted = session.scalar(
        select(func.count()).select_from(EventSource).where(EventSource.event_id == event.id)
    )
    event.source_count = int(counted or 0)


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
    run = ScrapeRun(source_id=adapter.source_id, status="running")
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
        run.finished_at = datetime.now(UTC)
        return run
    except Exception as exc:
        return _fail(session, run, str(exc))
    selected = _within(drafts, within_days, now)
    run.events_seen = len(selected)
    new_count = 0
    for draft in selected:
        try:
            with session.begin_nested():
                _, is_new = upsert_event_with_flag(session, draft)
            if is_new:
                new_count += 1
        except Exception as exc:
            session.add(
                ScrapeRunError(
                    scrape_run_id=run.id,
                    message=f"{draft.external_id}: {exc}",
                )
            )
    run.events_new = new_count
    run.status = "success"
    run.finished_at = datetime.now(UTC)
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
    run.finished_at = datetime.now(UTC)
    session.add(ScrapeRunError(scrape_run_id=run.id, message=message))
    return run
