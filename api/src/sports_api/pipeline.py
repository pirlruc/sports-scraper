"""Dedup, change tracking, and scrape-run isolation."""

from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sports_api.adapters import (
    Adapter,
    AdapterNotImplementedError,
    CalendarAdapter,
    EventDraft,
)
from sports_api.aliases import kept_id
from sports_api.attributes import competitions_in_name, timing_of_source
from sports_api.circuits import circuits_in
from sports_api.config import load_settings
from sports_api.editions import edition_and_key
from sports_api.gazetteer import fill_missing
from sports_api.httpclient import FetchResult
from sports_api.locks import stored_span
from sports_api.matching import limits_from, linked_event, race_of_draft
from sports_api.models import Event, EventSource, ScrapeRun, ScrapeRunError
from sports_api.pipeline_changes import tracked
from sports_api.pipeline_children import replace_children
from sports_api.pipeline_merge import (
    coords_precision,
    merge_event_draft,
    merge_search_text,
    price_span,
)
from sports_api.pipeline_status import source_says_cancelled
from sports_api.places import settle_place
from sports_api.textutil import normalize_name, slug_for, tidy_name
from sports_api.urls import safe_http_url

# A calendar may list its whole archive. Older races are not stored.
_RECENT = timedelta(days=30)
_MAX_ID = 120
_FINISHED = frozenset({"completed", "cancelled"})
EDITION_GAP = timedelta(days=180)


@dataclass(frozen=True)
class IngestedPage:
    """What one calendar page gave."""

    drafts: list[EventDraft]
    understood: bool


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
    # A caller can use its draft again, and the merge below changes the dates of this one.
    draft = replace(draft)
    settle_draft(draft)
    existing = find_existing(session, draft)
    if existing is None:
        return _insert_event(session, draft), True
    with tracked(session, existing):
        settle_dates(existing, draft, _ensure_source(session, existing, draft))
        merge_event_draft(existing, draft)
        replace_children(session, existing, draft.distances, complete=draft.distances_complete)
        _agree_on_prices(session, existing)
    return existing, False


def _agree_on_prices(session: Session, event: Event) -> None:
    """Give an event with several sources the prices of all its phases.

    Each source knows only its own, so the last one read would win on every crawl.
    """
    if event.source_count > 1:
        low, high = stored_span(session, event.id)
        if low is not None:
            event.price_min_cents, event.price_max_cents = low, high


def settle_draft(draft: EventDraft) -> None:
    """Give a draft its official place, its stored identity, a tidy name, and possible dates.

    Do this before any comparison with stored events. Doing it twice changes nothing.

    Args:
        draft: Parsed event.
    """
    settle_place(draft)
    draft.external_id = stored_id(draft.external_id)
    draft.name = tidy_name(draft.name)
    if draft.end_date is not None and draft.end_date < draft.start_date:
        # A calendar can hold a slip such as ``27/03 a 28/02``. Nothing says which month is right.
        draft.end_date = None


def stored_id(external_id: str) -> str:
    """Return an identity that fits its column.

    Args:
        external_id: Identity from the source, often a whole address.

    Returns:
        The same text, or its SHA-256 when it is too long.
    """
    if len(external_id) <= _MAX_ID:
        return external_id
    return sha256(external_id.encode()).hexdigest()


def find_existing(session: Session, draft: EventDraft) -> Event | None:
    """Find the source row first, then the same race from another source.

    A page that now announces the next edition does not match the finished one.

    Args:
        session: Open database session.
        draft: Settled event.

    Returns:
        The stored event, or None.
    """
    linked = _find_by_source(session, draft)
    if linked is not None and not is_next_edition(linked, draft.start_date):
        return linked
    return _find_equal(session, draft) or linked_event(
        session, race_of_draft(draft), limits_from(load_settings())
    )


def _find_equal(session: Session, draft: EventDraft) -> Event | None:
    """Find the row with the same name, day, and town. The table allows only one."""
    if not draft.municipality:
        return None
    stmt = select(Event).where(
        Event.normalized_name == normalize_name(draft.name),
        Event.start_date == draft.start_date,
        Event.municipality == draft.municipality,
    )
    return session.scalars(stmt).first()


def is_next_edition(event: Event, announced: date) -> bool:
    """Return whether a date belongs to a later edition of a finished race.

    A race that was not run yet is postponed instead, however late the new date is.

    Args:
        event: Stored event.
        announced: Race day on the page.

    Returns:
        True when the stored race is over and the date is half a year or more later.
    """
    return event.status in _FINISHED and announced - event.start_date >= EDITION_GAP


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


def _insert_event(session: Session, draft: EventDraft) -> Event:
    """Insert event."""
    low, high = price_span(draft)
    edition, key = edition_and_key(draft.name)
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
        locality=draft.locality,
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
        series_key=key,
        edition_number=edition,
        competitions=competitions_in_name(draft.name),
        circuits=sorted({*draft.circuits, *circuits_in(draft.name)}),
        timing_provider=timing_of_source(draft.source_id, draft.results_url),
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
    settle_dates(event, draft, _ensure_source(session, event, draft))
    replace_children(session, event, draft.distances)
    return event


def unique_event_slug(session: Session, base: str) -> str:
    """Return a unique event slug derived from ``base``."""
    slug = base
    suffix = 2
    while _slug_is_taken(session, slug):
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


