"""Server-side OpenAI-compatible structured extraction with content-hash caching."""

import hashlib

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy.orm import Session

from sports_api.adapters_types import HTMLParser
from sports_api.llm_budget import DailyBudget, consume_llm_slot, reset_llm_budget
from sports_api.llm_merge import apply_llm_extraction
from sports_api.llm_schema import LlmExtractionOut, scrub_pii
from sports_api.models import Event
from sports_api.pdftext import PdfRejectedError, extract_pdf_text
from sports_api.prose import RulesExtractor, model_id_for
from sports_api.settings import Settings

__all__ = [
    "DailyBudget",
    "enrich_event_from_document",
    "extract_structured_from_text",
    "reset_llm_budget",
]

_SYSTEM_PROMPT = (
    "Extract factual Portuguese running/trail race metadata as strict JSON matching "
    "event_type, sub_discipline, is_youth, regulamento_url, guia_do_atleta_url, "
    "mandatory_gear_summary, bib_pickup_info, refund_transfer_policy, and distances. "
    "Never include athlete names, emails, or phone numbers."
)


class _ChoiceMessage(BaseModel):
    """Chat completion assistant message."""

    model_config = ConfigDict(extra="ignore")
    content: str = ""


class _Choice(BaseModel):
    """Chat completion choice."""

    model_config = ConfigDict(extra="ignore")
    message: _ChoiceMessage = _ChoiceMessage()


class _ChatResponse(BaseModel):
    """OpenAI-compatible chat completion response."""

    model_config = ConfigDict(extra="ignore")
    choices: list[_Choice] = []


def extract_structured_from_text(
    text: str,
    settings: Settings,
    *,
    transport: httpx.BaseTransport | None = None,
) -> LlmExtractionOut | None:
    """Call the configured OpenAI-compatible endpoint and validate JSON output.

    Args:
        text: Cleaned document text.
        settings: Server-side LLM configuration and limits.
        transport: Optional httpx transport for offline tests.

    Returns:
        Validated ``LlmExtractionOut`` or ``None`` if disabled, over budget, or invalid.
    """
    model = model_id_for(settings.llm_base_url, settings.llm_model, settings.llm_api_key)
    if not model or not text.strip():
        return None
    if not consume_llm_slot(settings.llm_daily_budget):
        return None
    clipped = text.strip()[: settings.llm_max_chars]
    endpoint = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": clipped},
        ],
    }
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
    try:
        with httpx.Client(transport=transport, timeout=30) as client:
            response = client.post(endpoint, json=payload, headers=headers)
        if response.status_code != 200:
            return None
        parsed = _ChatResponse.model_validate_json(response.content)
        if not parsed.choices or not parsed.choices[0].message.content:
            return None
        return LlmExtractionOut.model_validate_json(parsed.choices[0].message.content)
    except (httpx.HTTPError, ValidationError):
        return None


def _document_text(body: bytes, *, is_pdf: bool) -> str:
    """Extract clean text from a PDF or HTML document."""
    if is_pdf or body.startswith(b"%PDF"):
        try:
            return extract_pdf_text(body)
        except PdfRejectedError:
            return ""
    parser = HTMLParser(body)
    if parser.body is None:
        return body.decode("utf-8", errors="replace")
    return parser.body.text(separator=" ", strip=True)


def enrich_event_from_document(
    session: Session,
    event: Event,
    body: bytes,
    settings: Settings,
    *,
    is_pdf: bool = False,
    transport: httpx.BaseTransport | None = None,
) -> bool:
    """Enrich ``event`` deterministically first, then via LLM only on hash change.

    Args:
        session: Open database session.
        event: Target event row.
        body: Raw HTML or PDF bytes.
        settings: Server-side LLM configuration.
        is_pdf: Force PDF text extraction when True.
        transport: Optional httpx transport for offline tests.

    Returns:
        True if enrichment ran, False if skipped by content-hash cache or empty text.
    """
    if not body:
        return False
    digest = hashlib.sha256(body).hexdigest()
    if event.extraction_sha256 == digest:
        return False
    text = _document_text(body, is_pdf=is_pdf)
    if not text.strip():
        return False
    _apply_rules(event, text)
    model = model_id_for(settings.llm_base_url, settings.llm_model, settings.llm_api_key)
    extracted = extract_structured_from_text(text, settings, transport=transport) if model else None
    if extracted is not None:
        apply_llm_extraction(session, event, extracted)
        event.extracted_by_model = model
    else:
        event.extracted_by_model = event.extracted_by_model or "rules"
    event.extraction_sha256 = digest
    return True


def _apply_rules(event: Event, text: str) -> None:
    """Fill empty logistics prose fields using deterministic Portuguese headings."""
    found = RulesExtractor().extract(text)
    if not event.mandatory_gear_summary and found.mandatory_gear_summary:
        event.mandatory_gear_summary = scrub_pii(found.mandatory_gear_summary)
    if not event.bib_pickup_info and found.bib_pickup_info:
        event.bib_pickup_info = scrub_pii(found.bib_pickup_info)
    if not event.refund_transfer_policy and found.refund_transfer_policy:
        event.refund_transfer_policy = scrub_pii(found.refund_transfer_policy)
