"""URL, host, GDPR path, and global-address guards for outbound HTTP."""

import ipaddress
import re
from urllib.parse import ParseResult, urlparse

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

# Hosts whose terms allow private reading only. ``SCRAPER_PRIVATE_NONCOMMERCIAL`` opens them.
OPT_IN_HOSTS = frozenset(
    {
        "acorrer.pt",
        "all4running.pt",
        "aminhacorrida.pt",
        "fpacompeticoes.pt",
        "fpatletismo.pt",
        "portugalrunning.com",
    }
)

# A race site has no reason to listen elsewhere, and other ports reach internal services.
_PORTS = frozenset({80, 443})

_GDPR_SEGMENTS = frozenset(
    {
        "inscritos",
        "lista-inscritos",
        "listainscritos",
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


class DownloadDeadlineError(httpx.HTTPError):
    """The caller stopped waiting. It says nothing about the site."""


class HttpStatusError(Exception):
    """The server answered with something other than a usable document."""


def host_is_denied(host: str) -> bool:
    """Return whether a host or any parent domain is on ``DENY_HOSTS``.

    Args:
        host: Hostname.

    Returns:
        True when the host must not be contacted.
    """
    return _is_under(host, DENY_HOSTS)


def host_needs_opt_in(host: str) -> bool:
    """Return whether a host is read only after the operator opted in.

    Args:
        host: Hostname.

    Returns:
        True for a Tier 1B host and its subdomains.
    """
    return _is_under(host, OPT_IN_HOSTS)


def _is_under(host: str, domains: frozenset[str]) -> bool:
    """Return whether a host is one of the domains or a subdomain of one."""
    labels = host.lower().rstrip(".").split(".")
    return any(".".join(labels[start:]) in domains for start in range(len(labels)))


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
        UnsafeAddressError: Scheme is not http/https, the host is missing, the address carries
            credentials, or the port is not 80 or 443.
        DeniedHostError: Host or a parent domain is on ``DENY_HOSTS``.
        RobotsDeniedError: Path matches the GDPR participant/results denylist.
    """
    try:
        parsed = urlparse(url)
    except ValueError as exc:
        raise UnsafeAddressError(f"unsafe address: {url}") from exc
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise UnsafeAddressError(f"unsafe address: {url}")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise UnsafeAddressError(f"unsafe address: {url}")
    _check_authority(parsed, host)
    if host_is_denied(host):
        raise DeniedHostError(host)
    if is_gdpr_path(parsed.path):
        raise RobotsDeniedError(f"personal data path, not read: {url}")
    return scheme, host, f"{scheme}://{parsed.netloc}"


def _check_authority(parsed: ParseResult, host: str) -> None:
    """Refuse credentials, which would reach the Host header, and any port but the web ones."""
    if parsed.username is not None or parsed.password is not None:
        raise UnsafeAddressError(f"credentials in the address of {host}")
    if _port(parsed) not in _PORTS:
        raise UnsafeAddressError(f"unsafe port of {host}")


def _port(parsed: ParseResult) -> int:
    """Return the port of a URL, or the one of its scheme. A port that is no number is 0."""
    try:
        port = parsed.port
    except ValueError:
        return 0
    if port is None:
        return 443 if parsed.scheme.lower() == "https" else 80
    return port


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


_META_TAG = re.compile(rb"<meta\b[^>]{0,400}>", re.IGNORECASE)
_TDM_NAME = re.compile(rb"name\s*=\s*[\"']?tdm-reservation\b", re.IGNORECASE)
_TDM_ON = re.compile(rb"content\s*=\s*[\"']?\s*1\b", re.IGNORECASE)


def tdm_reserved_in_html(body: bytes) -> bool:
    """Return whether a page reserves TDM rights in a ``meta`` tag.

    Args:
        body: Response body bytes.

    Returns:
        True when a tag declares ``tdm-reservation`` as 1.
    """
    tags = (found.group(0) for found in _META_TAG.finditer(body))
    return any(_TDM_NAME.search(tag) and _TDM_ON.search(tag) for tag in tags)
