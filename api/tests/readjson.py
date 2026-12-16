"""Parse API responses with the declared models."""

import httpx
from pydantic import BaseModel


def read_model[ModelT: BaseModel](response: httpx.Response, model: type[ModelT]) -> ModelT:
    """Read model."""
    return model.model_validate_json(response.content)
