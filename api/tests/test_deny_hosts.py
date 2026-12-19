"""The results hosts are refused before any network call."""

from pathlib import Path

import httpx
import pytest

from sports_api.httpclient import DeniedHostError, SafeClient, host_is_denied
from sports_api.settings import Settings


def test_results_hosts_are_denied(tmp_path: Path) -> None:
    """Result hosts are refused before DNS or the network."""
    settings = Settings(
        api_key="test-api-key-0123456789",
        http_delay_seconds=0,
        cache_dir=tmp_path,
    )
    client = SafeClient(settings, resolver=lambda _host: ["8.8.8.8"])
    for host in (
        "results.stopandgo.pro",
        "racefinder.pt",
        "dev.racefinder.pt",
        "www.ahotu.com",
        "www.cronosport.pt",
    ):
        with pytest.raises(DeniedHostError):
            client.fetch(f"https://{host}/race")
    client.close()


def test_lookalike_hosts_are_not_denied() -> None:
    """Only the domain and its subdomains match, not a longer name."""
    assert host_is_denied("RACEFINDER.PT.")
    assert not host_is_denied("notracefinder.pt")
    assert not host_is_denied("racefinder.pt.example.test")


@pytest.mark.parametrize("opted_in", [False, True])
def test_private_use_hosts_wait_for_the_opt_in(tmp_path: Path, opted_in: bool) -> None:
    """A link or a redirect reaches a Tier 1B host only after the operator opts in."""

    def answer(request: httpx.Request) -> httpx.Response:
        """Redirect one page to a Tier 1B host."""
        if request.url.path == "/old":
            return httpx.Response(302, headers={"Location": "https://portal.fpatletismo.pt/x"})
        return httpx.Response(200 if request.url.path == "/x" else 404, content=b"ok")

    settings = Settings(
        api_key="test-api-key-0123456789",
        http_delay_seconds=0,
        cache_dir=tmp_path,
        scraper_private_noncommercial=opted_in,
    )
    client = SafeClient(settings, httpx.MockTransport(answer), lambda _host: ["8.8.8.8"])
    for url in ("https://www.acorrer.pt/x", "https://example.test/old"):
        if opted_in:
            assert client.fetch(url).body == b"ok"
        else:
            with pytest.raises(DeniedHostError, match="SCRAPER_PRIVATE_NONCOMMERCIAL"):
                client.fetch(url)
    client.close()
