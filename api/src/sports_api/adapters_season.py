"""Calendars that print a day and a month without the year."""

from collections.abc import Callable
from datetime import date, datetime, timedelta

from sports_api.adapters_dates import MONTHS, safe_date
from sports_api.adapters_races import LISBON
from sports_api.adapters_types import CalendarAdapter
from sports_api.textutil import normalize_name

# A listed race may have just happened. Anything older is next year's.
_RECENT = timedelta(days=60)


def lisbon_today() -> date:
    """Return the current day in Portugal.

    Returns:
        Calendar day.
    """
    return datetime.now(LISBON).date()


def upcoming_day(day: str, month: str, today: date) -> date | None:
    """Read a day and month as the edition that is on sale now.

    Args:
        day: Day of the month.
        month: Month name, abbreviation, or number.
        today: Current day.

    Returns:
        The date closest after today, or at most 60 days before it.
    """
    folded = normalize_name(month).strip(".")
    number = MONTHS.get(folded, int(folded) if folded.isdigit() else 0)
    if not day.strip().isdigit():
        return None
    for year in (today.year - 1, today.year, today.year + 1):
        found = safe_date(year, number, int(day))
        if found is not None and found >= today - _RECENT:
            return found
    return None


class SeasonAdapter(CalendarAdapter):
    """A calendar whose dates need the current day to be complete."""

    def __init__(self, today: Callable[[], date] = lisbon_today) -> None:
        """Set the clock.

        Args:
            today: Returns the current day.
        """
        self.today = today
