#!/bin/sh
# Local parity for the API, the web app, Compose, and Playwright (CI-008).
# ci-jobs: python-quality node-quality openapi api-lint web-lint api-build web-build api-scan web-scan api-publish web-publish compose-smoke docs ignore-horizon workflow-policy pins scaffold-verify threshold-drift suppressions dependency-review codeql scorecard release required schema-drift
set -eu

ROOT="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

API_IMAGE=sports-scraper-api:wave1
WEB_IMAGE=sports-scraper-web:wave1
IMAGE_MB="$(python3 scripts/read-threshold.py docs/guardrails/docker/profile.thresholds.yml image_max_size_mb)"
MAX_BYTES=$((IMAGE_MB * 1024 * 1024))
CC_MAX="$(python3 scripts/read-threshold.py docs/guardrails/python/profile.thresholds.yml max_cyclomatic_complexity)"
NODE_IMAGE=node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8
PLAYWRIGHT_IMAGE=mcr.microsoft.com/playwright:v1.66.0-noble

export API_KEY="${API_KEY:-test-api-key-0123456789}"
export POSTGRES_USER="${POSTGRES_USER:-sports}"
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-sports-local-db}"
export POSTGRES_DB="${POSTGRES_DB:-sports}"
export DATABASE_URL="${DATABASE_URL:-postgresql+psycopg://sports:sports@127.0.0.1:54330/sports}"
export SEED_DEMO="${SEED_DEMO:-1}"
# The gate has its own project, ports, and volumes. It never touches a running stack.
export COMPOSE_PROJECT_NAME=sports-gate
export COMPOSE_DISABLE_ENV_FILE=1
export POSTGRES_PORT=15432 API_PORT=18000 WEB_PORT=15173
API_URL="http://127.0.0.1:$API_PORT"
WEB_URL="http://127.0.0.1:$WEB_PORT"

vm_stack() {
	SPORTS_VERSION=gate WEB_PORT=15174 SCHEDULE_ENABLED=false \
		docker compose -p sports-gate-vm -f docker-compose.prod.yml "$@"
}

remove_stack() {
	vm_stack down -v --remove-orphans >/dev/null 2>&1 || true
	docker compose down -v --remove-orphans >/dev/null 2>&1 || true
}
trap remove_stack EXIT

if [ "$API_KEY" = "change-me" ] || [ -z "$API_KEY" ]; then
	echo "error: API_KEY must be set to a value other than change-me" >&2
	exit 1
fi

echo "==> test postgres"
docker compose -p api -f api/docker-compose.test.yml up --wait

echo "==> pins"
sh scripts/check-pins.sh

echo "==> threshold drift"
sh scripts/check-threshold-drift.sh

echo "==> docs"
test -s README.md
test -s docs/ai-agent-handoff.md
test -s CHANGELOG.md

echo "==> ignore horizon"
python3 - <<'PY'
import sys
from pathlib import Path

names = {".trivyignore", ".trivyignore.yaml", ".grype.yaml"}
skip = {".git", ".venv", ".cache", "node_modules", "build", "build-host", "guardrails"}


def walk(root: Path) -> list[str]:
    found: list[str] = []
    for path in root.iterdir():
        if path.name in skip:
            continue
        if path.is_dir():
            found.extend(walk(path))
        elif path.name in names:
            found.append(str(path))
    return found


found = walk(Path("."))
if found:
    print("scanner ignore files need a dated horizon: " + ", ".join(found), file=sys.stderr)
    raise SystemExit(1)
print("ignore horizon ok")
PY

echo "==> workflow policy"
python3 - <<'PY'
from pathlib import Path

for path in sorted(Path(".github/workflows").glob("*.yml")):
    text = path.read_text(encoding="utf-8")
    head = text.split("\njobs:", 1)[0]
    if "permissions: {}" not in head:
        raise SystemExit(f"{path} is missing top-level permissions: {{}}")
    if "github.run_id" in text:
        raise SystemExit(f"{path} concurrency uses github.run_id")
print("workflow policy ok")
PY

echo "==> suppressions"
python3 scripts/check_suppressions.py --base origin/main

echo "==> scaffold"
sh scripts/check-scaffold-local.sh

echo "==> openapi breaking changes"
# The scaffold step fetched the pinned script. CI compares with the base of the pull request.
git show "$(git merge-base origin/main HEAD):api/openapi.json" > /tmp/sports-openapi-base.json
bash .cache/commondevops/scripts/openapi-diff.sh /tmp/sports-openapi-base.json "$ROOT/api/openapi.json"

echo "==> workflow callers"
sh scripts/check-workflow-callers.sh

echo "==> required"
echo "ops, security, images, and release callers completed"

