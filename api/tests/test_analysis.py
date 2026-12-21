"""The model reads the regulations and only proposes."""

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.analysis import analyse_event
from sports_api.edits import edit_event
from sports_api.models import EventChange
from sports_api.schema_edit import EventEdit
from sports_api.schema_edit_out import AnalysisOut
from tests.analysiskit import ANSWER, Site, linked
from tests.llmkit import FakeService, chat, llm_settings


def _check_distances(out: AnalysisOut) -> None:
    """The known distance gets its climb, and the walk is new."""
    known, walk = out.proposal.distances
    assert known.id is not None
    assert known.facts.model_dump(exclude_unset=True) == {"elevation_gain_m": 300}
    assert known.phases is None
    assert (walk.id, walk.facts.name, walk.facts.sub_discipline) == (None, "Caminhada", "walk")
    assert walk.phases is not None


def test_a_proposal_has_only_what_is_new(session: Session, tmp_path: Path) -> None:
    """The known distance keeps its name and phases. Nothing is stored."""
    event = linked(session)
    service = FakeService(chat(ANSWER))
    out = analyse_event(
        session,
        str(event.id),
        b"",
        llm_settings(),
        client=Site(tmp_path),
        transport=service.transport,
    )
    assert (out.model, out.truncated) == ("gpt-test", False)
    assert out.proposal.facts.model_dump(exclude_unset=True) == {
        "event_type": "trail",
        "edition_number": 7,
        "bib_pickup_info": "Na véspera.",
        "start_place": "Largo da Feira",
    }
    # Chip timing, the ultra, and the phase without words in the document were made up.
    assert out.evidence == {
        "event_type": "Regulamento do Trail",
        "edition_number": "A 7.ª edição",
        "bib_pickup_info": "dorsais na véspera",
        "start_place": "Partida no Largo da Feira",
    }
    assert out.distance_evidence[1] == "Caminhada de 5 km … 5 euros"
    _check_distances(out)
    session.refresh(event)
    assert (event.event_type, event.edition_number, len(event.distances)) == ("road", None, 1)
    assert session.scalars(select(EventChange.id)).all() == []


def test_an_accepted_proposal_is_an_edit(session: Session, tmp_path: Path) -> None:
    """The answer can be sent back as it is, and then there is nothing left to propose."""
    event = linked(session)
    service, site = FakeService(chat(ANSWER)), Site(tmp_path)
    settings = llm_settings()

    def ask() -> AnalysisOut:
        """Ask."""
        return analyse_event(
            session, str(event.id), b"", settings, client=site, transport=service.transport
        )

    sent = ask().proposal.model_dump_json(exclude_unset=True)
    out = edit_event(session, str(event.id), EventEdit.model_validate_json(sent))
    assert (out.facts.event_type, len(out.distances)) == ("trail", 2)
    again = ask().proposal
    assert (again.facts.model_fields_set, again.distances) == (set(), [])
