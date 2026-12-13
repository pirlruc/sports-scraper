#!/bin/sh
# Local parity for the API, the web app, Compose, and Playwright (CI-008).
# ci-jobs: python-quality node-quality openapi container-lint
set -eu

ROOT="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

API_IMAGE=sports-scraper-api:wave1
WEB_IMAGE=sports-scraper-web:wave1
MAX_BYTES=$((300 * 1024 * 1024))
NODE_IMAGE=node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8
PLAYWRIGHT_IMAGE=mcr.microsoft.com/playwright:v1.66.0-noble

export API_KEY="${API_KEY:-test-api-key-0123456789}"
export POSTGRES_USER="${POSTGRES_USER:-sports}"
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-sports-local-db}"
export POSTGRES_DB="${POSTGRES_DB:-sports}"
export DATABASE_URL="${DATABASE_URL:-postgresql+psycopg://sports:sports@127.0.0.1:54330/sports}"

if [ "$API_KEY" = "change-me" ] || [ -z "$API_KEY" ]; then
	echo "error: API_KEY must be set to a value other than change-me" >&2
	exit 1
fi

echo "==> test postgres"
docker compose -f api/docker-compose.test.yml up --wait

echo "==> api gates"
(
	cd api
	uv run ruff check src
	uv run ruff format --check src
	uv run mypy src
	uv run pylint src
	uv run interrogate src
	uv run pydoclint .
	uv run bandit -c pyproject.toml -r src
	uv run radon cc src -s -j > /tmp/sports-radon.json
	python3 - <<'PY'
import json
import sys

bad = []
for path, items in json.load(open("/tmp/sports-radon.json", encoding="utf-8")).items():
    for item in items:
        score = item.get("complexity", 0)
        if score > 8:
            bad.append(f"{path} {item.get('name')} {score}")
if bad:
    print("\n".join(bad), file=sys.stderr)
    sys.exit(1)
print("radon: all functions at or under 8")
PY
	uv run pytest
)

echo "==> web gates"
docker run --rm -v "$ROOT:/src" -w /src/web "$NODE_IMAGE" \
	sh -c "npm run typecheck && npm run lint && npm run test:coverage"

echo "==> images"
docker build -t "$API_IMAGE" api
docker build -t "$WEB_IMAGE" web
python3 - "$API_IMAGE" "$MAX_BYTES" <<'PY'
import json
import subprocess
import sys

image, limit = sys.argv[1], int(sys.argv[2])
raw = subprocess.check_output(["docker", "image", "inspect", image, "--format", "{{.Size}}"], text=True)
size = int(raw.strip())
print(f"{image} {size} bytes (limit {limit})")
if size > limit:
    sys.exit(1)
PY

echo "==> root compose"
docker compose up --wait --build

echo "==> postgres dump and restore"
docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > /tmp/sports-scraper.dump
docker compose exec -T postgres psql -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE IF EXISTS sports_restore"
docker compose exec -T postgres psql -U "$POSTGRES_USER" -d postgres -c "CREATE DATABASE sports_restore"
docker compose exec -T postgres pg_restore -U "$POSTGRES_USER" -d sports_restore --no-owner --exit-on-error < /tmp/sports-scraper.dump
echo "pg_dump and pg_restore succeeded ($(wc -c < /tmp/sports-scraper.dump) bytes)"

echo "==> wait for the published API and web"
i=0
while [ "$i" -lt 30 ]; do
	if curl -fsS http://127.0.0.1:8000/api/v1/health >/dev/null && curl -fsS http://127.0.0.1:5173/ >/dev/null; then
		break
	fi
	i=$((i + 1))
	sleep 2
done
curl -fsS http://127.0.0.1:8000/api/v1/health
curl -fsS -o /dev/null http://127.0.0.1:5173/

echo "==> playwright"
docker run --rm --network host -v "$ROOT/web:/src" -w /src -e CI=1 "$PLAYWRIGHT_IMAGE" \
	npx playwright test

echo "==> check-ci-local passed"
