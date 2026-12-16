"""Extract logistics prose from a regulamento. The live model is optional."""

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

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
            clause = _clause(folded, heading)
            if clause:
                _store(found, attr, clause)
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
        _ = text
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


def _clause(text: str, heading: str) -> str:
    """Clause."""
    needle = f"{heading}:"
    start = text.find(needle)
    if start < 0:
        return ""
    rest = text[start + len(needle) :].lstrip()
    dot = rest.find(".")
    if dot < 0:
        return rest.strip()
    return rest[:dot].strip()


class _ProseDoc(BaseModel):
    """JSON object of prose fields."""

    model_config = ConfigDict(extra="ignore")

    mandatory_gear_summary: str = ""
    bib_pickup_info: str = ""
    refund_transfer_policy: str = ""


def loads_fields(raw: str) -> ProseFields:
    """Parse a JSON object of prose fields.

    Args:
        raw: JSON document.

    Returns:
        The parsed fields.
    """
    payload = _ProseDoc.model_validate_json(raw)
    return ProseFields(
        mandatory_gear_summary=payload.mandatory_gear_summary,
        bib_pickup_info=payload.bib_pickup_info,
        refund_transfer_policy=payload.refund_transfer_policy,
    )


def _store(found: ProseFields, attr: str, value: str) -> None:
    """Store."""
    if attr == "mandatory_gear_summary":
        _fill_gear(found, value)
    elif attr == "bib_pickup_info":
        _fill_bib(found, value)
    elif attr == "refund_transfer_policy":
        _fill_refund(found, value)


def _fill_gear(found: ProseFields, value: str) -> None:
    """Fill gear."""
    if not found.mandatory_gear_summary:
        found.mandatory_gear_summary = value


def _fill_bib(found: ProseFields, value: str) -> None:
    """Fill bib."""
    if not found.bib_pickup_info:
        found.bib_pickup_info = value


def _fill_refund(found: ProseFields, value: str) -> None:
    """Fill refund."""
    if not found.refund_transfer_policy:
        found.refund_transfer_policy = value
