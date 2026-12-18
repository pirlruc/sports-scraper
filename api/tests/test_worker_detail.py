"""Branch coverage tests for worker detail enrichment and HTML link edges."""

from sqlalchemy.orm import Session

from sports_api.adapters import FpAtletismoAdapter, Lap2GoAdapter, SkipAdapter
from sports_api.adapters_html import extract_doc_links
from sports_api.adapters_types import HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.settings import Settings
from sports_api.worker import _save_detail, _upsert_detail_page
from tests.test_pipeline import _draft


def test_extract_doc_links_ignores_bad_and_unrelated_hrefs() -> None:
    """Skip non-http hrefs and unrecognized navigation links."""
    html = b'<a href="javascript:alert(1)">bad</a><a href="/sobre">Sobre</a>'
    assert extract_doc_links(HTMLParser(html), "https://example.test/") == {}


def test_fpa_table_row_without_href_uses_page_url() -> None:
    """FPA TablePress row with no anchor falls back to page URL."""
    html = b"<table><tbody><tr><td>10/10/2026</td><td>Trail Sem Link</td><td>Porto</td></tr></tbody></table>"
    drafts = FpAtletismoAdapter().discover(
        FetchResult("https://fpatletismo.pt/calendario/", 200, html, "", False)
    )
    assert len(drafts) == 1 and drafts[0].source_url == "https://fpatletismo.pt/calendario/"


def test_worker_save_detail_and_upsert_detail_branches(session: Session) -> None:
    """Cover detail fetch enrichment with settings, non-detail adapter, and detail errors."""
    detail_html = (
        b"<html><body><h1>Trail da Serra</h1><p>15/07/2026</p>"
        b"<p>Equipamento obrigatorio: manta.</p></body></html>"
    )
    page = FetchResult("https://example.test/list", 200, b"", "", False)
    draft = _draft("lap2go")
    draft.source_url = "https://example.test/event/1"
    cfg = Settings(api_key="test-api-key-0123456789")

    def _ok(url: str) -> FetchResult:
        return FetchResult(url, 200, detail_html, "", False)

    assert _save_detail(session, Lap2GoAdapter(), _ok, page, draft, cfg) is True
    _upsert_detail_page(session, SkipAdapter("stopandgo"), page, _ok, cfg)
