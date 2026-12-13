"""Extract logistics prose from a regulamento. The live model is optional."""

import json
import re
from dataclasses import dataclass

from sports_api.textutil import normalize_name

HEADINGS: tuple[tuple[str, str], ...] = (
    ("equipamento obrigatorio", "mandatory_gear_summary"),
    ("levantamento de dorsais", "bib_pickup_info"),
    ("recolha de dorsais", "bib_pickup_info"),
    ("reembolso", "refund_transfer_policy"),
    ("transferencia de inscricao", "refund_transfer_policy"),
)

EVAL_CASES: tuple[dict[str, str], ...] = (
    {
        "text": "Equipamento obrigatorio: manta e apito. Levantamento de dorsais: sabado 18h.",
        "mandatory_gear_summary": "manta e apito.",
        "bib_pickup_info": "sabado 18h.",
    },
)


@dataclass
class ProseFields:
    """Logistics fields taken from prose."""

    mandatory_gear_summary: str = ""
    bib_pickup_info: str = ""
    refund_transfer_policy: str = ""


class RulesExtractor:
    """Heading matcher used when no model is configured."""

    def extract(self, text: str) -> ProseFields:
        """Fill fields from Portuguese headings.

        Args:
            text: Regulamento text. Accents are folded before matching.

        Returns:
            Extracted fields. Missing headings stay empty.
        """
        folded = _fold(text)
        found = ProseFields()
        for heading, attr in HEADINGS:
            match = re.search(rf"{heading}:\s*(.+?)(?:\.|$)", folded)
            if match and not getattr(found, attr):
                setattr(found, attr, match.group(1).strip())
        return found


class FakeModel:
    """Recorded model response used by the evaluation set."""

    def __init__(self, payload: dict[str, str]) -> None:
        """Store the canned JSON object.

        Args:
            payload: Field values the fake model returns.
        """
        self.payload = payload

    def extract(self, text: str) -> ProseFields:
        """Ignore the prompt and return the canned fields.

        Args:
            text: Unused source text.

        Returns:
            Fields from the recorded payload.
        """
        del text
        return ProseFields(
            mandatory_gear_summary=self.payload.get("mandatory_gear_summary", ""),
            bib_pickup_info=self.payload.get("bib_pickup_info", ""),
            refund_transfer_policy=self.payload.get("refund_transfer_policy", ""),
        )


def model_id_for(base_url: str, model: str, api_key: str) -> str:
    """Return the pinned model id when a live client is configured.

    Args:
        base_url: OpenAI-compatible base URL.
        model: Model id.
        api_key: Secret. It is not included in the returned label.

    Returns:
        The model id, or an empty string when the client is off.
    """
    if base_url and model and api_key:
        return model
    return ""


def _fold(text: str) -> str:
    """Fold."""
    return normalize_name(text)


def loads_fields(raw: str) -> ProseFields:
    """Parse a JSON object of prose fields.

    Args:
        raw: JSON document.

    Returns:
        The parsed fields.
    """
    payload = json.loads(raw)
    return ProseFields(
        mandatory_gear_summary=str(payload.get("mandatory_gear_summary", "")),
        bib_pickup_info=str(payload.get("bib_pickup_info", "")),
        refund_transfer_policy=str(payload.get("refund_transfer_policy", "")),
    )
