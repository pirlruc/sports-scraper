"""An operator corrects the circuits for which a race counts."""

import pytest
from editkit import crawled, draft, edited
from pydantic import ValidationError
from sqlalchemy.orm import Session

from sports_api.analysis import _proposal
from sports_api.edits import editable
from sports_api.llm_schema import LlmExtractionOut
from sports_api.models import Event
from sports_api.present import ApiError


def _race(session: Session) -> Event:
    """Store a race that its source puts in a circuit."""
    item = draft()
    item.circuits = ["Circuito Errado"]
    return crawled(session, item)


def test_a_corrected_list_survives_the_next_crawl(session: Session) -> None:
    """The source names its circuit again, and the edit stays until it is released."""
    event = _race(session)
    out = edited(session, event, {"facts": {"circuits": ["Best Trail Series"]}})
    assert (out.facts.circuits, out.locked_fields) == (["Best Trail Series"], ["circuits"])
    _race(session)
    session.refresh(event)
    assert event.circuits == ["Best Trail Series"]
    edited(session, event, {"unlock": ["circuits"]})
    _race(session)
    session.refresh(event)
    assert event.circuits == ["Best Trail Series", "Circuito Errado"]


def test_an_empty_list_clears_them(session: Session) -> None:
    """The race counts for nothing, whatever the source says."""
    event = _race(session)
    assert editable(session, str(event.id)).facts.circuits == ["Circuito Errado"]
    assert edited(session, event, {"facts": {"circuits": []}}).facts.circuits == []
    _race(session)
    session.refresh(event)
    assert event.circuits == []


def test_names_get_one_spelling_and_none_is_lost(session: Session) -> None:
    """The operator decides, so a name that no rule knows stays as it was typed."""
    names = ["  BEST trail   series 2026 ", "Rota  das Aldeias", "Rota das Aldeias"]
    out = edited(session, _race(session), {"facts": {"circuits": names}})
    assert out.facts.circuits == ["Best Trail Series", "Rota das Aldeias"]


def test_a_contact_or_a_blank_name_is_refused(session: Session) -> None:
    """The same rules as for every other text."""
    event = _race(session)
    with pytest.raises(ApiError) as caught:
        edited(session, event, {"facts": {"circuits": ["Liga de ana@example.pt"]}})
    assert caught.value.code == "pii_rejected"
    for bad in ([""], ["  "], ["x" * 121], ["Liga"] * 21):
        with pytest.raises(ValidationError):
            edited(session, event, {"facts": {"circuits": bad}})


@pytest.mark.parametrize(
    ("read", "proposed"),
    [
        ([], None),
        (["Circuito Errado"], None),
        (["Troféu da Serra"], ["Circuito Errado", "Troféu da Serra"]),
    ],
)
def test_a_model_only_adds(session: Session, read: list[str], proposed: list[str] | None) -> None:
    """A document that names no circuit does not say that there is none."""
    event = _race(session)
    proposal, _quotes = _proposal(session, event, LlmExtractionOut(circuits=read))
    assert proposal.facts.model_dump(exclude_unset=True).get("circuits") == proposed
