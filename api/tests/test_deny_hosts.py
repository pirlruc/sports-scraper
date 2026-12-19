"""The results hosts are refused before any network call."""

from pathlib import Path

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
