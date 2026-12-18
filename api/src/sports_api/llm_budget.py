"""Thread-safe UTC daily call budget for server-side LLM enrichment."""

import threading
from datetime import UTC, date, datetime


class DailyBudget:
    """Thread-safe daily call counter for server-side LLM enrichment."""

    def __init__(self) -> None:
        """Initialize an empty daily counter."""
        self._lock = threading.Lock()
        self._day: date = datetime.now(UTC).date()
        self._used = 0

    def consume(self, limit: int, *, today: date | None = None) -> bool:
        """Consume one call when under ``limit`` for ``today``.

        Args:
            limit: Maximum LLM calls allowed per UTC day.
            today: Optional date override for tests.

        Returns:
            True if a call slot was granted, False if budget is exhausted.
        """
        day = today or datetime.now(UTC).date()
        with self._lock:
            if day != self._day:
                self._day = day
                self._used = 0
            if limit <= 0 or self._used >= limit:
                return False
            self._used += 1
            return True

    def reset(self) -> None:
        """Reset the budget counter (for tests)."""
        with self._lock:
            self._day = datetime.now(UTC).date()
            self._used = 0


_BUDGET = DailyBudget()


def consume_llm_slot(limit: int, *, today: date | None = None) -> bool:
    """Consume one slot from the process-wide daily LLM budget.

    Args:
        limit: Daily call cap.
        today: Optional date override.

    Returns:
        True when allowed.
    """
    return _BUDGET.consume(limit, today=today)


def reset_llm_budget() -> None:
    """Reset the module-level daily LLM budget counter."""
    _BUDGET.reset()
