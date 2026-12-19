"""HTML link and table-row edges."""

from sports_api.adapters_html import extract_doc_links
from sports_api.adapters_types import HTMLParser


def test_extract_doc_links_ignores_bad_and_unrelated_hrefs() -> None:
    """Skip non-http hrefs and unrecognized navigation links."""
    html = b'<a href="javascript:alert(1)">bad</a><a href="/sobre">Sobre</a>'
    assert extract_doc_links(HTMLParser(html), "https://example.test/") == {}
