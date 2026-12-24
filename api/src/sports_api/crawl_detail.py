"""Event pages and linked documents of one source."""

from dataclasses import replace
from datetime import datetime, timedelta
from html import escape

from rapidfuzz import fuzz

from sports_api.adapters import EventDraft
from sports_api.adapters_types import PAGE_CAP
from sports_api.config import Settings
from sports_api.crawl_context import Crawl, url_is_denied
from sports_api.httpcache import due_first
from sports_api.httpclient import FetchResult
from sports_api.llm import LlmBudgetError, apply_reading, read_document
from sports_api.llm_profiles import model_profile
from sports_api.modalities import DEFAULT_TYPE, classify_event
from sports_api.models import Event
from sports_api.pipeline import add_run_error, find_existing, upsert_event
from sports_api.pipeline_changes import tracked
from sports_api.places import find_municipality
from sports_api.textutil import normalize_name

# A race this close is read again daily, any other race weekly.
_NEAR_DAYS = 30
_NEAR_AGE = timedelta(hours=20)
_FAR_AGE = timedelta(days=7)
# A page title says something about a race only when it carries its name.
_TITLE = 90


def read_details(crawl: Crawl, listed: list[EventDraft]) -> None:
    """Read the event pages that are due, oldest first, up to the cap.

    Args:
        crawl: The running scrape.
        listed: Events found on the calendar.
    """
    by_url = _detail_targets(crawl, listed)
    fresh_since = {url: _fresh_since(draft, crawl.now) for url, draft in by_url.items()}
    cap = crawl.settings.detail_page_cap if crawl.settings is not None else PAGE_CAP
    for url in due_first(crawl.session, list(by_url), fresh_since, crawl.now)[:cap]:
        page = crawl.fetch(url)
        if page is not None:
            _store_detail(crawl, page, by_url[url])
        crawl.session.commit()
    tidy_listed(crawl, [draft for draft in listed if draft.source_url not in by_url])


def _detail_targets(crawl: Crawl, listed: list[EventDraft]) -> dict[str, EventDraft]:
    """Map each event page worth reading to its calendar entry."""
    if not crawl.adapter.has_pages:
        return {}
    calendars = set(crawl.adapter.calendar_urls())
    return {
        draft.source_url: draft
        for draft in listed
        if draft.source_url not in calendars and _wants_detail(draft, crawl.now, crawl.settings)
    }


def _wants_detail(draft: EventDraft, now: datetime, settings: Settings | None = None) -> bool:
    """Return whether a listed event has a page worth reading. Past races do not."""
    return (
        bool(draft.source_url)
        and draft.start_date >= now.date()
        and not url_is_denied(draft.source_url, settings)
    )


def _fresh_since(draft: EventDraft, now: datetime) -> datetime:
    """Return the instant after which an earlier read of the page still counts."""
    near = draft.start_date <= now.date() + timedelta(days=_NEAR_DAYS)
    return now - (_NEAR_AGE if near else _FAR_AGE)


def _store_detail(crawl: Crawl, page: FetchResult, listed: EventDraft) -> None:
    """Merge one event page into its listed event, then read its documents."""
    try:
        richer = crawl.adapter.detail(page)
        if richer is None:
            tidy_listed(crawl, [listed])
            return
        with crawl.session.begin_nested():
            saved = upsert_event(crawl.session, merge_detail(listed, richer))
    except Exception as exc:
        crawl.fail(listed.source_url, exc)
        return
    if crawl.settings is not None:
        enrich_event(crawl, saved, page)


def merge_detail(listed: EventDraft, richer: EventDraft) -> EventDraft:
    """Combine a calendar entry with its event page.

    The calendar entry identifies the event. The page adds what the entry lacks.
    The page text is long, so it never decides the name, date, or youth flag. The
    title of the page can give a type to a race whose entry says nothing about it.

    Args:
        listed: Draft from the calendar.
        richer: Draft from the event page.

    Returns:
        One draft under the calendar's identity.
    """
    event_type, sub_discipline = _better_type(listed, richer.name)
    return replace(
        richer,
        external_id=listed.external_id,
        source_url=listed.source_url,
        name=listed.name,
        start_date=listed.start_date,
        end_date=richer.end_date or listed.end_date,
        event_type=event_type,
        sub_discipline=sub_discipline,
        is_youth=listed.is_youth,
        region=listed.region if listed.municipality else richer.region,
        municipality=_better_place(listed.municipality, richer.municipality),
        distances=richer.distances or listed.distances,
        district=listed.district or richer.district,
        certifications=sorted({*listed.certifications, *richer.certifications}),
        circuits=sorted({*listed.circuits, *richer.circuits}),
    )


