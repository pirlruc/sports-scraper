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
    child_changes = replace_children(
        session, existing, draft.distances, complete=draft.distances_complete
    )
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
    """Find the closest name on a nearby date in the same municipality."""
    if not draft.municipality:
        return _find_without_place(session, draft)
    folded = normalize_name(draft.name)
    start = draft.start_date
    closeness = func.similarity(Event.normalized_name, folded)
    stmt = (
        select(Event)
        .where(
            closeness >= 0.6,
            Event.start_date >= start - timedelta(days=1),
            Event.start_date <= start + timedelta(days=1),
            func.unaccent(func.lower(Event.municipality))
            == func.unaccent(func.lower(draft.municipality)),
        )
        .order_by(closeness.desc(), Event.created_at)
    )
    return session.scalars(stmt).first() or _find_without_place(session, draft)


def _find_without_place(session: Session, draft: EventDraft) -> Event | None:
    """Match when a municipality is missing on one side.

    The place cannot confirm the match, so the date must be equal, the name must
    be almost equal, and the row must not already belong to the same source.
    """
    closeness = func.similarity(Event.normalized_name, normalize_name(draft.name))
    same_source = (
        select(EventSource.id)
        .where(EventSource.event_id == Event.id, EventSource.source_id == draft.source_id)
        .exists()
    )
    stmt = (
        select(Event)
        .where(
            closeness >= 0.85,
            Event.start_date == draft.start_date,
            Event.region == draft.region,
            ~same_source,
        )
        .order_by(closeness.desc(), Event.created_at)
    )
    if draft.municipality:
        stmt = stmt.where(Event.municipality == "")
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


def open_run(session: Session, source_id: str) -> ScrapeRun:
    """Start the record of one source scrape.

    Args:
        session: Open database session.
        source_id: Registry key.

    Returns:
        A run in the ``running`` state.
    """
    run = ScrapeRun(
        source_id=source_id,
        status="running",
        events_seen=0,
        events_new=0,
        raw_cards_found=0,
        pages_fetched=0,
        error_summary="",
    )
    session.add(run)
    session.flush()
    return run


def add_run_error(session: Session, run: ScrapeRun, message: str) -> None:
    """Attach one diagnostic to a run. A repeated message is stored once.

    Args:
        session: Open database session.
        run: The scrape run.
        message: What failed.
    """
    repeated = session.scalars(
        select(ScrapeRunError.id).where(
            ScrapeRunError.scrape_run_id == run.id, ScrapeRunError.message == message
        )
    ).first()
    if repeated is None:
        session.add(ScrapeRunError(scrape_run_id=run.id, message=message))
        session.flush()


def close_run(run: ScrapeRun, failure: str = "") -> None:
    """Finish a run.

    Args:
        run: The scrape run.
        failure: Why no calendar page could be read. Empty when one was.
    """
    run.finished_at = datetime.now(UTC)
    run.error_summary = failure
    run.status = "failed" if failure else "success"


def ingest_page(
    session: Session,
    run: ScrapeRun,
    adapter: Adapter,
    page: FetchResult,
    *,
    within_days: int | None = None,
    now: datetime | None = None,
) -> list[EventDraft]:
    """Parse one calendar page and store its events.

    Args:
        session: Open database session.
        run: The scrape run that counts them.
        adapter: Source adapter.
        page: Fetched document.
        within_days: When set, only drafts in this many days are stored.
        now: Clock used for that window.

    Returns:
        The drafts inside the window.
    """
    drafts = adapter.discover(page)
    selected = _within(drafts, within_days, now)
    run.pages_fetched += 1
    run.raw_cards_found += len(drafts)
    run.events_seen += len(selected)
    for draft in selected:
        try:
            with session.begin_nested():
                _, is_new = upsert_event_with_flag(session, draft)
            run.events_new += int(is_new)
        except Exception as exc:
            add_run_error(session, run, f"{draft.external_id}: {exc}")
    return selected


def run_adapter(
    session: Session,
    adapter: Adapter,
    page: FetchResult | None,
    error: Exception | None,
    *,
    within_days: int | None = None,
    now: datetime | None = None,
) -> ScrapeRun:
    """Run one adapter on one page and keep a failure from aborting the caller.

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
    run = open_run(session, adapter.source_id)
    failure = str(error) if error is not None else ""
    if page is None:
        failure = failure or "missing page"
    else:
        try:
            ingest_page(session, run, adapter, page, within_days=within_days, now=now)
        except AdapterNotImplementedError as exc:
            close_run(run, str(exc))
            run.status = "skipped"
            return run
        except Exception as exc:
            failure = str(exc)
    if failure:
        add_run_error(session, run, failure)
    close_run(run, failure)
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
