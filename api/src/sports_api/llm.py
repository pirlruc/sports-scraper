"""Server-side OpenAI-compatible structured extraction with content-hash caching."""

import hashlib
import threading
from datetime import UTC, date, datetime

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy.orm import Session

from sports_api.adapters_types import HTMLParser
from sports_api.llm_merge import apply_llm_extraction
from sports_api.llm_schema import LlmExtractionOut, scrub_pii
from sports_api.models import Event
from sports_api.pdftext import PdfRejectedError, extract_pdf_text
from sports_api.prose import RulesExtractor, model_id_for
from sports_api.settings import Settings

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


class DailyBudget:
    """Thread-safe daily call counter for server-side LLM enrichment."""

    def __init__(self) -> None:
        """Initialize an empty daily counter."""
        self._lock = threading.Lock()
        self._day: date = datetime.now(UTC).date()
        self._used = 0

    def consume(self, limit: int, *, today: date | None = None) -> bool:
        """Consume one call when under ``limit`` for ``today``.

        Args:
            limit: Maximum LLM calls allowed per UTC day.
            today: Optional date override for tests.

        Returns:
            True if a call slot was granted, False if budget is exhausted.
        """
        day = today or datetime.now(UTC).date()
        with self._lock:
            if day != self._day:
                self._day = day
                self._used = 0
            if limit <= 0 or self._used >= limit:
                return False
            self._used += 1
            return True

    def reset(self) -> None:
        """Reset the budget counter (for tests)."""
        with self._lock:
            self._day = datetime.now(UTC).date()
            self._used = 0


_BUDGET = DailyBudget()


def reset_llm_budget() -> None:
    """Reset the module-level daily LLM budget counter."""
    _BUDGET.reset()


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
    if not _BUDGET.consume(settings.llm_daily_budget):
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
