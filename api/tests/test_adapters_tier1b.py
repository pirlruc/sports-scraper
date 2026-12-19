"""Unit tests for Tier 1B opt-in gating and parsing."""

from datetime import date
from pathlib import Path

import pytest

from sports_api.adapters import (
    AcorrerAdapter,
    AMinhaCorridaAdapter,
    PortugalRunningAdapter,
    build_registry,
    is_adapter_disabled,
)
from sports_api.httpclient import FetchResult


def _page(body: bytes, url: str = "https://example.test/eventos") -> FetchResult:
    """Build a synthetic FetchResult."""
    return FetchResult(url=url, status_code=200, body=body, etag="", from_cache=False)


def test_tier1b_disabled_by_default_and_tier1a_enabled() -> None:
    """Default registry disables Tier 1B and excluded hosts while enabling Tier 1A."""
    off = build_registry(Path("src/sports_api/islands.yml"), private_noncommercial=False)
    disabled = (
        "fpatletismo",
        "all4running",
        "portugal_running",
        "aminhacorrida",
        "acorrer",
        "stopandgo",
        "racefinder",
    )
    enabled = (
        "atrp",
        "islands",
        "lap2go",
        "trilhoperdido",
        "recordepessoal",
        "xistarca",
        "werun",
        "runporto",
        "maratonaclube",
        "aaporto",
        "aaalgarve",
        "adac",
        "aamadeira",
    )
    assert all(is_adapter_disabled(off[sid]) for sid in disabled)
    assert all(not is_adapter_disabled(off[sid]) for sid in enabled)


def test_tier1b_enabled_parses_sitemap_cards_and_details() -> None:
    """Opted-in Tier 1B adapters parse sitemaps, cards, and detail pages."""
    on = build_registry(Path("src/sports_api/islands.yml"), private_noncommercial=True)
    sitemap = (
        b"<urlset><url><loc>https://www.portugalrunning.com/trail-2026-08-02/</loc></url></urlset>"
    )
    pr_drafts = on["portugal_running"].discover(_page(sitemap))
    assert len(pr_drafts) == 1 and pr_drafts[0].start_date == date(2026, 8, 2)

    card = b'<article><h2><a href="/e/1">Trail Kids 5 km</a></h2><p>12/09/2026</p></article>'
    assert on["aminhacorrida"].discover(_page(card))[0].is_youth is True
    assert on["acorrer"].discover(_page(card))[0].name == "Trail Kids 5 km"
    assert on["portugal_running"].discover(_page(b"<bad-xml")) == []
    assert on["portugal_running"].discover(_page(card))[0].name == "Trail Kids 5 km"

    detail = b"<html><body><h1>Trail Kids 5 km</h1><p>12/09/2026</p></body></html>"
    assert all(
        cls.detail(_page(detail)) is not None
        for cls in (
            PortugalRunningAdapter(enabled=True),
            AMinhaCorridaAdapter(enabled=True),
            AcorrerAdapter(enabled=True),
        )
    )
    with pytest.raises(Exception, match="stopandgo"):
        on["stopandgo"].discover(_page(card))