def _slug_is_taken(session: Session, slug: str) -> bool:
    """Return whether an event has a slug, or had it before it was merged."""
    if session.scalars(select(Event.id).where(Event.slug == slug)).first() is not None:
        return True
    return kept_id(session, None, slug) is not None


def _unique_slug(session: Session, draft: EventDraft) -> str:
    """Unique slug."""
    base = slug_for(draft.name, draft.start_date.year, draft.municipality)
    return unique_event_slug(session, base)


def settle_dates(event: Event, draft: EventDraft, link: EventSource) -> None:
    """Keep the date of the race unless this source changed what it says.

    Two sources can disagree for months. Without this, each crawl would move the
    race twice and report both moves.

    Args:
        event: Stored event.
        draft: Incoming event. It takes the stored dates when they stand.
        link: The source, with what it said before.
    """
    said = (draft.start_date, draft.end_date or draft.start_date)
    before = (link.announced_start, link.announced_end)
    link.announced_start, link.announced_end = said
    news = before[0] is not None and before != said
    if "dates" in event.locked_fields or (event.source_count > 1 and not news):
        draft.start_date, draft.end_date = event.start_date, event.end_date


def _ensure_source(session: Session, event: Event, draft: EventDraft) -> EventSource:
    """Return the source link, stored if needed, and refresh ``Event.source_count``."""
    stmt = select(EventSource).where(
        EventSource.source_id == draft.source_id,
        EventSource.external_id == draft.external_id,
    )
    link = session.scalars(stmt).first()
    if link is not None and link.event_id != event.id:
        _archive_link(session, link)
        link = None
    if link is None:
        link = EventSource(
            event_id=event.id,
            source_id=draft.source_id,
            source_url=safe_http_url(draft.source_url),
            external_id=draft.external_id,
        )
        session.add(link)
        session.flush()
    counted = session.scalar(
        select(func.count()).select_from(EventSource).where(EventSource.event_id == event.id)
    )
    event.source_count = int(counted or 0)
    return link


def _archive_link(session: Session, link: EventSource) -> None:
    """Keep the source of a finished edition, and free its identity for the next one."""
    link.external_id = stored_id(f"{link.external_id}#{link.event_id}")
    link.source_url = ""
    session.flush()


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
        rejected={},
        queries_used=0,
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


def close_run(run: ScrapeRun, failure: str = "", *, understood: bool = True) -> None:
    """Finish a run.

    A run that read its calendar and parsed nothing ends as ``warning``. The
    site has most likely changed its markup.

    Args:
        run: The scrape run.
        failure: Why no calendar page could be read. Empty when one was.
        understood: Whether any calendar page parsed, or was rightly empty.
    """
    run.finished_at = datetime.now(UTC)
    if failure:
        run.status, run.error_summary = "failed", failure
    elif not understood:
        run.status = "warning"
        run.error_summary = f"no event parsed from {run.raw_cards_found} cards"
    else:
        run.status, run.error_summary = "success", ""


def ingest_page(
    session: Session,
    run: ScrapeRun,
    adapter: Adapter,
    page: FetchResult,
    *,
    within_days: int | None = None,
    now: datetime | None = None,
) -> IngestedPage:
    """Parse one calendar page and store its events.

    Args:
        session: Open database session.
        run: The scrape run that counts them.
        adapter: Source adapter.
        page: Fetched document.
        within_days: When set, only drafts in this many days are stored.
        now: Clock used for that window.

    Returns:
        The drafts inside the window, and whether the page was understood.
    """
    drafts = adapter.discover(page)
    selected = _within(drafts, within_days, now)
    understood = _count_page(run, adapter, page, len(drafts))
    run.events_seen += len(selected)
    for draft in selected:
        try:
            with session.begin_nested():
                _, is_new = upsert_event_with_flag(session, draft)
            run.events_new += int(is_new)
        except Exception as exc:
            add_run_error(session, run, f"{draft.external_id}: {exc}")
    return IngestedPage(selected, understood)


def _count_page(run: ScrapeRun, adapter: Adapter, page: FetchResult, parsed: int) -> bool:
    """Update the counters. Return whether the page was understood."""
    shown, empty = parsed, False
    if isinstance(adapter, CalendarAdapter):
        shown = max(parsed, adapter.count_cards(page))
        empty = adapter.is_empty_calendar(page)
    run.raw_cards_found += shown
    run.pages_fetched += 1
    return bool(parsed) or empty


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
    understood = True
    if page is None:
        failure = failure or "missing page"
    else:
        try:
            ingested = ingest_page(session, run, adapter, page, within_days=within_days, now=now)
            understood = ingested.understood
        except AdapterNotImplementedError as exc:
            close_run(run, str(exc))
            run.status = "skipped"
            return run
        except Exception as exc:
            failure = str(exc)
    if failure:
        add_run_error(session, run, failure)
    close_run(run, failure, understood=understood)
    return run


def _within(
    drafts: list[EventDraft], within_days: int | None, now: datetime | None
) -> list[EventDraft]:
    """Keep the drafts of the window. Without one, only races long past are dropped."""
    if now is None and within_days is None:
        return drafts
    today = (now or datetime.now(UTC)).date()
    start = today - _RECENT if within_days is None else today
    end = date.max if within_days is None else today + timedelta(days=within_days)
    return [item for item in drafts if start <= item.start_date <= end]
