"""Keep a provider key in the database so that only this server can read it.

``SETTINGS_KEY`` holds one or more Fernet keys, separated by commas. The first one encrypts, and
every one decrypts, so a key can be replaced without entering the provider keys again.
"""

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from pydantic import SecretStr


def vault(settings_key: SecretStr) -> MultiFernet | None:
    """Open the vault of ``SETTINGS_KEY``.

    Args:
        settings_key: One or more keys, separated by commas.

    Returns:
        The vault, or None when no key is set.

    Raises:
        ValueError: A key is not a Fernet key. The text does not repeat it.
    """
    keys = [part.strip() for part in settings_key.get_secret_value().split(",") if part.strip()]
    if not keys:
        return None
    try:
        return MultiFernet([Fernet(key) for key in keys])
    except ValueError as exc:
        raise ValueError("SETTINGS_KEY is not a Fernet key") from exc


def seal(box: MultiFernet, purpose: str, secret: SecretStr) -> str:
    """Encrypt a key for one purpose.

    Args:
        box: The vault.
        purpose: What the key is for. ``unseal`` needs the same text.
        secret: The key.

    Returns:
        Text that can be stored.
    """
    return box.encrypt(f"{purpose}\n{secret.get_secret_value()}".encode()).decode()


def unseal(box: MultiFernet | None, purpose: str, stored: str) -> SecretStr | None:
    """Decrypt a key, if it was stored for this purpose.

    Args:
        box: The vault, or None.
        purpose: What the key is for. A row copied over another one is refused.
        stored: Text of ``seal``.

    Returns:
        The key, or None when this server cannot read it.
    """
    if box is None:
        return None
    try:
        said, _, secret = box.decrypt(stored).decode().partition("\n")
    except InvalidToken:
        return None
    return SecretStr(secret) if said == purpose else None
