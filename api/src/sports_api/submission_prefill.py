"""Read the race of a web page to fill the submission form. Nothing is stored."""

import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as DeadlineError
from datetime import date

import httpx
from sqlalchemy import Connection, Engine
from sqlalchemy.orm import Session

from sports_api.adapters_types import EventDraft
from sports_api.config import Settings
from sports_api.discovery_model import GAPS, read_with_model
from sports_api.discovery_page import Verdict, verify
from sports_api.elevation import FETCH_ERRORS, shared_client
from sports_api.httpcache import CachingClient
from sports_api.httpclient import FetchResult, download_deadline
from sports_api.llm import document_text
from sports_api.present import ApiError
from sports_api.schema_submissions import SubmissionPrefillOut
from sports_api.urls import require_http_url

# The proxy in front gives up after 30 seconds. The answer must come, or fail, before that.
DEADLINE_SECONDS = 25.0
# The reading runs in these threads, so a slow site holds one of them, not the request.
_READERS = ThreadPoolExecutor(max_workers=8, thread_name_prefix="prefill")


def prefill_submission(
    session: Session,
    url: str,
    settings: Settings,
    today: date,
    *,
    client: CachingClient | None = None,
    transport: httpx.BaseTransport | None = None,
) -> SubmissionPrefillOut:
    """Read one coming race from a page, by rules first and then by the model.

    Args:
        session: Database session. The reading opens its own on the same database.
        url: Page of the race.
        settings: Fetch and model settings.
        today: Earliest race day accepted.
        client: Optional client for tests.
        transport: Optional model transport for tests.

    Returns:
        The facts that the page states.

    Raises:
        ApiError: The address is wrong, the page cannot be fetched, it holds no race, or the
            reading took longer than ``DEADLINE_SECONDS``.
    """
    address = require_http_url(url, "url", ApiError)
    if not address:
        raise ApiError(400, "bad_url", "url must be a valid http/https URL")
    # This request waits for the reading, and holds no connection meanwhile.
    session.commit()
    give_up_at = time.monotonic() + DEADLINE_SECONDS
    reading = _READERS.submit(
        _read_page, session.get_bind(), address, settings, today, client, transport, give_up_at
    )
    try:
        return reading.result(timeout=DEADLINE_SECONDS)
    except DeadlineError as exc:
        reading.cancel()
        raise _too_late() from exc


def _too_late() -> ApiError:
    """Return the answer to a reading without time left."""
    return ApiError(504, "prefill_timeout", "the page took too long to read")


def _read_page(
    database: Engine | Connection,
    address: str,
    settings: Settings,
    today: date,
    client: CachingClient | None,
    transport: httpx.BaseTransport | None,
    give_up_at: float,
) -> SubmissionPrefillOut:
    """Fetch the page and read its race."""
    with download_deadline(give_up_at - time.monotonic()):
        page = _fetched(address, settings, client)
    if time.monotonic() >= give_up_at:
        # The visitor has the answer that it took too long. A model would be paid for nobody.
        raise _too_late()
    # The request can end before this thread does, and its session ends with it.
    with Session(database) as session:
        verdict, found = _read(session, page, settings, today, transport)
    if verdict.reason == "no_municipality":
        # The person picks the town in the form, so a race without one still helps.
        verdict = verify(page, today, 0, found, by_model=found is not None, townless=True)
    return _answer(_draft_of(verdict), "rules" if found is None else "model")


def _read(
    session: Session,
    page: FetchResult,
    settings: Settings,
    today: date,
    transport: httpx.BaseTransport | None,
) -> tuple[Verdict, EventDraft | None]:
    """Read by rules, and ask the model only when they miss the day or the town."""
    verdict = verify(page, today, 0)
    if verdict.draft is not None or verdict.reason not in GAPS:
        return verdict, None
    found = read_with_model(session, document_text(page.body), settings, transport, use="prefill")
    if found is None or found.start_date < today:
        return verdict, None
    return verify(page, today, 0, found, by_model=True), found


def _fetched(url: str, settings: Settings, client: CachingClient | None) -> FetchResult:
    """Fetch the page through the safe client, which checks the address and robots.txt.

    The page of a visitor is not cached: it would put a file on the volume for any address.
    """
    try:
        page = (client or shared_client(settings)).fetch(url)
    except FETCH_ERRORS as exc:
        raise ApiError(502, "page_unavailable", "the page could not be fetched") from exc
    if page.status_code != 200:
        raise ApiError(502, "page_unavailable", "the page could not be fetched")
    return page


def _draft_of(verdict: Verdict) -> EventDraft:
    """Return the race, or say why the page has none."""
    if verdict.draft is None:
        raise ApiError(422, "no_race", f"no coming race was found on the page: {verdict.reason}")
    return verdict.draft


def _answer(draft: EventDraft, read_by: str) -> SubmissionPrefillOut:
    """Keep the fields of the form. The page is the official one."""
    found = SubmissionPrefillOut.model_validate(draft, from_attributes=True)
    region = found.region if found.municipality else ""
    return found.model_copy(update={"read_by": read_by, "region": region})
