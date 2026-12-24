"""Days, deadline, and prices that a card shows."""

from datetime import UTC, date, datetime, timedelta

import pytest

from sports_api.adapters_bomsite import TrilhoPerdidoAdapter
from sports_api.adapters_dates import parse_pt_days
from sports_api.adapters_phases import listed_prices
from sports_api.httpclient import FetchResult
from sports_api.textutil import signup_deadline

_NOW = datetime(2026, 12, 24, tzinfo=UTC)
_PAGE = """
<h1><span>Trail da Aldeia</span></h1>
<div class="cssTexto"><p>Data:</p><p>{days} de Janeiro de 2027</p>
<p>Data limite de inscrição:</p><p>{deadline}</p>
<p>Distâncias:</p><p>Trail Longo - 20 km</p><p>Caminhada - 10 km</p>
<p>Preços:</p><p>Trail Longo - 22€</p><p>Caminhada - 16€</p><p>O valor inclui:</p></div>
"""


def _page(days: str, deadline: str) -> FetchResult:
    """Build an event page in the layout of the source."""
    return FetchResult(
        url="https://example.pt/evento/a",
        status_code=200,
        body=_PAGE.format(days=days, deadline=deadline).encode(),
        etag="",
        from_cache=False,
    )


@pytest.mark.parametrize(
    ("text", "first", "last"),
    [
        ("29 e 30 de Janeiro de 2027", date(2027, 1, 29), date(2027, 1, 30)),
        ("30 de janeiro a 1 de fevereiro de 2027", date(2027, 1, 30), date(2027, 2, 1)),
        ("20-21 Mar 2027", date(2027, 3, 20), date(2027, 3, 21)),
        ("9 de Janeiro de 2027", date(2027, 1, 9), date(2027, 1, 9)),
    ],
)
def test_days_of_a_race(text: str, first: date, last: date) -> None:
    """A race can take a weekend, also across two months."""
    assert parse_pt_days(text) == (first, last)


def test_a_long_span_is_not_a_race() -> None:
    """Dates of the sign-up phases look like a span too."""
    days = parse_pt_days("1 a 30 de janeiro de 2027")
    assert days == (date(2027, 1, 30), date(2027, 1, 30))
    assert parse_pt_days("sem data") is None


def test_a_page_with_one_price_for_each_race() -> None:
    """The deadline of the page closes the prices of the list."""
    draft = TrilhoPerdidoAdapter().detail(_page("9 e 10", "01 de Janeiro de 2027"))
    assert draft is not None
    assert draft.end_date == date(2027, 1, 10)
    prices = {race.name: [row.price_cents for row in race.windows] for race in draft.distances}
    assert prices == {"Trail Longo": [2200], "Caminhada": [1600]}


def test_a_deadline_of_another_year_gives_no_phase() -> None:
    """An organizer can leave the deadline of the last edition on the page."""
    draft = TrilhoPerdidoAdapter().detail(_page("9", "01 de Janeiro de 2026"))
    assert draft is not None
    assert not any(race.windows for race in draft.distances)
    assert listed_prices(["Sem valores"], date(2027, 1, 1), date(2027, 1, 9)) == []


def test_the_deadline_is_the_last_close_to_come() -> None:
    """A finished phase is no deadline, and a sold-out race has none."""
    closes = [_NOW - timedelta(days=1), _NOW + timedelta(days=3), _NOW + timedelta(days=9)]
    assert signup_deadline(closes, "open", _NOW) == closes[2]
    assert signup_deadline(closes[:1], "upcoming", _NOW) is None
    assert signup_deadline(closes, "sold_out", _NOW) is None
    assert signup_deadline(closes, "cancelled", _NOW) is None
