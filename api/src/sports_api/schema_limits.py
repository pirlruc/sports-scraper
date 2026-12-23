"""Length limits of request fields that the OpenAPI document does not publish."""

from pydantic import AfterValidator


def at_most(size: int) -> AfterValidator:
    """Return a validator that refuses a text longer than ``size`` characters.

    Args:
        size: Most characters allowed.

    Returns:
        A validator for ``Annotated[str, ...]``. The answer is 422, as for ``max_length``.
    """

    def check(value: str) -> str:
        """Refuse a value that is too long."""
        if len(value) > size:
            raise ValueError(f"at most {size} characters")
        return value

    return AfterValidator(check)
