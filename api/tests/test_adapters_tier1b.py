"""Unit tests for Tier 1B opt-in gating and parsing."""

from pathlib import Path

import pytest

from sports_api.adapters import (
    AcorrerAdapter,
    build_registry,
    is_adapter_disabled,
)
from sports_api.httpclient import FetchResult


def _page(body: bytes, url: str = "https://example.test/eventos") -> FetchResult:
    """Build a synthetic FetchResult."""
    return FetchResult(url=url, status_code=200, body=body, etag="", from_cache=False)


def test_tier1b_disabled_by_default_and_tier1a_enabled() -> None:
    """By default Tier 1B, excluded hosts, and discovery without a page budget are off."""
    off = build_registry(Path("src/sports_api/islands.yml"), private_noncommercial=False)
    disabled = {source for source, adapter in off.items() if is_adapter_disabled(adapter)}
    assert disabled == {
        *("acorrer", "all4running", "aminhacorrida", "fpatletismo", "portugal_running"),
        *("racefinder", "search_discovery", "stopandgo"),
    }


def test_tier1b_enabled_parses_cards_and_details() -> None:
    """Opted-in Tier 1B adapters parse cards and detail pages."""
    on = build_registry(Path("src/sports_api/islands.yml"), private_noncommercial=True)
    card = b'<article><h2><a href="/e/1">Trail Kids 5 km</a></h2><p>12/09/2026</p></article>'
    assert on["acorrer"].discover(_page(card))[0].is_youth is True

    detail = b"<html><body><h1>Trail Kids 5 km</h1><p>12/09/2026</p></body></html>"
    assert AcorrerAdapter(enabled=True).detail(_page(detail)) is not None
    with pytest.raises(Exception, match="stopandgo"):
        on["stopandgo"].discover(_page(card))
