"""Write the OpenAPI document without opening the database."""

import json
from pathlib import Path

from sports_api.app import create_app
from sports_api.settings import Settings


def main() -> None:
    """Write api/openapi.json from the FastAPI application."""
    settings = Settings(
        api_key="export-placeholder-key",
        database_url="postgresql+psycopg://sports:sports@127.0.0.1/sports",
    )
    document = create_app(settings).openapi()
    target = Path(__file__).resolve().parents[1] / "openapi.json"
    target.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
