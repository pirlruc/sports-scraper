"""The texts that search discovery asks for, and which of them are due."""

from collections.abc import Mapping
from datetime import date
from hashlib import sha256

REGIONS = (
    "Aveiro",
    "Beja",
    "Braga",
    "Bragança",
    "Castelo Branco",
    "Coimbra",
    "Évora",
    "Faro",
    "Guarda",
    "Leiria",
    "Lisboa",
    "Portalegre",
    "Porto",
    "Santarém",
    "Setúbal",
    "Viana do Castelo",
    "Vila Real",
    "Viseu",
    "Madeira",
    "Açores",
)
_MONTHS = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)
_TEMPLATES = (
    "corrida {place} {month} {year} inscrições",
    "trail {place} {month} {year} inscrições regulamento",
    "caminhada solidária {place} {month} {year} inscrições",
)
_MONTHS_AHEAD = 4


def query_texts(today: date) -> list[str]:
    """Return every month, region, and modality of the next four months.

    Args:
        today: Clock day.

    Returns:
        Query texts in Portuguese.
    """
    this = today.year * 12 + today.month - 1
    coming = [divmod(this + step, 12) for step in range(1, _MONTHS_AHEAD + 1)]
    return [
        template.format(place=place, month=_MONTHS[month], year=year)
        for year, month in coming
        for place in REGIONS
        for template in _TEMPLATES
    ]


def next_queries(texts: list[str], answered: Mapping[str, date], count: int) -> list[str]:
    """Choose the texts that were never answered, then the ones answered longest ago.

    The digest mixes regions and months, so one run does not ask about one region only.

    Args:
        texts: Every text of the period.
        answered: Day of the last answer of each text.
        count: How many to return.

    Returns:
        The texts to ask next.
    """

    def due(text: str) -> tuple[date, str]:
        """Sort by the last answer, then by the digest."""
        return answered.get(text, date.min), sha256(text.encode()).hexdigest()

    return sorted(texts, key=due)[:count]
