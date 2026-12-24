"""Price phases written as lines of text."""

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import dropwhile, islice

from sports_api.adapters_dates import MONTHS, safe_date
from sports_api.adapters_lines import MAX_LINE, named_length
from sports_api.textutil import normalize_name

_EXTRA = re.compile(r"opcional|almoco|camisola|t-shirt|seguro|jantar|refeicao|caucao|chip|desconto")
_PRICE = re.compile(
    r"^(?P<name>.*?)[\s:\u2013\u2014-]*(?P<euros>\d{1,3}(?:[.,]\d{1,2})?)\s*(?:€|eur)"
)
_DAY = (
    r"\d{1,2}(?:\s*(?:de\s+)?(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b"
    r"(?:\s*(?:de\s+)?\d{4})?|[/.]\d{1,2}(?:[/.]\d{4})?|-\d{2}-\d{4})"
)
_PHASE = re.compile(
    r"^(?P<label>[^\d]{0,40}?)\s*(?:(?P<first>" + _DAY + r"|\d{1,2})\s*(?:ate|a|-|\u2013)|\bate)"
    r"\s*(?:ao?\s+)?(?:dia\s+)?"
    r"(?P<last>" + _DAY + r")\s*\)?\s*(?P<rest>.*)$"
)
_DAY_PARTS = re.compile(
    r"(\d{1,2})\s*(?:de\s+)?(?:([a-z]+)|[/.-](\d{1,2}))(?:(?:\s*(?:de\s+)?|[/.-])(\d{4}))?"
)
# Lines between a date range and its first price.
_MAX_GAP = 2
# A deadline earlier than this is a page of an older edition.
_LONGEST_SALE = timedelta(days=366)


@dataclass
class Phase:
    """One price phase. An empty race name means the price applies to all."""

    label: str
    opens: date | None
    closes: date
    prices: dict[str, int] = field(default_factory=dict)

    def name_prices(self, race: str) -> None:
        """Give the prices without a race name to a race.

        Args:
            race: Folded race name. Empty keeps them for every race.
        """
        self.prices = {name or race: cents for name, cents in self.prices.items()}


def price_phases(lines: list[str], event_day: date) -> list[Phase]:
    """Read price phases such as ``Até 2 de setembro`` and the prices below them.

    Args:
        lines: Page text, one entry per visible line.
        event_day: Race day. Dates without a year are the last ones before it.

    Returns:
        Phases that have at least one price.
    """
    phases: list[Phase] = []
    open_for = 0
    race = ""
    for full in lines:
        # The lines after ``10km: até 31 de outubro 11€`` are about that race too.
        race, line = _race_prefix(full, race if open_for else "")
        folded = normalize_name(line).replace("ª", "a")
        started = _phase_from(line, folded, event_day)
        if started is not None:
            started.name_prices(race)
            phases.append(started)
            open_for = _MAX_GAP
        elif open_for and _add_price(phases[-1], folded):
            open_for = 1
        elif open_for:
            open_for -= 1
    return link_phases(_merged(phases))


def _race_prefix(line: str, race: str) -> tuple[str, str]:
    """Split ``Caminhada 5 km: até 31 de outubro 8€`` into the race and the rest.

    A line without a race keeps the one given.
    """
    head, found, rest = line.partition(":")
    if not found or named_length(head) is None or _PHASE.match(normalize_name(rest)) is None:
        return race, line
    return normalize_name(head), rest.strip()


def _merged(phases: list[Phase]) -> list[Phase]:
    """Join the phases that several races share, in date order."""
    joined: dict[tuple[date | None, date], Phase] = {}
    for phase in (phase for phase in phases if phase.prices):
        joined.setdefault((phase.opens, phase.closes), phase).prices.update(phase.prices)
    return sorted(joined.values(), key=lambda phase: phase.closes)


def _phase_from(line: str, folded: str, event_day: date) -> Phase | None:
    """Start a phase when the line is a date range."""
    match = _PHASE.match(folded) if len(line) <= MAX_LINE else None
    if match is None or _EXTRA.search(folded):
        return None
    closes = _day_before(match.group("last"), event_day)
    if closes is None or closes > event_day:
        return None
    first = match.group("first")
    phase = Phase(
        label=line[: match.end("last")].strip(" :(")[:80],
        opens=_day_before(_with_month(first, match.group("last")), closes) if first else None,
        closes=closes,
    )
    _add_price(phase, match.group("rest").strip(" :-\u2013)"))
    return phase


def _with_month(first: str, last: str) -> str:
    """Give ``1 a 30 de junho`` its month on both ends."""
    if not first.strip().isdigit():
        return first
    return first.strip() + " " + last.strip().lstrip("0123456789").strip()


def _day_before(raw: str, limit: date) -> date | None:
    """Parse a day. Without a year, take the last one that is not after the limit."""
    match = _DAY_PARTS.search(raw)
    if match is None:
        return None
    month = MONTHS.get(match.group(2), 0) if match.group(2) else int(match.group(3) or 0)
    day = int(match.group(1))
    if match.group(4):
        return safe_date(int(match.group(4)), month, day)
    found = safe_date(limit.year, month, day)
    if found is not None and found > limit:
        return safe_date(limit.year - 1, month, day)
    return found


def parse_euros(text: str) -> int | None:
    """Read one amount in euros.

    Args:
        text: Text such as ``20 €`` or ``15.00€``.

    Returns:
        Cents, or None without an amount.
    """
    match = _PRICE.match(normalize_name(text))
    return None if match is None else round(float(match.group("euros").replace(",", ".")) * 100)


def _add_price(phase: Phase, folded: str) -> bool:
    """Add a price line to the phase. Return whether the line is one."""
    match = _PRICE.match(folded)
    if match is None:
        return False
    if not _EXTRA.search(folded):
        cents = parse_euros(folded) or 0
        name = match.group("name").strip(" -\u2013\u2014:(")
        phase.prices[name] = max(cents, phase.prices.get(name, 0))
    return True


def link_phases(phases: list[Phase]) -> list[Phase]:
    """Open each phase without a start the day after the one before it.

    Args:
        phases: Phases in order.

    Returns:
        The same phases.
    """
    for before, phase in zip(phases, phases[1:], strict=False):
        if phase.opens is None and before.closes < phase.closes:
            phase.opens = before.closes + timedelta(days=1)
    return phases


def listed_prices(lines: list[str], deadline: date | None, event_day: date) -> list[Phase]:
    """Read one price per race below the heading ``Preços``, all until one deadline.

    Args:
        lines: Page text, one entry per visible line.
        deadline: Last day to sign up, or None.
        event_day: Race day.

    Returns:
        One phase, or none without a deadline or a price.
    """
    if deadline is None or not event_day - _LONGEST_SALE < deadline <= event_day:
        return []
    folded = [normalize_name(line) for line in lines]
    below = dropwhile(lambda line: not line.startswith("precos"), folded)
    phase = Phase(label="Inscrição", opens=None, closes=deadline)
    # The first line is the heading. The list ends at the first line without a price.
    for line in islice(below, 1, None):
        if not _add_price(phase, line):
            break
    return [phase] if phase.prices else []
