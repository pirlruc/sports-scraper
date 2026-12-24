"""Keep only what a model can quote from the document.

A model names, for each fact, the words of the document that state it. A fact whose quote
is not in the document is dropped before it is read, so a fact that a model made up never
reaches the catalog or a proposal.
"""

import re
import unicodedata

from sports_api.llm_wire import Json

# Facts of the event that need a quote. Codes and links are checked elsewhere too.
QUOTED_FACTS = frozenset(
    {
        "event_type",
        "sub_discipline",
        "is_youth",
        "edition_number",
        "timing_provider",
        "has_chip_timing",
        "has_pacers",
        "regulamento_url",
        "guia_do_atleta_url",
        "start_place",
        "locality",
        "circuits",
        "mandatory_gear_summary",
        "bib_pickup_info",
        "refund_transfer_policy",
    }
)
# ``Gratuito`` or ``0 €``. The quote of a price of zero has one of them.
_FREE = re.compile(
    r"gr[aá]tis|gratuit|\bfree\b|(?<![\d.,])0(?:[.,]0+)?\s*(?:€|eur)|€\s*0(?![\d.,]*[1-9])"
)
# A shorter quote would match almost any document.
_SHORTEST = 3
_GAP = re.compile(r"\.\.\.|…")
_SAME = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "\u00ad": ""})


def fold(text: str) -> str:
    """Return a text as it is compared: one case, one kind of quote mark, single spaces.

    Args:
        text: Any text.

    Returns:
        The folded text.
    """
    plain = unicodedata.normalize("NFKC", text).translate(_SAME).casefold()
    return " ".join(plain.split())


def is_quoted(quote: Json, folded: str) -> bool:
    """Return whether every part of a quote is in the document. "..." joins two parts.

    Args:
        quote: What the model quoted.
        folded: The folded document.

    Returns:
        True when the quote is found.
    """
    if not isinstance(quote, str):
        return False
    parts = [part.strip() for part in _GAP.split(fold(quote))]
    found = [part for part in parts if part]
    return bool(found) and all(len(part) >= _SHORTEST and part in folded for part in found)


def keep_quoted(answer: Json, text: str) -> Json:
    """Drop every fact, distance, and phase whose quote is not in the document.

    Args:
        answer: The answer of the model, as JSON.
        text: The document that the model read.

    Returns:
        The answer without the facts it cannot show.
    """
    if not isinstance(answer, dict):
        return answer
    folded = fold(text)
    evidence = _shown(answer.get("evidence"), folded)
    kept = _facts(answer, _fields(evidence))
    circuits = kept.get("circuits")
    if isinstance(circuits, list):
        # The name of a circuit is a quote itself.
        kept["circuits"] = [name for name in circuits if is_quoted(name, folded)]
    kept["evidence"] = list[Json](evidence)
    kept["distances"] = [_distance(row, folded) for row in _quoted(answer.get("distances"), folded)]
    return kept


def _shown(items: Json, folded: str) -> list[dict[str, Json]]:
    """Return the evidence items whose quote is in the document."""
    return [item for item in _items(items) if is_quoted(item.get("quote"), folded)]


def _fields(evidence: list[dict[str, Json]]) -> set[str]:
    """Return the names of the facts that a quote shows."""
    return {field for item in evidence if isinstance(field := item.get("field"), str)}


def _facts(answer: dict[str, Json], said: set[str]) -> dict[str, Json]:
    """Keep the facts that need no quote, and those that have one."""
    return {key: value for key, value in answer.items() if key not in QUOTED_FACTS or key in said}


def _distance(row: dict[str, Json], folded: str) -> Json:
    """Keep the phases of a distance that the document shows."""
    shown = _quoted(row.get("windows"), folded)
    return row | {"windows": list[Json](phase for phase in shown if not _is_guessed_free(phase))}


def _is_guessed_free(phase: dict[str, Json]) -> bool:
    """Return whether a model wrote zero for a price that the document does not state."""
    return phase.get("price_cents") == 0 and not _FREE.search(fold(str(phase.get("evidence"))))


def _quoted(rows: Json, folded: str) -> list[dict[str, Json]]:
    """Return the rows whose quote is in the document."""
    return [row for row in _items(rows) if is_quoted(row.get("evidence"), folded)]


def _items(rows: Json) -> list[dict[str, Json]]:
    """Return the objects of a list."""
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