def _better_type(listed: EventDraft, title: str) -> tuple[str, str]:
    """Return the type of the entry, or the one in the page title when it has only the default."""
    same_race = fuzz.token_set_ratio(normalize_name(listed.name), normalize_name(title)) >= _TITLE
    if listed.event_type != DEFAULT_TYPE or not same_race:
        return listed.event_type, listed.sub_discipline
    event_type, sub_discipline, _ = classify_event(title)
    return event_type, sub_discipline


def _better_place(listed: str, richer: str) -> str:
    """Prefer the place that names a municipality. The calendar wins a tie of two towns."""
    town, page_town = find_municipality(listed), find_municipality(richer)
    if page_town is not None and town in {None, page_town}:
        # The page can also name the village.
        return richer
    return listed or richer


def enrich_event(crawl: Crawl, event: Event, page: FetchResult) -> None:
    """Read the event page by rules and the model, and its regulamento by rules only.

    The regulations are long, so the model reads them only when an operator asks.

    Args:
        crawl: The running scrape.
        event: Stored event.
        page: Its fetched page.
    """
    _enrich_one(crawl, event, page.url, page.body)
    reg_url = event.regulamento_url
    if reg_url and not url_is_denied(reg_url, crawl.settings):
        # The page above left the row locked, and an operator can edit while the document loads.
        crawl.session.commit()
        regulamento = crawl.fetch(reg_url)
        if regulamento is not None:
            _enrich_one(crawl, event, reg_url, regulamento.body, with_model=False)


def tidy_listed(crawl: Crawl, listed: list[EventDraft]) -> None:
    """Let the model read what a calendar says about the races that have no page of their own.

    Args:
        crawl: The running scrape.
        listed: Drafts of the calendar. Past races are left out.
    """
    settings = crawl.settings
    if settings is None or not model_profile(crawl.session, settings, "worker").ready:
        return
    for draft in listed:
        event = (
            find_existing(crawl.session, draft) if draft.start_date >= crawl.now.date() else None
        )
        if event is not None:
            url = f"listing:{draft.source_id}:{draft.external_id}"
            _enrich_one(crawl, event, url, _listing_page(draft))
            crawl.session.commit()


def _listing_page(draft: EventDraft) -> bytes:
    """Write a calendar entry as a page."""
    place = ", ".join(part for part in (draft.municipality, draft.district) if part)
    rows = [f"{item.name}: {item.distance_km:g} km" for item in draft.distances]
    lines = [draft.name, draft.start_date.isoformat(), place, draft.organizer_name, *rows]
    body = "".join(f"<p>{escape(line)}</p>" for line in lines if line)
    return f"<html><body>{body}</body></html>".encode()


def _enrich_one(
    crawl: Crawl, event: Event, url: str, body: bytes, *, with_model: bool = True
) -> None:
    """Read one document. A model failure keeps what the rules found."""
    if crawl.settings is None:
        return
    # No row stays locked while the model reads. An operator can edit meanwhile.
    crawl.session.commit()
    try:
        reading = read_document(
            crawl.session,
            url,
            body,
            crawl.settings,
            name=event.name,
            with_model=with_model,
            now=crawl.now,
        )
        if reading is None:
            return
        with crawl.session.begin_nested(), tracked(crawl.session, event):
            apply_reading(crawl.session, event, reading)
    except Exception as exc:
        crawl.fail(url, exc)
        return
    if isinstance(reading.failure, LlmBudgetError):
        _report_budget(crawl, reading.failure)
    elif reading.failure is not None:
        crawl.fail(url, reading.failure)


def _report_budget(crawl: Crawl, failure: LlmBudgetError) -> None:
    """Report a spent budget once per run, not once per race."""
    if not crawl.budget_spent:
        crawl.budget_spent = True
        add_run_error(crawl.session, crawl.run, str(failure))
