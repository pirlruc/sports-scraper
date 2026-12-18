"""Fixture parsers for ATRP, StopAndGo, and island JSON-LD."""

import json
from pathlib import Path

import pytest

from sports_api.adapters import SOURCE_IDS, IslandsAdapter, build_registry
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


def test_portugal_running_trail_card() -> None:
    """A synthetic EventON trail card keeps place and date."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    html = b"""
    <div class="eventon_list_event" data-time="1767225600-1767311999">
      <a href="https://example.test/eventos/prova-ficticia/">
        <span class="evcal_event_title">Prova Ficticia</span>
        <span class="event_location_attrs" data-location_name="Funchal, Madeira"></span>
        <em data-v="Trail"></em>
      </a>
    </div>
    """
    draft = registry["portugal_running"].discover(_page(html))[0]
    assert draft.municipality == "Funchal"
    assert draft.district == "Madeira"
    assert draft.region == "madeira"
    assert draft.event_type == "trail"
    assert draft.start_date.isoformat() == "2026-01-01"


def test_portugal_running_other_kinds() -> None:
    """Walk, road, a single place, and a card without a date."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    html = b"""
    <div class="eventon_list_event" data-time="1767225600-1">
      <a href="https://example.test/caminhada/">
        <span class="evcal_event_title">Passeio Ficticio</span>
        <em data-v="Caminhada"></em>
      </a>
    </div>
    <div class="eventon_list_event" data-time="1767225600-1">
      <a href="https://example.test/estrada/">
        <span class="evcal_event_title">Estrada Ficticia</span>
      </a>
    </div>
    <div class="eventon_list_event" data-time="1767225600-1">
      <a href="https://example.test/lisboa/">
        <span class="evcal_event_title">Volta Ficticia</span>
        <span class="event_location_attrs" data-location_name="Lisboa"></span>
      </a>
    </div>
    <div class="eventon_list_event" data-time="nope">
      <a href="https://example.test/bad/"><span class="evcal_event_title">Sem Data</span></a>
    </div>
    """
    drafts = registry["portugal_running"].discover(_page(html))
    assert [draft.event_type for draft in drafts] == ["walk", "road", "road"]
    assert drafts[1].municipality == ""
    assert drafts[2].municipality == "Lisboa"
    assert drafts[2].district == ""