echo "==> api gates"
(
	cd api
	uv run ruff check src tests
	uv run ruff format --check src tests
	# Same tree CI typechecks. pydevops 3.11.4 High mypy_any_per_kloc_lt is 1.0.
	uv run mypy . --exclude '(\.devops|\.venv|docs/guardrails)' --any-exprs-report /tmp/sports-mypy
	uv run pylint ./src ./alembic ./scripts
	# CI replaces the configured ignore-paths, so its issue density also counts tests.
	uv run pylint . --ignore=.venv,.devops,docs --ignore-paths='\.devops' \
		--output-format=json --exit-zero > /tmp/sports-pylint.json
	uv run interrogate src
	uv run pydoclint .
	uv run bandit -c pyproject.toml -r src
	uv run radon cc . -s -j -e '.venv/*,.devops/*,docs/*' > /tmp/sports-radon.json
	uv run radon mi . -s -j -e '.venv/*,.devops/*,docs/*' > /tmp/sports-mi.json
	CC_MAX="$CC_MAX" python3 - <<'PY'
import json
import os
import re
import sys
from pathlib import Path

limit = int(os.environ["CC_MAX"])
# pydevops 3.11.4 scripts/quality_gates/config.py High tier.
any_per_kloc = 1.0
mi_min = 40.0
mi_avg_min = 60.0
issues_per_kloc = 5.0
bad = []
for path, items in json.load(open("/tmp/sports-radon.json", encoding="utf-8")).items():
    for item in items:
        score = item.get("complexity", 0)
        if score > limit:
            bad.append(f"cc {path} {item.get('name')} {score}")
scores = []
for path, info in json.load(open("/tmp/sports-mi.json", encoding="utf-8")).items():
    score = info["mi"] if isinstance(info, dict) else info
    scores.append(score)
    if score < mi_min:
        bad.append(f"mi {path} {score:.2f}")
average = sum(scores) / len(scores)
print(f"mi average: {average:.2f} (limit >= {mi_avg_min})")
if average < mi_avg_min:
    bad.append(f"mi average {average:.2f}")
report = Path("/tmp/sports-mypy/any-exprs.txt").read_text(encoding="utf-8")
anys = None
for line in report.splitlines():
    if line.strip().startswith("Total"):
        anys = int(line.split()[1])
if anys is None:
    bad.append("any-exprs report has no Total row")
else:
    # cloc, which CI uses, counts a docstring as a comment.
    sloc = 0
    quoted = re.compile(r'^\s*"""[\s\S]*?"""[^\S\n]*$', re.MULTILINE)
    for path in Path(".").rglob("*.py"):
        rel = path.as_posix()
        if rel.startswith((".venv/", ".devops/", "docs/")) or "/.venv/" in rel:
            continue
        for raw in quoted.sub("", path.read_text(encoding="utf-8")).splitlines():
            body = raw.strip()
            if body and not body.startswith("#"):
                sloc += 1
    density = (anys * 1000.0) / sloc if sloc else 999.0
    print(f"any-exprs: {anys} / {sloc} SLOC = {density:.3f} per 1k (limit < {any_per_kloc})")
    issues = len(json.load(open("/tmp/sports-pylint.json", encoding="utf-8")))
    per_kloc = issues * 1000.0 / sloc if sloc else 999.0
    print(f"pylint: {issues} issues = {per_kloc:.2f} per 1k SLOC (limit <= {issues_per_kloc})")
    if per_kloc > issues_per_kloc:
        bad.append(f"pylint density {per_kloc:.2f}")
    if density >= any_per_kloc:
        bad.append(f"any density {density:.3f}")
if bad:
    print("\n".join(bad), file=sys.stderr)
    sys.exit(1)
print(f"radon: all functions at or under {limit} and MI at or above {mi_min:.0f}")
PY
	uv run pytest
)

echo "==> schema drift"
(
	cd web
	npm ci --no-audit --no-fund
	npm run generate:api
)
git diff --exit-code -- web/src/api/schema.d.ts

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

echo "==> compose file for a virtual machine"
docker tag "$API_IMAGE" ghcr.io/pirlruc/sports-scraper-api:gate
docker tag "$WEB_IMAGE" ghcr.io/pirlruc/sports-scraper-web:gate
vm_stack up --wait --pull never
curl -fsS http://127.0.0.1:15174/api/v1/health
# Only the web port may be published, and only on the loopback address (DOCKER-COMPOSE-006).
published="$(vm_stack ps --format '{{.Ports}}' | grep -oE '[0-9a-f.:]*->' || true)"
if [ "$published" != "127.0.0.1:15174->" ]; then
	echo "unexpected published ports: $published" >&2
	exit 1
fi
vm_stack down -v

echo "==> root compose"
# The browser checks count seeded races, and a check must not crawl real sites.
export SCHEDULE_ENABLED=false
# A key in .env would switch the model on, and the checks would spend its budget.
export LLM_API_KEY=
remove_stack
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
	if curl -fsS $API_URL/api/v1/health >/dev/null && curl -fsS $WEB_URL/ >/dev/null; then
		break
	fi
	i=$((i + 1))
	sleep 2
done
curl -fsS $API_URL/api/v1/health
echo "==> web proxy and security headers"
curl -fsS $WEB_URL/api/v1/health
for path in / /prazos; do
	headers=$(curl -fsS -D - -o /dev/null "$WEB_URL$path")
	for wanted in "img-src 'self' data: https://tile.openstreetmap.org" "connect-src 'self';" "geolocation=(self)" "nosniff"; do
		printf '%s\n' "$headers" | grep -qF "$wanted" || {
			echo "$path lacks: $wanted" >&2
			exit 1
		}
	done
done

echo "==> playwright"
docker run --rm --network host -v "$ROOT/web:/src" -w /src -e CI=1 -e WEB_URL="$WEB_URL" -e API_KEY "$PLAYWRIGHT_IMAGE" \
	npx playwright test

echo "==> check-ci-local passed"
