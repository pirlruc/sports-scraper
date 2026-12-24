"""Settings, logs, prose, PDF rejection, seed, and the process entry."""

import io
from pathlib import Path

import pytest
from pypdf import PdfWriter

from sports_api.config import Settings, load_settings, validate_settings
from sports_api.logging import REDACTED, configure_logging, get_logger, redact
from sports_api.main import build, serve
from sports_api.pdftext import PdfRejectedError, extract_pdf_text
from sports_api.prose import EVAL_CASES, FakeModel, RulesExtractor, loads_fields
from sports_api.seed import seed_if_requested

KEY = "k" * 32


def test_settings_refuse(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test settings refuse."""
    monkeypatch.delenv("API_KEY", raising=False)
    with pytest.raises(SystemExit):
        validate_settings(Settings(api_key=""))
    with pytest.raises(SystemExit):
        validate_settings(Settings(api_key="change-me"))
    with pytest.raises(SystemExit):
        validate_settings(Settings(api_key=KEY, bind_host="0.0.0.0", local_publish=False))
    validate_settings(Settings(api_key=KEY, bind_host="0.0.0.0", local_publish=True))
    with pytest.raises(SystemExit, match="at least 24"):
        validate_settings(Settings(api_key=KEY[:23]))
    validate_settings(Settings(api_key=KEY[:24]))
    assert Settings(cors_origins=" http://a , ,http://b ").origin_list() == ["http://a", "http://b"]
    monkeypatch.setenv("API_KEY", "real-key-from-env")
    assert load_settings().api_key == "real-key-from-env"


def test_redaction_and_prose() -> None:
    """Test redaction and prose."""
    configure_logging()
    event = redact(None, "info", {"api_key": "secret", "event": "ready"})
    assert event == {"api_key": REDACTED, "event": "ready"}
    assert get_logger() is not None
    sample = EVAL_CASES[0]
    fields = RulesExtractor().extract(sample["text"])
    assert "manta" in fields.mandatory_gear_summary
    assert fields.bib_pickup_info


def test_model_client_labels() -> None:
    """Test model client labels."""
    fake = FakeModel({"refund_transfer_policy": "sem reembolso"})
    assert fake.extract("ignored").refund_transfer_policy == "sem reembolso"
    parsed = loads_fields('{"mandatory_gear_summary":"apito"}')
    assert parsed.mandatory_gear_summary == "apito"


def test_pdf_roundtrip() -> None:
    """Test pdf roundtrip."""
    document = PdfWriter()
    document.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    document.write(buffer)
    text = extract_pdf_text(buffer.getvalue())
    assert isinstance(text, str)
    with pytest.raises(PdfRejectedError):
        extract_pdf_text(b"not a pdf")
    with pytest.raises(PdfRejectedError):
        extract_pdf_text(b"%PDF" + b"x" * 3_000_000)


def test_seed_and_build(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test seed and build."""
    idle = settings.model_copy(update={"seed_demo": False})
    seed_if_requested(idle)
    seeded = settings.model_copy(update={"seed_demo": True, "cache_dir": tmp_path})
    seed_if_requested(seeded)
    seed_if_requested(seeded)
    app = build(seeded)
    assert app.title == "sports-scraper"
    monkeypatch.setattr("sports_api.main.uvicorn.run", lambda *_a, **_k: None)
    monkeypatch.setenv("API_KEY", settings.api_key)
    monkeypatch.setenv("DATABASE_URL", settings.database_url)
    serve()


def test_printed_settings_show_no_secret() -> None:
    """A traceback or a log line can carry them."""
    shown = repr(Settings(api_key=KEY, database_url="postgresql://sports:hidden-word@db/sports"))
    assert KEY not in shown
    assert "hidden-word" not in shown
