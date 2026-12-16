# syntax=docker/dockerfile:1

FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS build
COPY --from=ghcr.io/astral-sh/uv:0.9.17@sha256:5cb6b54d2bc3fe2eb9a8483db958a0b9eebf9edff68adedb369df8e7b98711a2 /uv /usr/local/bin/uv
WORKDIR /src
COPY pyproject.toml uv.lock README.md ./
COPY src src
COPY alembic alembic
COPY alembic.ini ./
RUN uv sync --frozen --no-dev --no-cache

FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d
LABEL org.opencontainers.image.title="sports-scraper" \
      org.opencontainers.image.source="https://github.com/pirlruc/sports-scraper" \
      org.opencontainers.image.licenses="GPL-3.0-only"
RUN useradd --uid 10001 --create-home app
COPY --from=build --chown=10001:10001 /src/.venv /opt/sports/.venv
COPY --from=build --chown=10001:10001 /src/src /opt/sports/src
COPY --from=build --chown=10001:10001 /src/alembic /opt/sports/alembic
COPY --from=build --chown=10001:10001 /src/alembic.ini /opt/sports/alembic.ini
ENV PATH=/opt/sports/.venv/bin:/usr/local/bin:/usr/bin:/bin \
    PYTHONPATH=/opt/sports/src \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /opt/sports
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "sports_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
