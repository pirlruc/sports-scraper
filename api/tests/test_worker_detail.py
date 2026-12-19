"""HTML link and table-row edges."""

from sports_api.adapters import FpAtletismoAdapter
from sports_api.adapters_html import extract_doc_links
from sports_api.adapters_types import HTMLParser
from sports_api.httpclient import FetchResult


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
