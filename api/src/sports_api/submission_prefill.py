"""Read the race of a web page to fill the submission form. Nothing is stored."""

from datetime import date

import httpx
from sqlalchemy.orm import Session

from sports_api.adapters_types import EventDraft
from sports_api.discovery_model import GAPS, read_with_model
from sports_api.discovery_page import Verdict, verify
from sports_api.elevation import FETCH_ERRORS, shared_client
from sports_api.httpcache import CachingClient, fetch_cached
from sports_api.httpclient import FetchResult
from sports_api.llm import document_text
from sports_api.present import ApiError
from sports_api.schema_submissions import SubmissionPrefillOut
from sports_api.settings import Settings
from sports_api.urls import require_http_url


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
        session: Database session, for the page cache and the model budget.
        url: Page of the race.
        settings: Fetch and model settings.
        today: Earliest race day accepted.
        client: Optional client for tests.
        transport: Optional model transport for tests.

    Returns:
        The facts that the page states.

    Raises:
        ApiError: The address is wrong, the page cannot be fetched, or it holds no race.
    """
    address = require_http_url(url, "url", ApiError)
    if not address:
        raise ApiError(400, "bad_url", "url must be a valid http/https URL")
    page = _fetched(session, address, settings, client)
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
    if verdict.draft is not None or verdict.reason not in GAPS or not settings.llm_in_use():
        return verdict, None
    found = read_with_model(session, document_text(page.body), settings, transport)
    if found is None or found.start_date < today:
        return verdict, None
    return verify(page, today, 0, found, by_model=True), found


def _fetched(
    session: Session, url: str, settings: Settings, client: CachingClient | None
) -> FetchResult:
    """Fetch the page through the safe client, which checks the address and robots.txt."""
    try:
        page = fetch_cached(session, client or shared_client(settings), url)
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
