"""Unit tests for Tier 1A source adapters and date/RFC 5545 parsing."""

from datetime import date
from pathlib import Path

from sports_api.adapters import (
    AtrpAdapter,
    FpAtletismoAdapter,
    IslandsAdapter,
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


def test_generic_event_page_links_and_lengths() -> None:
    """Links are classified. Only short lines give lengths, so prose does not."""
    body = (
        b"<html><body><nav>1 km 2 km</nav><main><h1>Trail do Mar</h1><p>15 de julho de 2026</p>"
        b"<p>Estacionamento a 3 km</p><ul><li>Trail Longo - 25 km</li></ul>"
        b'<a href="/docs/regulamento.pdf">Regulamento</a>'
        b'<a href="/docs/guia-atleta.pdf">Guia do Atleta</a>'
        b'<a href="/tracks/25k.gpx">GPX</a>'
        b'<a href="/inscricao">Inscrever</a><a href="/resultados">Resultados</a></main></body></html>'
    )
    detail = FpAtletismoAdapter().detail(_page(body, "https://example.test/prova/1"))
    assert detail is not None
    assert detail.regulamento_url.endswith("regulamento.pdf")
    assert detail.guia_do_atleta_url.endswith("guia-atleta.pdf")
    assert [(race.name, race.distance_km) for race in detail.distances] == [("Trail Longo", 25)]
    assert detail.distances[0].gpx_url.endswith("25k.gpx")


def test_fpa_and_islands_adapters() -> None:
    """FPA TablePress and Islands HTML fallback parse drafts."""
    card = b'<article><h3><a href="/p">Trail do Mar 25 km</a></h3><span>15/07/2026</span></article>'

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
