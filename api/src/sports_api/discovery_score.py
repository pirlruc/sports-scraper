"""How sure search discovery is that a page announces one Portuguese race."""

from dataclasses import dataclass

# Points for where a fact was found.
DATA_DATE, TEXT_DATE, MODEL_DATE = 3, 2, 1
LABELLED_PLACE, NAMED_PLACE, MODEL_PLACE = 2, 1, 1


@dataclass(frozen=True)
class Signals:
    """What a page shows."""

    date_points: int
    place_points: int
    portugal: bool = False
    distances: bool = False
    regulamento: bool = False
    registration: bool = False
    year_named: bool = False


def confidence(signals: Signals) -> int:
    """Add the signals up.

    Args:
        signals: What a page shows.

    Returns:
        A score from 0 to 10.
    """
    flags = (
        signals.portugal,
        signals.distances,
        signals.regulamento,
        signals.registration,
        signals.year_named,
    )
    return signals.date_points + signals.place_points + sum(flags)
