"""URL scheme validation for scraped and submitted links."""

from collections.abc import Callable
from urllib.parse import urljoin, urlparse


def safe_http_url(value: str) -> str:
    """Return ``value`` if it is a clean http/https URL, else ``""``.

    Args:
        value: Raw URL string.

    Returns:
        Stripped http/https URL without embedded credentials, or ``""``.
    """
    cleaned = value.strip()
    if not cleaned:
        return ""
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        # ``http://[x`` opens an address that never closes.
        return ""
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    if parsed.username is not None or parsed.password is not None:
        return ""
    return cleaned


def absolute_url(base: str, href: str) -> str:
    """Resolve a link of a page. A malformed link costs itself, not the page.

    Args:
        base: Address of the page.
        href: Link as the page writes it.

    Returns:
        The absolute address, or ``""`` when the link is not one.
    """
    try:
        return urljoin(base, href)
    except ValueError:
        return ""


def require_http_url(
    value: str,
    field_name: str,
    error_factory: Callable[[int, str, str], Exception],
) -> str:
    """Validate an optional URL, raising via ``error_factory`` when invalid.

    Args:
        value: Raw URL string.
        field_name: Field label for the error message.
        error_factory: Callable returning an Exception for ``(status_code, code, message)``.

    Returns:
        Sanitized URL string or ``""``.

    Raises:
        Exception: Raised via ``error_factory`` when the URL is invalid.
    """
    cleaned = value.strip()
    if not cleaned:
        return ""
    checked = safe_http_url(cleaned)
    if not checked:
        raise error_factory(400, "bad_url", f"{field_name} must be a valid http/https URL")
    return checked
