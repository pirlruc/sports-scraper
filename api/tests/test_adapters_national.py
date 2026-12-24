"""The two national calendars of Tier 1B, on the markup of their sites with invented races."""

from datetime import date
from pathlib import Path

import pytest

from sports_api.adapters_aminhacorrida import AMinhaCorridaAdapter
from sports_api.adapters_eventon import PortugalRunningAdapter
from sports_api.adapters_types import AdapterNotImplementedError, EventDraft
from sports_api.httpclient import FetchResult
from sports_api.places import settle_place

_FIXTURES = Path(__file__).parent / "fixtures"


def _page(name: str, url: str) -> FetchResult:
    """Read a fixture as a fetched page."""
    body = (_FIXTURES / name).read_bytes()
    return FetchResult(url=url, status_code=200, body=body, etag="", from_cache=False)


def _raw(body: bytes) -> FetchResult:
    """Build a page from bytes."""
    return FetchResult("https://example.test/p", 200, body, "", False)


def _by_name(drafts: list[EventDraft]) -> dict[str, EventDraft]:
    """Index drafts by name."""
    return {draft.name: draft for draft in drafts}


def test_portugal_running_reads_the_cards_of_a_month() -> None:
    """Days, place, type, and circuits come from the card. Other sports and countries do not."""
    adapter = PortugalRunningAdapter(enabled=True)
    page = _page("eventon_month.html", "https://www.portugalrunning.com/corridas-fevereiro/")
    found = _by_name(adapter.discover(page))
    assert adapter.count_cards(page) == 6
    assert set(found) == {
        *("Rota do Cavalo de Ferro 2027", "Volta à Vila de Exemplo 2027", "Miúdos na Praça"),
    }
    trail = found["Rota do Cavalo de Ferro 2027"]
    assert (trail.start_date, trail.end_date) == (date(2027, 2, 20), date(2027, 2, 21))
    assert (trail.event_type, trail.municipality) == ("trail", "Gouveia, Guarda")
    assert trail.is_youth is False
    assert trail.circuits == ["Circuito da ATRP", "Porto Trail Series"]
    assert trail.source_url == "https://www.portugalrunning.com/eventos/rota-do-cavalo-de-ferro/"


@pytest.mark.parametrize("adapter", [PortugalRunningAdapter(), AMinhaCorridaAdapter()])
def test_the_national_calendars_are_off_by_default(
    adapter: PortugalRunningAdapter | AMinhaCorridaAdapter,
) -> None:
    """Without the opt-in neither pages nor events are parsed."""
    for read in (adapter.discover, adapter.detail):
        with pytest.raises(AdapterNotImplementedError):
            read(_raw(b""))


def test_a_village_is_kept_when_only_its_district_is_written() -> None:
    """The race moves to the town of the village, and the village stays on the card."""
    adapter = PortugalRunningAdapter(enabled=True)
    page = _page("eventon_month.html", "https://www.portugalrunning.com/corridas-fevereiro/")
    draft = _by_name(adapter.discover(page))["Volta à Vila de Exemplo 2027"]
    settle_place(draft)
    assert (draft.event_type, draft.end_date) == ("road", None)
    assert (draft.locality, draft.municipality, draft.district) == ("Pataias", "Alcobaça", "Leiria")
