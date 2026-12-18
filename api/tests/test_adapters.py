"""Fixture parsers for ATRP, StopAndGo, and island JSON-LD."""

import json
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sports_api.adapters import PAGE_CAP, SOURCE_IDS, IslandsAdapter, build_registry, page_urls
from sports_api.httpclient import FetchResult as Page


def _page(body: bytes, url: str = "https://example.test/races") -> Page:
    """Page."""
    return Page(url=url, status_code=200, body=body, etag="", from_cache=False)


def test_registry_has_eight_sources() -> None:
    """Test registry has eight sources."""
    registry = build_registry(Path(__file__).parents[1] / "src/sports_api/islands.yml")
    assert set(registry) == set(SOURCE_IDS)
    islands = registry["islands"]
    assert isinstance(islands, IslandsAdapter)
    assert len(islands.urls()) == 2


def test_atrp_jsonld_and_html() -> None:
    """Test atrp jsonld and html."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    html = b"""
    <script type="application/ld+json">
    {"@type":"SportsEvent","name":"MIUT","startDate":"2026-04-25","sport":"trail",
     "location":{"address":{"addressLocality":"Santana"},
     "geo":{"latitude":"32.8","longitude":"-16.9"}}}
    </script>
    """
    drafts = registry["atrp"].discover(_page(html))
    assert drafts[0].municipality == "Santana"
    assert drafts[0].region == "madeira"
    assert drafts[0].certifications == ["ATRP"]
    assert drafts[0].latitude == 32.8
    assert drafts[0].distances == []
    article = (
        b'<article class="race"><h2>Serra</h2><time datetime="2026-05-01"></time>'
        b'<span class="municipality">Ponta Delgada</span></article>'
    )
    parsed = registry["atrp"].discover(_page(article))
    assert parsed[0].region == "azores"


def _ical_page() -> bytes:
    """Synthetic calendar with one event."""
    return b"""BEGIN:VCALENDAR
BEGIN:VEVENT
UID:prova-ficticia
SUMMARY:Trail Ficticio 10 km
DTSTART:20260425
LOCATION:Santana, Madeira
URL:https://example.test/prova-ficticia
END:VEVENT
END:VCALENDAR
"""


def test_atrp_ical_fields() -> None:
    """An iCal event keeps the public fields."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    draft = registry["atrp"].discover(_page(_ical_page()))[0]
    assert draft.name == "Trail Ficticio 10 km"
    assert draft.start_date.isoformat() == "2026-04-25"
    assert draft.municipality == "Santana"
    assert draft.event_type == "trail"
    assert draft.official_url == "https://example.test/prova-ficticia"
    assert draft.distances[0].distance_km == 10


def test_atrp_detail_and_page_cap() -> None:
    """Detail returns the one event, and paging stops at 30."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    body = _ical_page()
    assert registry["atrp"].detail(_page(body)) == registry["atrp"].discover(_page(body))[0]
    assert registry["atrp"].detail(_page(b"<html></html>")) is None
    assert len(page_urls("https://example.test/provas", 40)) == PAGE_CAP
    assert page_urls("https://example.test/provas", 2)[1].endswith("?page=2")
    assert page_urls("https://example.test/provas", 0) == []
    assert "page=2" in page_urls("https://example.test/provas?ical=1", 2)[1]


def test_atrp_ical_drops_incomplete_events() -> None:
    """A broken calendar and an event without a name add nothing."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    broken = b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nEND:VCALENDAR\n"
    nameless = b"""BEGIN:VCALENDAR
BEGIN:VEVENT
DTSTART:20260425T090000Z
LOCATION:Lisboa
END:VEVENT
END:VCALENDAR
"""
    assert registry["atrp"].discover(_page(broken)) == []
    undated = b"""BEGIN:VCALENDAR
BEGIN:VEVENT
SUMMARY:Sem Data
UID:sem-data
END:VEVENT
END:VCALENDAR
"""
    assert registry["atrp"].discover(_page(undated)) == []
    assert registry["atrp"].discover(_page(nameless)) == []
    road = b"""BEGIN:VCALENDAR
BEGIN:VEVENT
SUMMARY:Estrada Ficticia
DTSTART:20260425
LOCATION:Lisboa
UID:estrada
END:VEVENT
END:VCALENDAR
"""
    draft = registry["atrp"].discover(_page(road))[0]
    assert draft.municipality == "Lisboa"
    assert draft.district == ""
    assert draft.event_type == "road"


@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=12))
def test_atrp_ical_keeps_the_summary(name: str) -> None:
    """A synthetic summary survives the iCal parser."""
    body = (
        "BEGIN:VCALENDAR\nBEGIN:VEVENT\n"
        f"SUMMARY:{name}\nDTSTART:20260425\nUID:{name}\n"
        "END:VEVENT\nEND:VCALENDAR\n"
    ).encode()
    registry = build_registry(Path("src/sports_api/islands.yml"))
    assert registry["atrp"].discover(_page(body))[0].name == name


def test_stopandgo_and_islands_and_skip() -> None:
    """Test stopandgo and islands and skip."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    body = json.dumps(
        {
            "events": [
                {
                    "id": "1",
                    "name": "Meia",
                    "date": "2026-03-01",
                    "municipality": "Lisboa",
                    "registration_url": "https://example.test/reg",
                    "distances": [
                        {
                            "name": "21k",
                            "km": 21.1,
                            "price_cents": 2000,
                            "opens_at": "2026-01-01T00:00:00+00:00",
                            "closes_at": "2026-02-01T00:00:00+00:00",
                        },
                    ],
                },
            ],
            "results": [
                {"bib": "4", "name": "Ana Ficticia", "time": "1:40:00", "rank": 1, "team": "Clube"}
            ],
        },
    ).encode()
    with pytest.raises(Exception, match="stopandgo"):
        registry["stopandgo"].discover(_page(body))
    island = (
        b'<script type="application/ld+json">'
        b'[{"@type":"SportsEvent","name":"Lisboa","startDate":"2026-07-01"}]'
        b"</script>"
    )
    assert registry["islands"].discover(_page(island))[0].region == "mainland"
    try:
        registry["lap2go"].discover(_page(b""))
    except Exception as exc:
        assert exc.__class__.__name__ == "AdapterNotImplementedError"
    with pytest.raises(Exception, match="racefinder"):
        registry["racefinder"].discover(_page(b""))


def test_portugal_running_is_a_skip() -> None:
    """Portugal Running has no terms-of-use page."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    with pytest.raises(Exception, match="portugal_running"):
        registry["portugal_running"].discover(_page(b""))
