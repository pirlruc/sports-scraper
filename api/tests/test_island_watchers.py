"""Sites watched for Madeira and the Azores."""

from datetime import date
from pathlib import Path

import pytest

from sports_api.adapters import IslandsAdapter
from sports_api.adapters_islands import announced_days
from sports_api.httpclient import FetchResult


@pytest.mark.parametrize(
    ("text", "days"),
    [
        ("18th Edition – 24th & 25th April 2027", (date(2027, 4, 24), date(2027, 4, 25))),
        ("24 e 25 de abril de 2027", (date(2027, 4, 24), date(2027, 4, 25))),
        ("Edition 1 of 2020. 3rd May 2027", (date(2027, 5, 3), date(2027, 5, 3))),
        (
            "News: 3rd January 2027. Race day 24th April 2027. Starts 24th April 2027",
            (date(2027, 4, 24), date(2027, 4, 24)),
        ),
        (
            "Inscrições desde 2 de janeiro de 2027. Prova a 24 de abril de 2027",
            (date(2027, 4, 24), date(2027, 4, 24)),
        ),
        ("31 february 2027", None),
        ("Coming soon", None),
    ],
)
def test_announced_days(text: str, days: tuple[date, date] | None) -> None:
    """Sites for foreign runners write the date in English."""
    assert announced_days(text) == days


def test_a_single_race_site_takes_its_facts_from_the_file(tmp_path: Path) -> None:
    """The page only has to announce the date."""
    config = tmp_path / "islands.yml"
    config.write_text(
        "# sites\nwatchers:\n  - name: A\n    url: https://a.example.test/\n    region: madeira\n"
        "    event: Ultra Fictício\n    municipality: Machico\n    type: ultra trail\n"
        "  - name: sem morada\n",
        encoding="utf-8",
    )
    adapter = IslandsAdapter(config)
    (url,) = adapter.calendar_urls()
    body = b"<html><body><h2>24th &amp; 25th April 2027</h2></body></html>"
    page = FetchResult(url, 200, body, "", False)
    (draft,) = adapter.discover(page)
    assert (draft.name, draft.municipality, draft.region) == (
        "Ultra Fictício",
        "Machico",
        "madeira",
    )
    assert (draft.end_date, draft.sub_discipline) == (date(2027, 4, 25), "ultra_trail")
    assert adapter.count_cards(page) == 1
    assert adapter.discover(FetchResult(url, 200, b"<html></html>", "", False)) == []
