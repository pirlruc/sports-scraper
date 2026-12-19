"""Calendar of the Madeira association."""

from datetime import date

from sports_api.adapters import MadeiraAdapter
from sports_api.httpclient import FetchResult
from sports_api.places import settle_place
from tests.pages import saved


def test_madeira_reads_escaped_structured_data() -> None:
    """Names are escaped, the organizer is typed as a person and dropped."""
    adapter = MadeiraAdapter()
    page = saved("aamadeira.html", "http://atletismodamadeira.pt/events/")
    grand_prix, road = adapter.discover(page)
    assert grand_prix.name == "Grande Prémio Fictício – Natal"
    assert grand_prix.description == "Local: Machico Organização: Clube"
    assert grand_prix.end_date == date(2026, 12, 6)
    assert grand_prix.organizer_name == ""
    assert (road.region, road.district, road.municipality) == ("madeira", "Ilha da Madeira", "")
    settle_place(grand_prix)
    assert grand_prix.municipality == "Calheta (Madeira)"


def test_madeira_stops_at_a_month_without_events() -> None:
    """The site links to the next month forever."""
    adapter = MadeiraAdapter()
    url = "http://atletismodamadeira.pt/events/"
    assert adapter.next_pages(saved("aamadeira.html", url)) == [f"{url}2027-01/"]
    empty = b'<a rel="next" href="/events/2027-02/">Fevereiro</a>'
    assert adapter.next_pages(FetchResult(url, 200, empty, "", False)) == []
