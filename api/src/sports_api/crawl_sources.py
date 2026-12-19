"""Where each source's calendar starts, and which sources have event pages."""

from sports_api.adapters import (
    PAGE_CAP,
    AcorrerAdapter,
    Adapter,
    AMinhaCorridaAdapter,
    AtrpAdapter,
    EventDraft,
    FpAtletismoAdapter,
    IslandsAdapter,
    Lap2GoAdapter,
    PortugalRunningAdapter,
    RecordePessoalAdapter,
    TrilhoPerdidoAdapter,
    XistarcaAdapter,
    page_urls,
)
from sports_api.httpclient import FetchResult

_DETAIL_ADAPTERS = (
    AtrpAdapter,
    IslandsAdapter,
    Lap2GoAdapter,
    TrilhoPerdidoAdapter,
    RecordePessoalAdapter,
    XistarcaAdapter,
    FpAtletismoAdapter,
    PortugalRunningAdapter,
    AMinhaCorridaAdapter,
    AcorrerAdapter,
)

_ENTRY_URLS: dict[str, str] = {
    "atrp": "https://atrp.pt/provas/?ical=1",
    "lap2go": "https://lap2go.com/pt/event/list",
    "trilhoperdido": "https://www.trilhoperdido.com/eventos",
    "recordepessoal": "https://www.recordepessoal.pt/eventos",
    "xistarca": "https://xistarca.pt/eventos/",
    "fpatletismo": "https://fpatletismo.pt/calendario/",
    "portugal_running": "https://www.portugalrunning.com/eventos/",
    "aminhacorrida": "https://aminhacorrida.pt/calendario/",
    "acorrer": "https://acorrer.pt/eventos",
}


def calendar_urls(adapter: Adapter) -> list[str]:
    """Return the calendar pages of one source.

    Args:
        adapter: Source adapter.

    Returns:
        Absolute URLs. Empty for a source without a calendar.
    """
    if isinstance(adapter, IslandsAdapter):
        return adapter.urls()[:PAGE_CAP]
    found = _ENTRY_URLS.get(adapter.source_id)
    if found is None:
        return []
    return page_urls(found, 1)


def has_event_pages(adapter: Adapter) -> bool:
    """Return whether the source's event pages can be parsed.

    Args:
        adapter: Source adapter.

    Returns:
        True when the adapter reads event pages.
    """
    return isinstance(adapter, _DETAIL_ADAPTERS)


def read_event_page(adapter: Adapter, page: FetchResult) -> EventDraft | None:
    """Parse one event page.

    Args:
        adapter: Source adapter.
        page: Fetched event page.

    Returns:
        The draft, or None when the page is not an event.
    """
    return adapter.detail(page) if isinstance(adapter, _DETAIL_ADAPTERS) else None
