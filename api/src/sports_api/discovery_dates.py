"""The race day on a page of an unknown site."""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from sports_api.adapters_dates import MONTHS, safe_date
from sports_api.textutil import normalize_name

Days = tuple[date, date]

_LAST = r"(?:\s*(?:&|-|\u2013|e|a)\s*(\d{1,2}))?"
_WORDS = re.compile(rf"(?<!\d)(\d{{1,2}}){_LAST}\s*(?:de\s+)?([a-z]{{3,9}})\s*(?:de\s+)?(\d{{4}})")
_NUMBERS = re.compile(rf"(?<![\d/.-])(\d{{1,2}}){_LAST}[/.-](\d{{1,2}})[/.-](\d{{4}})(?!\d)")
_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
# Lines about something other than the race day.
_OTHER_DAY = re.compile(
    r"inscri|\bate\b|prazo|limite|encerra|publicad|atualizad|reembolso|levantamento"
    r"|dorsa|\bfase\b|entrega|pagamento|\u20ac|copyright"
)
_LABEL = re.compile(r"(?:data|dia|quando)(?: d[aeo]s? (?:prova|evento|corrida|trail))?\b[ :.-]*")
# Further ahead than this, a date is a mistake or a plan.
_HORIZON = timedelta(days=550)


@dataclass(frozen=True)
class RaceDays:
    """The first and last day, or the reason there is none."""

    days: Days | None = None
    reason: str = ""


def race_days(lines: list[str], heading: str, today: date) -> RaceDays:
    """Find the race day among every date on a page.

    A page also shows when it was published and when enrollment ends, so the first
    date is not good enough. A labelled date wins. Otherwise the dates must agree,
    or exactly one of them must be in the heading.

    Args:
        lines: Visible text, one entry per line.
        heading: Title and heading of the page.
        today: Earliest race day accepted.

    Returns:
        The days, or a reason code.
    """
    plain = [normalize_name(line) for line in lines]
    # A dated label or heading speaks for the race, so it is asked first.
    groups = (_labelled(plain), dates_in(normalize_name(heading)), _plain_dates(plain))
    answers = [_settle(found, today) for found in groups if found]
    answers.sort(key=lambda item: item.reason == "ambiguous_date")
    return answers[0] if answers else RaceDays(reason="no_date")


def _plain_dates(lines: list[str]) -> list[Days]:
    """Return the dates of every line that is not about another day."""
    return [days for line in lines if not _OTHER_DAY.search(line) for days in dates_in(line)]


def _settle(found: list[Days], today: date) -> RaceDays:
    """Decide on the dates of one part of the page."""
    ahead = {days for days in found if today <= days[0] <= today + _HORIZON}
    if len(ahead) == 1:
        return RaceDays(ahead.pop())
    if ahead:
        return RaceDays(reason="ambiguous_date")
    return RaceDays(reason="past" if max(found)[0] < today else "no_date")


def dates_in(text: str) -> list[Days]:
    """Read every full date of a folded text.

    Args:
        text: Text without accents, in lower case.

    Returns:
        First and last day of each date.
    """
    found = [_days(m[4], MONTHS.get(m[3], 0), m[1], m[2]) for m in _WORDS.finditer(text)]
    found += [_days(m[4], int(m[3]), m[1], m[2]) for m in _NUMBERS.finditer(text)]
    found += [_days(m[1], int(m[2]), m[3], None) for m in _ISO.finditer(text)]
    return [days for days in found if days is not None]


def _labelled(lines: list[str]) -> list[Days]:
    """Return the dates written after ``Data:``, on the same line or on the next."""
    found: list[Days] = []
    for line, following in zip(lines, [*lines[1:], ""], strict=True):
        label = _LABEL.match(line)
        if label is None:
            continue
        rest = line[label.end() :] or following
        found.extend(dates_in(rest[:40]))
    return found


def _days(year: str, month: int, first: str, last: str | None) -> Days | None:
    """Build the first and last day. A range that runs backwards is not one."""
    start = safe_date(int(year), month, int(first))
    end = safe_date(int(year), month, int(last or first))
    if start is None or end is None or end < start:
        return None
    return start, end
