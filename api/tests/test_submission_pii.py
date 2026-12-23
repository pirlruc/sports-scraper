"""No free text and no address of a submission may carry an email or a phone number."""

import pytest
from callapi import call, code_of
from sqlalchemy.orm import Session
from test_api import _client

from sports_api.config import Settings
from test_submissions import _BASE_SUBMISSION


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", "Corrida de ana@example.pt"),
        ("name", "Corrida ligue 912345678"),
        ("sub_discipline", "trail 912 345 678"),
        ("district", "contacto@example.pt"),
        ("municipality", "+351 912345678"),
        ("organizer_name", "Ana 912345678"),
        ("notes", "escreva para ana@example.pt"),
        ("official_url", "https://example.invalid/p?email=ana@example.pt"),
        ("registration_url", "https://example.invalid/p?tel=912345678"),
        ("regulamento_url", "https://example.invalid/p?mail=ana%40example.pt"),
        ("guia_do_atleta_url", "https://example.invalid/p?a=1&phone=%2B351912345678"),
    ],
)
def test_personal_data_is_refused_in_every_field(
    session: Session, settings: Settings, field: str, value: str
) -> None:
    """Names, places, addresses with a query: none of them is a way around the guard."""
    _ = session
    body = {**_BASE_SUBMISSION, field: value}
    refused = call(_client(settings), "POST", "/api/v1/submissions", body=body)
    assert refused.status_code == 400
    assert code_of(refused) == "pii_rejected"


def test_an_ordinary_address_and_name_pass(session: Session, settings: Settings) -> None:
    """A year or a page number is not a phone number."""
    _ = session
    body = {**_BASE_SUBMISSION, "official_url": "https://example.invalid/prova?edicao=2027&p=2"}
    assert call(_client(settings), "POST", "/api/v1/submissions", body=body).status_code == 201
