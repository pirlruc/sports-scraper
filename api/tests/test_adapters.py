"""Fixture parsers for ATRP, StopAndGo, and island JSON-LD."""

import json
from pathlib import Path

import pytest

from sports_api.adapters import SOURCE_IDS, IslandsAdapter, build_registry
from sports_api.adapters_jsonld import jsonld_events
from sports_api.httpclient import FetchResult as Page


def _page(body: bytes, url: str = "https://example.test/races") -> Page:
    """Page."""
    return Page(url=url, status_code=200, body=body, etag="", from_cache=False)


def test_registry_covers_every_source() -> None:
    """Every source id has an adapter."""
    registry = build_registry(Path(__file__).parents[1] / "src/sports_api/islands.yml")
    assert set(registry) == set(SOURCE_IDS)
    islands = registry["islands"]
    assert isinstance(islands, IslandsAdapter)
    assert len(islands.calendar_urls()) == 2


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


@pytest.mark.parametrize(
    "document",
    [
        '{"@graph":[{"@type":"WebSite","name":"Site"},RACE]}',
        '[{"@type":"Event","name":["not text"]},RACE]',
        "[7,RACE]",
    ],
)
def test_jsonld_reads_graphs_and_skips_odd_nodes(document: str) -> None:
    """One node that does not fit must not hide the race beside it."""
    race = '{"@type":["SportsEvent","Event"],"name":"Trail","startDate":"2027-04-25"}'
    script = f'<script type="application/ld+json">{document.replace("RACE", race)}</script>'
    (draft,) = jsonld_events(script.encode(), "atrp", "https://example.test/")
    assert draft.name == "Trail"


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
    assert registry["lap2go"].discover(_page(b"")) == []
    with pytest.raises(Exception, match="racefinder"):
        registry["racefinder"].discover(_page(b""))


def test_portugal_running_is_gated_by_default() -> None:
    """Tier 1B sources stay disabled unless private_noncommercial=True."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    with pytest.raises(Exception, match="portugal_running"):
        registry["portugal_running"].discover(_page(b""))
    with pytest.raises(Exception, match="aminhacorrida"):
        registry["aminhacorrida"].discover(_page(b""))
    with pytest.raises(Exception, match="acorrer"):
        registry["acorrer"].discover(_page(b""))
