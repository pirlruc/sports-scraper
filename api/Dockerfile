# syntax=docker/dockerfile:1

FROM python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e AS build
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /usr/local/bin/uv
WORKDIR /src
COPY pyproject.toml uv.lock README.md ./
COPY src src
COPY alembic alembic
COPY alembic.ini ./
RUN uv sync --frozen --no-dev --no-cache

FROM python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e AS runtime
SHELL ["/bin/ash", "-o", "pipefail", "-c"]
# The app stores everything in PostgreSQL. SQLite leaves with the package list of the base image, which
# is written again without it.
RUN apk upgrade --no-cache \
    && apk info -qR .python-rundeps | grep '^so:' | grep -v '^so:libsqlite3' \
        | xargs apk add --no-cache --virtual .app-rundeps \
    && apk del --no-cache .python-rundeps \
    && apk add --no-cache tzdata=2026f-r0 \
    && rm -rf /usr/local/lib/python3.13/ensurepip /usr/local/lib/python3.13/site-packages/pip* \
        /usr/local/lib/python3.13/sqlite3 /usr/local/lib/python3.13/lib-dynload/_sqlite3.*.so \
    && adduser -D -u 10001 app \
    && mkdir -p /opt/sports/.cache /empty-tmp \
    && touch /empty-tmp/.keep \
    && chown -R 10001:10001 /opt/sports/.cache /empty-tmp \
    && chmod 1777 /empty-tmp
COPY --from=build --chown=10001:10001 /src/.venv /opt/sports/.venv
COPY --from=build --chown=10001:10001 /src/src /opt/sports/src
COPY --from=build --chown=10001:10001 /src/alembic /opt/sports/alembic
COPY --from=build --chown=10001:10001 /src/alembic.ini /opt/sports/alembic.ini

FROM scratch
LABEL org.opencontainers.image.title="sports-scraper" \
      org.opencontainers.image.source="https://github.com/pirlruc/sports-scraper" \
      org.opencontainers.image.licenses="GPL-3.0-only"
COPY --from=runtime /lib /lib
COPY --from=runtime /usr/lib /usr/lib
COPY --from=runtime /usr/local /usr/local
COPY --from=runtime /usr/share/zoneinfo /usr/share/zoneinfo
COPY --from=runtime /etc/ssl /etc/ssl
COPY --from=runtime /etc/passwd /etc/passwd
COPY --from=runtime /etc/group /etc/group
COPY --from=runtime --chown=10001:10001 /opt/sports /opt/sports
COPY --from=runtime --chown=10001:10001 --chmod=1777 /empty-tmp /tmp
ENV PATH=/opt/sports/.venv/bin:/usr/local/bin:/usr/bin:/bin \
    PYTHONPATH=/opt/sports/src \
    PYTHONDONTWRITEBYTECODE=1 \
    CACHE_DIR=/opt/sports/.cache
WORKDIR /opt/sports
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "sports_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
