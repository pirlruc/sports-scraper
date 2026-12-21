"""A site with the regulations of one race."""

from collections.abc import Mapping
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from sports_api.analysis import analyse_event
from sports_api.httpclient import DeniedHostError, FetchResult
from sports_api.llm_wire import Json
from sports_api.models import Event
from sports_api.present import ApiError
from sports_api.settings import Settings
from tests.editkit import crawled
from tests.llmkit import FakeService

LINK = "https://clube.example/regulamento"
PAGE = (
    "<html><body><h1>Regulamento do Trail</h1><p>A 7.ª edição tem a Prova rainha de 10 km "
    "com 300 m de desnível, 10 euros até 1 de maio. Caminhada de 5 km, 5 euros. "
    "Levantamento dos dorsais na véspera. Partida no Largo da Feira.</p></body></html>"
).encode()
ANSWER: Mapping[str, Json] = {
    "evidence": [
        {"field": "event_type", "quote": "Regulamento do Trail"},
        {"field": "edition_number", "quote": "A 7.ª edição"},
        {"field": "bib_pickup_info", "quote": "dorsais na véspera"},
        {"field": "start_place", "quote": "Partida no Largo da Feira"},
        {"field": "has_chip_timing", "quote": "cronometragem por chip"},
    ],
    "has_chip_timing": True,
    "start_place": "Largo da Feira",
    "event_type": "trail",
    "is_youth": False,
    "edition_number": 7,
    "bib_pickup_info": "Na véspera.",
    "distances": [
        {
            "evidence": "Prova rainha de 10 km com 300 m de desnível",
            "name": "Prova rainha",
            "distance_km": 10.0,
            "elevation_gain_m": 300,
            "windows": [
                {
                    "evidence": "10 euros até 1 de maio",
                    "phase_name": "Fase 1",
                    "closes_at": "2027-05-01T23:00:00+01:00",
                    "price_cents": 1000,
                }
            ],
        },
        {
            "evidence": "Caminhada de 5 km",
            "name": "Caminhada",
            "distance_km": 5.0,
            "sub_discipline": "walk",
            "windows": [
                {"phase_name": "Única", "closes_at": "2027-05-01", "price_cents": 500},
                {
                    "evidence": "5 euros",
                    "phase_name": "Sócios",
                    "closes_at": "2027-05-01",
                    "price_cents": 400,
                },
            ],
        },
        {"name": "Ultra", "distance_km": 50.0, "evidence": "Ultra de 50 km"},
    ],
}


class Site:
    """Serves one document, or fails."""

    def __init__(self, folder: Path, body: bytes = PAGE, status: int = 200) -> None:
        """Store the answer."""
        self.folder, self.body, self.status = folder, body, status

    def fetch(self, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
        """Return the document."""
        assert (etag, last_modified) == ("", "")
        if not self.status:
            raise DeniedHostError(url)
        return FetchResult(url, self.status, self.body, "", False)

    def cache_path(self, url: str) -> Path:
        """Return where the body goes."""
        return self.folder / str(len(url))


def linked(session: Session) -> Event:
    """Store a race with a link to its regulations."""
    event = crawled(session)
    event.regulamento_url = LINK
    session.commit()
    return event


def refused(
    session: Session, event: Event, settings: Settings, upload: bytes = b"", **use: object
) -> str:
    """Return the code of a refused analysis."""
    site, service = use.get("client"), use.get("service")
    with pytest.raises(ApiError) as caught:
        analyse_event(
            session,
            str(event.id),
            upload,
            settings,
            client=site if isinstance(site, Site) else None,
            transport=service.transport if isinstance(service, FakeService) else None,
        )
    return caught.value.code
