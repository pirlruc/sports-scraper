"""The operator decides where the runners meet."""

from sqlalchemy.orm import Session

from sports_api.llm_merge import apply_llm_extraction
from sports_api.llm_schema import LlmExtractionOut
from sports_api.pipeline_changes import tracked
from tests.editkit import crawled, edited


def test_a_cleared_meeting_place_stays_empty(session: Session) -> None:
    """The operator cleared a wrong place, so a model does not fill it again."""
    event = crawled(session)
    out = edited(session, event, {"facts": {"start_place": ""}})
    assert out.locked_fields == ["start_place"]
    answer = LlmExtractionOut.model_validate({"start_place": "Largo  da\nFeira"})
    with tracked(session, event):
        apply_llm_extraction(session, event, answer)
    session.commit()
    assert event.start_place == ""
    edited(session, event, {"unlock": ["start_place"]})
    with tracked(session, event):
        apply_llm_extraction(session, event, answer)
    session.commit()
    assert event.start_place == "Largo da Feira"
