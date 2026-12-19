"""URL, host, GDPR path, and global-address guards for outbound HTTP."""

import ipaddress
from urllib.parse import urlparse

import httpx
from pydantic import TypeAdapter, ValidationError

USER_AGENT = "sports-scraper/1.0 (+https://github.com/pirlruc/sports-scraper)"

# Result, commercial-aggregator, and parked hosts that must never be contacted.
# A subdomain of any of these is denied too.
DENY_HOSTS = frozenset(
    {
        "aaram.pt",
        "ahotu.com",
        "cronosport.pt",
        "racefinder.pt",
        "running.life",
        "stopandgo.net",
        "stopandgo.pro",
        "worldsmarathons.com",
    }
)

_GDPR_SEGMENTS = frozenset(
    {
        "inscritos",
        "lista-inscritos",
        "participantes",
        "atletas",
        "startlist",
        "results",
        "resultados",
        "classificacoes",
    }
)


class UnsafeAddressError(Exception):
    """The target scheme or resolved address is not a global unicast HTTP endpoint."""


class RobotsDeniedError(Exception):
    """robots.txt, TDM-Reservation, or GDPR path rules disallow the URL."""


class DeniedHostError(Exception):
    """The host is on the deny list."""


class HttpStatusError(Exception):
    """The server answered with something other than a usable document."""


def host_is_denied(host: str) -> bool:
    """Return whether a host or any parent domain is on ``DENY_HOSTS``.

    Args:
        host: Hostname.

    Returns:
        True when the host must not be contacted.
    """
    labels = host.lower().rstrip(".").split(".")
    return any(".".join(labels[start:]) in DENY_HOSTS for start in range(len(labels)))


def is_gdpr_path(path: str) -> bool:
    """Return whether a URL path points to participant or result listings.

    Args:
        path: URL path component.

    Returns:
        True when any path segment is on the GDPR denylist.
    """
    segments = [seg for seg in path.lower().split("/") if seg]
    return any(seg in _GDPR_SEGMENTS for seg in segments)


def validate_target_url(url: str) -> tuple[str, str, str]:
    """Validate scheme, host denylist, and GDPR path rules for a URL.

    Args:
        url: Candidate URL.

    Returns:
        Tuple of ``(scheme, host, origin)``.

    Raises:
        UnsafeAddressError: Scheme is not http/https or host is missing.
        DeniedHostError: Host or a parent domain is on ``DENY_HOSTS``.
        RobotsDeniedError: Path matches the GDPR participant/results denylist.
    """
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise UnsafeAddressError(f"unsafe address: {url}")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise UnsafeAddressError(f"unsafe address: {url}")
    if host_is_denied(host):
        raise DeniedHostError(host)
    if is_gdpr_path(parsed.path):
        raise RobotsDeniedError(f"personal data path, not read: {url}")
    return scheme, host, f"{scheme}://{parsed.netloc}"


def address_is_global(ip: str) -> bool:
    """Return whether an address may be contacted.

    Args:
        ip: A literal IP address.

    Returns:
        True when the address is global unicast.
    """
    parsed = ipaddress.ip_address(ip)
    if _blocked(parsed):
        return False
    return parsed.is_global


def _blocked(parsed: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Blocked."""
    return bool(
        parsed.is_private
        or parsed.is_loopback
        or parsed.is_link_local
        or parsed.is_multicast
        or parsed.is_reserved
        or parsed.is_unspecified
    )


def header_value(headers: httpx.Headers, name: str) -> str:
    """Return one header, or an empty string when it is absent.

    Args:
        headers: Response or request headers.
        name: Header name. Matching is case-insensitive.

    Returns:
        The header value.
    """
    try:
        return headers[name]
    except KeyError:
        return ""


_TDM_ADAPTER: TypeAdapter[list[dict[str, object]] | dict[str, object]] = TypeAdapter(
    list[dict[str, object]] | dict[str, object]
)


def tdm_reserved_in_json(raw: bytes) -> bool:
    """Return whether a ``/.well-known/tdmrep.json`` payload reserves TDM rights.

    Args:
        raw: Response body bytes.

    Returns:
        True when the payload declares ``tdm-reservation: 1``.
    """
    try:
        parsed = _TDM_ADAPTER.validate_json(raw)
    except ValidationError:
        return False
    entries = parsed if isinstance(parsed, list) else [parsed]
    return any(str(item.get("tdm-reservation", "")).strip() == "1" for item in entries)
