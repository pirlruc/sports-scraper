"""Every answer of the API carries the headers that the web proxy sends for it."""

from callapi import call
from sqlalchemy.orm import Session
from test_api import _client

from sports_api.config import Settings


def test_public_and_private_answers_carry_the_headers(session: Session, settings: Settings) -> None:
    """The health route is public, the runs list is private and must not be cached."""
    _ = session
    client = _client(settings)
    public = call(client, "GET", "/api/v1/health")
    assert public.headers["x-content-type-options"] == "nosniff"
    assert public.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert public.headers["cross-origin-resource-policy"] == "same-origin"
    assert public.headers["cross-origin-opener-policy"] == "same-origin"
    assert public.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "geolocation=()" in public.headers["permissions-policy"]
    assert "cache-control" not in public.headers
    private = call(client, "GET", "/api/v1/admin/runs", headers={"X-API-Key": settings.api_key})
    assert private.headers["cache-control"] == "no-store"
    refused = call(client, "GET", "/api/v1/admin/runs")
    assert refused.status_code == 401
    assert refused.headers["x-content-type-options"] == "nosniff"


def test_the_docs_keep_their_scripts(session: Session, settings: Settings) -> None:
    """A strict policy would blank the interactive docs. They keep the other headers."""
    _ = session
    docs = call(_client(settings), "GET", "/api/v1/docs")
    assert docs.status_code == 200
    assert "content-security-policy" not in docs.headers
    assert docs.headers["x-content-type-options"] == "nosniff"
