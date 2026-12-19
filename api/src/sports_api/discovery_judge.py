"""Judge one address: check it, read it, and keep the race that holds up."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sports_api.adapters_types import Adapter, CalendarAdapter, EventDraft
from sports_api.crawl_context import Crawl, fetch_page
from sports_api.crawl_detail import enrich_event
from sports_api.discovery_model import GAPS, read_with_model
from sports_api.discovery_page import SOURCE_ID, Verdict, verify
from sports_api.discovery_store import listed_elsewhere, remember
from sports_api.discovery_urls import Rules, refusal, url_digest
from sports_api.httpclient import (
    DeniedHostError,
    FetchResult,
    RobotsDeniedError,
    UnsafeAddressError,
)
from sports_api.llm import document_text
from sports_api.models import Event
from sports_api.pipeline import find_existing, upsert_event_with_flag
from sports_api.textutil import normalize_name

_REFUSED = (DeniedHostError, RobotsDeniedError, UnsafeAddressError)
# A failed page is tried on the next run. Any other page rests for four weeks.
_REST = {"fetch_failed": timedelta(days=6), "past": timedelta(days=180)}
_REST_DEFAULT = timedelta(days=28)


@dataclass(frozen=True)
class Candidate:
    """One address to look at, and the lane it came from."""

    url: str
    lane: str
    source_id: str = ""


@dataclass
class Search:
    """The state of one run."""

    crawl: Crawl
    registry: Mapping[str, Adapter]
    rules: Rules
    minimum: int
    known: set[str]
    skip: set[str]
    seen: set[str] = field(default_factory=set)
    attempts: int = 0
    # The terms of a search API can forbid any trace of its results.
    may_remember: bool = True

    def reject(self, reason: str) -> None:
        """Count a page that was turned down. The address is not kept."""
        run = self.crawl.run
        run.rejected = {**run.rejected, reason: run.rejected.get(reason, 0) + 1}


def consider(search: Search, candidate: Candidate) -> FetchResult | None:
    """Check, read, and judge one address.

    Args:
        search: The running search, whose counters are updated.
        candidate: The address.

    Returns:
        The page, or None when none was read.
    """
    digest = url_digest(candidate.url)
    if digest in search.seen:
        return None
    search.seen.add(digest)
    search.crawl.run.raw_cards_found += 1
    reason = _before_reading(search, candidate, digest)
    if reason:
        search.reject(reason)
        return None
    search.crawl.session.commit()
    search.attempts += 1
    page, error = fetch_page(search.crawl.fetcher, candidate.url)
    if page is None:
        reason = "refused" if isinstance(error, _REFUSED) else "fetch_failed"
    else:
        search.crawl.run.pages_fetched += 1
        reason = _judge(search, candidate, page)
    if reason:
        search.reject(reason)
        _rest(search, candidate, digest, reason)
    search.crawl.session.commit()
    return page


def _rest(search: Search, candidate: Candidate, digest: str, reason: str) -> None:
    """Skip a rejected page for a while, when its lane allows a trace of it."""
    if candidate.lane == "own" or (candidate.lane == "search" and not search.may_remember):
        return
    rest = _REST.get(reason, _REST_DEFAULT)
    remember(search.crawl.session, digest, search.crawl.now + rest)


def _before_reading(search: Search, candidate: Candidate, digest: str) -> str:
    """Return why an address is not worth a request."""
    if candidate.lane == "own":
        return refusal(candidate.url, search.rules)
    reason = refusal(candidate.url, search.rules, own_allowed=candidate.lane == "sitemap")
    if reason:
        return reason
    if digest in search.known:
        return "known"
    return "examined" if digest in search.skip else ""


def _judge(search: Search, candidate: Candidate, page: FetchResult) -> str:
    """Store the race of a page, or return why it has none."""
    moved = url_digest(page.url) != url_digest(candidate.url)
    if moved:
        end = Candidate(page.url, candidate.lane)
        reason = _before_reading(search, end, url_digest(page.url))
        if reason:
            return reason
    try:
        verdict = _verdict(search, candidate, page)
        if verdict.draft is None:
            return verdict.reason
        return _store(search, verdict.draft, page)
    except Exception as exc:
        # The text of a database or parser error can quote the page.
        search.crawl.fail(SOURCE_ID, RuntimeError(type(exc).__name__))
        return "error"


def _verdict(search: Search, candidate: Candidate, page: FetchResult) -> Verdict:
    """Judge a page, with the help of the adapter when the site has one."""
    adapter = search.registry.get(candidate.source_id)
    known = adapter.detail(page) if isinstance(adapter, CalendarAdapter) else None
    today, settings = search.crawl.now.date(), search.crawl.settings
    verdict = verify(page, today, search.minimum, known)
    if verdict.reason not in GAPS or settings is None:
        return verdict
    found = read_with_model(search.crawl.session, document_text(page.body), settings)
    if found is None or found.start_date < today:
        return verdict
    return verify(page, today, search.minimum, found, by_model=True)


def _store(search: Search, draft: EventDraft, page: FetchResult) -> str:
    """Insert or refresh a race, unless a calendar already has it."""
    session = search.crawl.session
    stored = find_existing(session, draft)
    if stored is not None and listed_elsewhere(session, stored):
        return "duplicate"
    if stored is None and _looks_listed(session, draft):
        return "duplicate"
    with session.begin_nested():
        event, is_new = upsert_event_with_flag(session, draft)
    search.crawl.run.events_seen += 1
    search.crawl.run.events_new += int(is_new)
    enrich_event(search.crawl, event, page)
    return ""


def _looks_listed(session: Session, draft: EventDraft) -> bool:
    """Return whether the town already has a race with a similar name that day."""
    closeness = func.similarity(Event.normalized_name, normalize_name(draft.name))
    stmt = select(Event.id).where(
        closeness >= 0.3,
        Event.start_date == draft.start_date,
        Event.municipality == draft.municipality,
    )
    return session.scalars(stmt).first() is not None
