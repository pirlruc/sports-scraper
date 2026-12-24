"""Each use of a model has its own daily count."""

import pytest
from sqlalchemy.orm import Session

from profilekit import NOW
from sports_api.config import Settings
from sports_api.llm_budget import calls_today, consume_llm_slot


def test_each_use_spends_its_own_budget(session: Session) -> None:
    """One use at its limit leaves the others alone."""
    today = NOW.date()
    assert calls_today(session, today) == {"worker": 0, "analysis": 0, "prefill": 0}
    assert consume_llm_slot(session, 1, today=today, use="analysis")
    assert not consume_llm_slot(session, 1, today=today, use="analysis")
    assert consume_llm_slot(session, 1, today=today)
    assert consume_llm_slot(session, 1, today=today, use="prefill")
    assert calls_today(session, today) == {"worker": 1, "analysis": 1, "prefill": 1}


def test_an_empty_variable_is_no_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    """Compose passes an empty text for a variable that is not in .env."""
    for name in ("LLM_WORKER_PROVIDER", "LLM_WORKER_DAILY_BUDGET", "LLM_PREFILL_DAILY_BUDGET"):
        monkeypatch.setenv(name, "")
    read = Settings()
    assert (read.llm_worker_provider, read.llm_worker_daily_budget) == (None, None)
    assert read.llm_prefill_daily_budget == 10
