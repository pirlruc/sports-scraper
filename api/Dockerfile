# syntax=docker/dockerfile:1

FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS build
COPY --from=ghcr.io/astral-sh/uv:0.9.17@sha256:5cb6b54d2bc3fe2eb9a8483db958a0b9eebf9edff68adedb369df8e7b98711a2 /uv /usr/local/bin/uv
WORKDIR /src
COPY pyproject.toml uv.lock README.md ./
COPY src src
COPY alembic alembic
COPY alembic.ini ./
RUN uv sync --frozen --no-dev --no-cache

FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
LABEL org.opencontainers.image.title="sports-scraper" \
      org.opencontainers.image.source="https://github.com/pirlruc/sports-scraper" \
      org.opencontainers.image.licenses="GPL-3.0-only"
RUN useradd --uid 10001 --create-home app && mkdir -p /opt/sports/.cache && chown 10001:10001 /opt/sports/.cache
COPY --from=build --chown=10001:10001 /src/.venv /opt/sports/.venv
COPY --from=build --chown=10001:10001 /src/src /opt/sports/src
COPY --from=build --chown=10001:10001 /src/alembic /opt/sports/alembic
COPY --from=build --chown=10001:10001 /src/alembic.ini /opt/sports/alembic.ini
ENV PATH=/opt/sports/.venv/bin:/usr/local/bin:/usr/bin:/bin \
    PYTHONPATH=/opt/sports/src \
    PYTHONDONTWRITEBYTECODE=1 \
    CACHE_DIR=/tmp/sports-cache
WORKDIR /opt/sports
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "sports_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
