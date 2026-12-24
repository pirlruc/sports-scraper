"""Propose facts of an event from its regulations. Nothing is stored."""

import httpx
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.circuits import settle_circuits
from sports_api.config import Settings
from sports_api.elevation import FETCH_ERRORS, shared_client
from sports_api.httpcache import CachingClient, fetch_cached
from sports_api.llm import document_text, extract_structured_from_text
from sports_api.llm_profiles import model_profile
from sports_api.llm_schema import LlmDistanceOut, LlmExtractionOut, LlmWindowOut
from sports_api.llm_transport import LlmBudgetError, LlmError
from sports_api.models import EnrollmentWindow, Event, RaceDistance
from sports_api.pdftext import PdfRejectedError, extract_pdf_text
from sports_api.pipeline_children import match_stored
from sports_api.present import ApiError, _event_or_404
from sports_api.schema_edit import (
    MAX_CIRCUITS,
    DistanceEdit,
    DistanceFactsEdit,
    EventFactsEdit,
    EventProposal,
    PhaseEdit,
)
from sports_api.schema_edit_out import AnalysisOut
from sports_api.textutil import normalize_name

MAX_UPLOAD = 10_000_000
_MAX_PAGES = 60


def analyse_event(
    session: Session,
    event_id: str,
    upload: bytes,
    settings: Settings,
    *,
    client: CachingClient | None = None,
    transport: httpx.BaseTransport | None = None,
) -> AnalysisOut:
    """Read the regulations of an event with the model, and say what would change.

    Args:
        session: Open database session.
        event_id: Id or slug.
        upload: A PDF. Without one, the stored link is read.
        settings: Server-side LLM configuration and limits.
        client: Optional client for the link.
        transport: Optional httpx transport for offline tests of the model.

    Returns:
        A proposal in the shape of an edit.

    Raises:
        ApiError: No model is configured, the document cannot be read, or the model failed.
    """
    profile = model_profile(session, settings, "analysis")
    if not profile.ready:
        raise ApiError(409, "analysis_off", "no language model is configured")
    event = _event_or_404(session, event_id)
    limits = settings.model_copy(update={"body_limit_bytes": MAX_UPLOAD})
    text = _text_of(upload) if upload else _linked_text(session, event, limits, client)
    if not text.strip():
        raise ApiError(422, "no_text", "the document has no text, it may be a scan")
    try:
        answer = extract_structured_from_text(
            session,
            text,
            profile,
            transport=transport,
        )
    except LlmBudgetError as exc:
        raise ApiError(429, "llm_budget", "the daily budget of the model is spent") from exc
    except LlmError as exc:
        raise ApiError(502, "llm_failed", "the model gave no usable answer") from exc
    read = answer or LlmExtractionOut()
    proposal, shown = _proposal(session, event, read)
    quotes = read.quotes()
    return AnalysisOut(
        model=profile.model,
        truncated=len(text.strip()) > profile.max_chars,
        proposal=proposal,
        evidence={name: quotes[name] for name in proposal.facts.model_fields_set & quotes.keys()},
        distance_evidence=shown,
    )


def _text_of(body: bytes) -> str:
    """Read an uploaded PDF. It is not stored, because regulations can name people."""
    try:
        return extract_pdf_text(body, max_bytes=MAX_UPLOAD, max_pages=_MAX_PAGES)
    except PdfRejectedError as exc:
        raise ApiError(422, "bad_pdf", "the file is not a PDF of at most 10 MB") from exc


def _linked_text(
    session: Session, event: Event, settings: Settings, client: CachingClient | None
) -> str:
    """Read the document behind the stored link."""
    link = event.regulamento_url
    if not link:
        raise ApiError(422, "no_document", "the event has no link to its regulations")
    try:
        page = fetch_cached(session, client or shared_client(settings), link, release=True)
    except FETCH_ERRORS as exc:
        raise ApiError(502, "document_unavailable", "the document could not be fetched") from exc
    if page.status_code != 200:
        raise ApiError(502, "document_unavailable", "the document could not be fetched")
    return _text_of(page.body) if page.body.startswith(b"%PDF") else document_text(page.body)


def _proposal(
    session: Session, event: Event, answer: LlmExtractionOut
) -> tuple[EventProposal, list[str]]:
    """Keep what the model states and the stored event does not have, with its quotes."""
    stmt = select(RaceDistance).where(RaceDistance.event_id == event.id)
    free = list(session.scalars(stmt.order_by(RaceDistance.distance_km, RaceDistance.id)))
    found: list[DistanceEdit] = []
    shown: list[str] = []
    for item in answer.distances:
        row = match_stored(free, normalize_name(item.name), item.distance_km, item.sub_discipline)
        if row is not None:
            free.remove(row)
        edit = _distance(session, row, item)
        if row is None or edit.phases or edit.facts.model_fields_set:
            found.append(edit)
            shown.append(" … ".join([item.evidence, *(phase.evidence for phase in item.windows)]))
    news = _news(event, answer, EventFactsEdit)
    news.pop("circuits", None)
    if set(settle_circuits(answer.circuits)) - set(event.circuits):
        # A document names some of the circuits, so it adds to the stored ones.
        every = sorted({*event.circuits, *settle_circuits(answer.circuits)})
        news["circuits"] = every[:MAX_CIRCUITS]
    return EventProposal(facts=EventFactsEdit.model_validate(news), distances=found), shown


def _distance(session: Session, row: RaceDistance | None, item: LlmDistanceOut) -> DistanceEdit:
    """Propose one distance. A known one keeps its name and gets only what differs."""
    facts = _news(row, item, DistanceFactsEdit)
    if row is not None:
        facts.pop("name", None)
    phases = [_phase(window) for window in item.windows]
    if row is not None and _priced(session, row) == {_key(phase) for phase in phases}:
        phases = []
    return DistanceEdit(
        id=row.id if row is not None else None,
        facts=DistanceFactsEdit.model_validate(facts),
        phases=phases or None,
    )


def _news(row: object | None, answer: BaseModel, edit: type[BaseModel]) -> dict[str, object]:
    """Return what the answer states and the row has not. Silence and "no" are no news."""
    found: dict[str, object] = {}
    for name in type(answer).model_fields.keys() & edit.model_fields.keys():
        value: object = getattr(answer, name)
        if value not in (None, "", False) and value != getattr(row, name, None):
            found[name] = value
    return found


def _phase(window: LlmWindowOut) -> PhaseEdit:
    """Turn a phase that the model read into one that can be stored."""
    return PhaseEdit(
        phase_name=window.phase_name,
        opens_at=window.opens_at,
        closes_at=window.closes_at,
        price_cents=window.price_cents,
        federated_price_cents=window.federated_price_cents,
        insurance_cents=window.insurance_cents,
    )


def _priced(session: Session, row: RaceDistance) -> set[tuple[object, int]]:
    """Return the closing day and price of each stored phase."""
    stmt = select(EnrollmentWindow).where(EnrollmentWindow.race_distance_id == row.id)
    return {(phase.closes_at.date(), phase.price_cents) for phase in session.scalars(stmt)}


def _key(phase: PhaseEdit) -> tuple[object, int]:
    """Return the closing day and price of a proposed phase."""
    return phase.closes_at.date(), phase.price_cents
