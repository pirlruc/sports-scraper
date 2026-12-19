"""Which addresses search discovery may read, and how it recognises them."""

import ipaddress
import re
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from urllib.parse import SplitResult, parse_qsl, urlencode, urlsplit

from sports_api.adapters_types import Adapter, CalendarAdapter
from sports_api.httpclient_guard import host_is_denied, host_needs_opt_in, is_gdpr_path

_TRACKING = re.compile(r"utm_\w+|fbclid|gclid|mc_[ce]id")
_FILE = re.compile(r"\.(?:pdf|docx?|xlsx?|jpe?g|png|gif|webp|zip|gpx|kml|mp4)$")
_FOREIGN = (".br", ".es", ".fr", ".it", ".de", ".uk", ".ao", ".mz", ".cv")

# Social networks, forms, and file stores. They are never the page of an organizer.
NOT_ORGANIZERS = frozenset(
    {
        "amazonaws.com",
        "bit.ly",
        "dropbox.com",
        "facebook.com",
        "forms.gle",
        "goo.gl",
        "google.com",
        "instagram.com",
        "issuu.com",
        "linktr.ee",
        "strava.com",
        "tiktok.com",
        "twitter.com",
        "wa.me",
        "whatsapp.com",
        "wikipedia.org",
        "x.com",
        "youtu.be",
        "youtube.com",
    }
)


@dataclass(frozen=True)
class Rules:
    """What a deployment allows besides the fixed lists."""

    own_hosts: frozenset[str]
    opted_in: bool = False


def own_hosts(registry: Mapping[str, Adapter]) -> frozenset[str]:
    """Return the hosts that a listed calendar already covers.

    Args:
        registry: Source adapters.

    Returns:
        Hosts without ``www.``.
    """
    return frozenset(
        bare_host(url)
        for adapter in registry.values()
        if isinstance(adapter, CalendarAdapter)
        for url in adapter.calendar_urls()
    )


def bare_host(url: str) -> str:
    """Return the host of an address in lower case, without ``www.``.

    Args:
        url: Absolute address.

    Returns:
        The host. Empty when the address is not valid.
    """
    parts = _split(url)
    host = (parts.hostname or "") if parts is not None else ""
    return host.rstrip(".").removeprefix("www.")


def canonical_url(url: str) -> str:
    """Reduce an address to what names the page.

    Args:
        url: Absolute address.

    Returns:
        Host, path, and query, without the scheme, fragment, and tracking.
    """
    parts = _split(url)
    if parts is None:
        return ""
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    query = urlencode([pair for pair in pairs if not _TRACKING.fullmatch(pair[0])])
    return f"{bare_host(url)}{parts.path.rstrip('/')}{'?' if query else ''}{query}"


def url_digest(url: str) -> str:
    """Identify a page without keeping its address.

    Args:
        url: Absolute address.

    Returns:
        SHA-256 of the canonical address.
    """
    return sha256(canonical_url(url).encode()).hexdigest()


def refusal(url: str, rules: Rules, *, own_allowed: bool = False) -> str:
    """Say why an address is not read. The HTTP client checks robots and TDM later.

    Args:
        url: Candidate address.
        rules: Covered hosts and the opt-in.
        own_allowed: Accept the host of a listed calendar.

    Returns:
        A reason code, or an empty string.
    """
    if not _is_public(url):
        return "bad_url"
    host = bare_host(url)
    return _host_refusal(host, rules, own_allowed) or _path_refusal(url)


def _split(url: str) -> SplitResult | None:
    """Split an address. A malformed one gives None."""
    try:
        parts = urlsplit(url.strip())
        _ = parts.port
    except ValueError:
        return None
    return parts


def _is_public(url: str) -> bool:
    """Return whether the address is plain web with a domain name."""
    parts = _split(url)
    if parts is None or parts.scheme not in {"http", "https"}:
        return False
    if parts.port not in {None, 80, 443} or parts.username is not None:
        return False
    host = parts.hostname or ""
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return "." in host
    return False


def _host_refusal(host: str, rules: Rules, own_allowed: bool) -> str:
    """Return why a host is not read."""
    labels = host.split(".")
    domains = {".".join(labels[start:]) for start in range(len(labels))}
    checks = (
        ("denied", host_is_denied(host)),
        ("tier_1b_off", not rules.opted_in and host_needs_opt_in(host)),
        ("not_organizer", not NOT_ORGANIZERS.isdisjoint(domains)),
        ("foreign", host.endswith(_FOREIGN)),
        ("own_adapter", not own_allowed and host in rules.own_hosts),
    )
    return next((reason for reason, found in checks if found), "")


def _path_refusal(url: str) -> str:
    """Return why a path is not read."""
    path = urlsplit(url.strip()).path.lower()
    if is_gdpr_path(path):
        return "personal_path"
    return "not_html" if _FILE.search(path) else ""
