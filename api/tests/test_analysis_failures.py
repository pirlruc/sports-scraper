"""Documents and models that fail."""

from pathlib import Path

import httpx
import pytest
from sqlalchemy.orm import Session

from sports_api import analysis
from sports_api.analysis import analyse_event
from tests.analysiskit import LINK, Site, linked, refused
from tests.editkit import crawled
from tests.llmkit import FakeService, chat, llm_settings


def test_documents_that_cannot_be_read(session: Session, tmp_path: Path) -> None:
    """Each reason has its own code, and the model is not asked."""
    event, settings = crawled(session), llm_settings()
    assert refused(session, event, settings) == "no_document"
    assert refused(session, event, settings, b"not a pdf") == "bad_pdf"
    event.regulamento_url = LINK
    session.commit()
    denied, missing = Site(tmp_path, status=0), Site(tmp_path, status=404)
    assert refused(session, event, settings, client=denied) == "document_unavailable"
    assert refused(session, event, settings, client=missing) == "document_unavailable"
    blank = Site(tmp_path, b"<html><body><nav>Menu</nav></body></html>")
    assert refused(session, event, settings, client=blank) == "no_text"


def test_a_model_that_fails(session: Session, tmp_path: Path) -> None:
    """A spent budget and a wrong answer are told apart."""
    event, site = linked(session), Site(tmp_path)
    broken = FakeService(httpx.Response(500))
    assert refused(session, event, llm_settings(), client=site, service=broken) == "llm_failed"
    spent = llm_settings(budget=0)
    assert refused(session, event, spent, client=site) == "llm_budget"


def test_an_uploaded_pdf_is_read(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """A long text is cut, and the answer says so."""
    event, service = crawled(session), FakeService(chat({}))
    settings = llm_settings().model_copy(update={"llm_analysis_max_chars": 5})
    monkeypatch.setattr(analysis, "extract_pdf_text", lambda _body, **_caps: "Regulamento")
    out = analyse_event(session, str(event.id), b"%PDF", settings, transport=service.transport)
    assert out.truncated
    assert b"Regul" in service.requests[0].content
    assert b"Regulamento" not in service.requests[0].content
