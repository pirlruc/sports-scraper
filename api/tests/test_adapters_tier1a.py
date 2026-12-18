"""Unit tests for Tier 1A source adapters and date/RFC 5545 parsing."""

from datetime import date
from pathlib import Path

from sports_api.adapters import (
    AtrpAdapter,
    FpAtletismoAdapter,
    IslandsAdapter,
    Lap2GoAdapter,
    RecordePessoalAdapter,
    TrilhoPerdidoAdapter,
    XistarcaAdapter,
)
from sports_api.adapters_html import parse_pt_date
from sports_api.httpclient import FetchResult


def _page(body: bytes, url: str = "https://example.test/eventos") -> FetchResult:
    """Build a synthetic FetchResult."""
    return FetchResult(url=url, status_code=200, body=body, etag="", from_cache=False)


def test_parse_pt_dates() -> None:
    """Parse ISO, DMY, and Portuguese month-name dates safely."""
    assert parse_pt_date("2026-05-10") == date(2026, 5, 10)
    assert parse_pt_date("14/06/2026") == date(2026, 6, 14)
    assert parse_pt_date("21 de junho de 2026") == date(2026, 6, 21)
    assert parse_pt_date("31/02/2026") is None
    assert parse_pt_date("sem data") is None


def test_atrp_unfolding_multiday_and_empty_warning() -> None:
    """Unfold RFC 5545 folded lines and resolve exclusive multi-day DTEND."""
    ics = (
        b"BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:atrp-1\r\n"
        b"SUMMARY:Ultra Trail \r\n da Serra 50 km\r\n"
        b"DTSTART;VALUE=DATE:20260613\r\nDTEND;VALUE=DATE:20260615\r\n"
        b"LOCATION:Sintra, Lisboa\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
    )
    drafts = AtrpAdapter().discover(_page(ics))
    assert len(drafts) == 1
    assert (drafts[0].name, drafts[0].start_date, drafts[0].end_date) == (
        "Ultra Trail da Serra 50 km",
        date(2026, 6, 13),
        date(2026, 6, 14),
    )
    assert drafts[0].sub_discipline == "ultra_trail"
    assert AtrpAdapter().discover(_page(b"<html><body>empty</body></html>")) == []


def test_aspnet_tier1a_adapters_and_detail_links() -> None:
    """Lap2Go, TrilhoPerdido, and RecordePessoal parse cards and detail document links."""
    card = (
        b'<div class="event-card"><h3><a href="/prova/1">Trail do Mar 25 km</a></h3>'
        b'<span>15/07/2026</span><span class="local">Funchal</span></div>'
    )
    detail_html = (
        b"<html><body><h1>Trail do Mar 25 km</h1><p>15 de julho de 2026 Madeira</p>"
        b'<a href="/docs/regulamento.pdf">Regulamento</a>'
        b'<a href="/docs/guia-atleta.pdf">Guia do Atleta</a>'
        b'<a href="/tracks/25k.gpx">GPX</a>'
        b'<a href="/inscricao">Inscrever</a><a href="/resultados">Resultados</a></body></html>'
    )
    for adapter in (Lap2GoAdapter(), TrilhoPerdidoAdapter(), RecordePessoalAdapter()):
        found = adapter.discover(_page(card))
        assert len(found) == 1 and found[0].region == "madeira"
        detail = adapter.detail(_page(detail_html, "https://example.test/prova/1"))
        assert detail is not None
        assert detail.regulamento_url.endswith("regulamento.pdf")
        assert detail.guia_do_atleta_url.endswith("guia-atleta.pdf")
        assert detail.distances[0].gpx_url.endswith("25k.gpx")


def test_xistarca_fpa_and_islands_adapters() -> None:
    """Xistarca WP JSON, FPA TablePress, and Islands HTML fallback parse drafts."""
    wp_json = (
        b'[{"id":42,"link":"https://xistarca.pt/eventos/10k","date":"2026-09-20T09:00:00",'
        b'"title":{"rendered":"Corrida 10 km Lisboa"},"excerpt":{"rendered":"Estrada 10 km"}}]'
    )
    card = b'<article><h3><a href="/p">Trail do Mar 25 km</a></h3><span>15/07/2026</span></article>'
    assert XistarcaAdapter().discover(_page(wp_json))[0].event_type == "road"
    assert XistarcaAdapter().discover(_page(card))[0].name == "Trail do Mar 25 km"

    fpa_html = (
        b'<table class="tablepress"><tbody><tr><td>10/10/2026</td>'
        b'<td><a href="/prova">Corta-Mato Nacional</a></td><td>Coimbra</td></tr></tbody></table>'
    )
    fpa = FpAtletismoAdapter().discover(_page(fpa_html))
    assert (
        len(fpa) == 1 and fpa[0].event_type == "cross_country" and fpa[0].certifications == ["FPA"]
    )

    islands = IslandsAdapter(Path("src/sports_api/islands.yml"))
    assert islands.discover(_page(card))[0].name == "Trail do Mar 25 km"
    assert (
        islands.detail(_page(b"<html><body><h1>A</h1><p>10/10/2026</p></body></html>")) is not None
    )
