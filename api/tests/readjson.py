"""Parse API responses with the declared models."""

import httpx2
from pydantic import BaseModel


def read_model[ModelT: BaseModel](response: httpx2.Response, model: type[ModelT]) -> ModelT:
    """Read model."""
    return model.model_validate_json(response.content)
