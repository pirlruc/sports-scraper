#!/bin/sh
# Local parity for the API, the web app, their images, and the Compose stack (CI-008). It uses the
# same paths, excludes, and pinned scripts as CI. A job that cannot run here prints
# `skipped: <job> (reason)`, and the run fails when a job below is neither run nor named.
# ci-jobs: python-quality openapi-diff image-guard api-lint api-build api-scan api-publish web-lint web-build web-scan web-publish compose-smoke required docs policy migration pins scaffold-verify threshold-drift suppressions dependency-review codeql scorecard version-preflight version supply-chain images release release-digests release-env backup proxy-trust mutation node-quality browser schema-drift eol-python eol-node rescan-api rescan-web deviation-reminder
set -eu

ROOT="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

API_IMAGE=sports-scraper-api:local
WEB_IMAGE=sports-scraper-web:local
REPORTS="$ROOT/.cache/reports"
CONTAINER="$ROOT/.cache/containerdevops"
CONTAINER_PIN=ddad4e921bbc52089d9b18ca6f1886cf6a3065ef # containerdevops 6.27.0, as images.yml pins it
NODEDEVOPS="$ROOT/.cache/nodedevops"
NODE_PIN=1a9ec968f5df5572ad839592a792e703b1f1d4de # nodedevops 1.11.0, as web-ci.yml pins it
IMAGE_MB="$(python3 scripts/read-threshold.py docs/guardrails/docker/profile.thresholds.yml image_max_size_mb)"
MAX_BYTES=$((IMAGE_MB * 1024 * 1024))
CC_MAX="$(python3 scripts/read-threshold.py docs/guardrails/python/profile.thresholds.yml max_cyclomatic_complexity)"
NODE_IMAGE=node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202
export CC_MAX

# The gate has its own Compose project, ports, and volumes. It never touches a running stack.
export COMPOSE_PROJECT_NAME=sports-gate
export COMPOSE_DISABLE_ENV_FILE=1
export POSTGRES_PORT=15432 API_PORT=18000 WEB_PORT=15173 PROXY_SUBNET=10.213.77.16/28
API_URL="http://127.0.0.1:$API_PORT"
WEB_URL="http://127.0.0.1:$WEB_PORT"
# The test database of api/docker-compose.test.yml.
export DATABASE_URL="${DATABASE_URL:-postgresql+psycopg://sports:sports@127.0.0.1:54330/sports}"

RAN=""
SKIPPED=""
ran() {
	RAN="${RAN} $*"
}
skipped() {
	echo "skipped: $1 ($2)"
	SKIPPED="${SKIPPED} $1"
}

# Parts that share no file, port, or database run together. Each writes its own log, and
# finish_parts prints every log in order and fails when one part failed.
PARTS=""
start_part() {
	"$1" >"$REPORTS/$1.log" 2>&1 &
	PARTS="${PARTS} $1:$!"
}
finish_parts() {
	broken=""
	for part in $PARTS; do
		wait "${part##*:}" || broken="${broken} ${part%%:*}"
		echo "==> ${part%%:*}"
		cat "$REPORTS/${part%%:*}.log"
	done
	PARTS=""
	if [ -n "$broken" ]; then
		echo "failed:${broken}" >&2
		exit 1
	fi
}
cleanup() {
	sh scripts/restore-check.sh cleanup >/dev/null 2>&1 || true
	docker compose down -v --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT

# A value of the workflow files, so that it is never written twice.
workflow_value() {
	.cache/scaffold-venv/bin/python - "$@" <<'PY'
import sys

import yaml

path, job, key = sys.argv[1:4]
print(yaml.safe_load(open(path, encoding="utf-8"))["jobs"][job]["with"][key].strip())
PY
}

# Clone a repository at a commit into a folder, unless it is already there.
pinned_checkout() {
	dest="$1"
	url="$2"
	pin="$3"
	if [ "$(git -C "$dest" rev-parse HEAD 2>/dev/null || true)" != "$pin" ]; then
		rm -rf "$dest"
		mkdir -p "$dest"
		git -C "$dest" init -q
		git -C "$dest" fetch -q --depth 1 "$url" "$pin"
		git -C "$dest" checkout -q --detach FETCH_HEAD
	fi
}

echo "==> base branch"
# Every comparison with the base needs the base as GitHub has it.
git fetch --quiet origin main

echo "==> test postgres"
docker compose -p api -f api/docker-compose.test.yml up --wait

echo "==> pins, thresholds, docs, callers"
sh scripts/check-pins.sh
sh scripts/check-threshold-drift.sh
sh scripts/check-workflow-callers.sh
for file in README.md CHANGELOG.md docs/ai-agent-handoff.md docs/issues.yml SECURITY.md; do
	test -s "$file"
done
python3 scripts/lint-doc-links.py

echo "==> secrets"
# The same version and range as CI: the repository root, its .gitleaks.toml, and the history of every branch.
GIT_COMMON="$(git rev-parse --path-format=absolute --git-common-dir)"
docker run --rm -u "$(id -u):$(id -g)" -v "$ROOT:$ROOT:ro" -v "$GIT_COMMON:$GIT_COMMON:ro" -w "$ROOT" \
	ghcr.io/gitleaks/gitleaks@sha256:b109bc5f8f76a38196a3e413704fc5b9e3c32360bce4e4b603bd6f45b3721dbb \
	detect --source . --config .gitleaks.toml --no-banner --redact

echo "==> scaffold, the pinned commondevops, and its virtual environment"
sh scripts/check-scaffold-local.sh

echo "==> containerdevops and nodedevops at the pins of the workflows"
pinned_checkout "$CONTAINER" https://github.com/pirlruc/containerdevops.git "$CONTAINER_PIN"
grep -q "container-lint.yml@${CONTAINER_PIN}" .github/workflows/images.yml
pinned_checkout "$NODEDEVOPS" https://github.com/pirlruc/nodedevops.git "$NODE_PIN"
grep -q "node-quality.yml@${NODE_PIN}" .github/workflows/web-ci.yml

echo "==> shell: ShellCheck in the dialect of the scripts (sh), and shfmt (SHELL-LINT-001, -002)"
sh scripts/lint-shell.sh

echo "==> suppressions"
python3 scripts/check_suppressions.py --base origin/main
ran suppressions

echo "==> openapi breaking changes"
# openapi.yml runs the pinned script, and so does this.
base="$(git merge-base origin/main HEAD)"
if git cat-file -e "$base:api/openapi.json" 2>/dev/null; then
	git show "$base:api/openapi.json" >.cache/openapi-base.json
	bash .cache/commondevops/scripts/openapi-diff.sh "$ROOT/.cache/openapi-base.json" "$ROOT/api/openapi.json"
else
	echo "no document on the base commit"
fi
ran openapi-diff

echo "==> the document is the one that the code writes"
mkdir -p "$REPORTS"
(
	cd api
	uv sync --frozen
	uv run python scripts/export_openapi.py
)
git diff --exit-code -- api/openapi.json

# The pinned run-ops-local runs docs, policy, migration, pins, scaffold-verify, threshold-drift,
# suppressions, and backup (scripts/restore-check.sh) of ops.yml, and the version check of release.yml.
# It names the others.
ops_and_release() {
	sh scripts/run-ops-local.sh .github/workflows/ops.yml
	sh scripts/run-ops-local.sh .github/workflows/release.yml
}
api_gates() {
	cd api
	uv run ruff check .
	uv run ruff format --check .
	# Same tree CI typechecks. pydevops 4.1.0 High mypy_any_per_kloc_lt is 1.0, with strict mypy.
	uv run mypy . --exclude '(\.devops|\.venv|docs/guardrails)' --any-exprs-report "$REPORTS/mypy"
	uv run pylint ./src ./alembic ./scripts
	# CI puts src/ and tests/ on PYTHONPATH and replaces the configured ignore-paths, so its issue
	# density also counts tests.
	PYTHONPATH=src:tests uv run pylint . --ignore=.devops,build,.gradle,.venv,.github --ignore-paths='\.devops' \
		--output-format=json --exit-zero >"$REPORTS/pylint.json"
	uv run interrogate src
	uv run pydoclint .
	uv run bandit -q -c pyproject.toml -r src
	uv run radon cc . -s -j -e '.venv/*,.devops/*,docs/*' >"$REPORTS/cc.json"
	uv run radon mi . -s -j -e '.venv/*,.devops/*,docs/*' >"$REPORTS/mi.json"
	python3 ../scripts/check-quality-density.py "$REPORTS"
	# vulture_deptry_gate (PY-QUAL-003): the command and the exclude of pydevops 4.1.0.
	uv run vulture . --exclude ".devops,.venv,.github,build,dist"
	uv run deptry .
	# hypothesis_profile: ci (PY-TEST-004), checked as pydevops does, from tests/ alone.
	uv run python -c "import sys; sys.path.insert(0, 'tests'); import conftest; from hypothesis import settings; assert settings.get_profile('ci').derandomize"
	# pip-audit, as python-quality runs it, over the locked runtime dependencies.
	uv export --frozen --no-dev --no-emit-project --format requirements-txt >"$REPORTS/requirements.txt"
	uvx --from pip-audit==2.10.1 pip-audit --requirement "$REPORTS/requirements.txt" --no-deps --disable-pip
	# The models and the migrations describe one schema (PY-API-004).
	uv run alembic upgrade head
	uv run alembic check
	uv run pytest -q --hypothesis-profile ci
}
# node-quality and schema-drift
web_gates() {
	docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$ROOT:$ROOT" -w "$ROOT/web" "$NODE_IMAGE" sh -ec '
		npm ci --no-audit --no-fund
		npm audit --audit-level=high
		npx --no-install eslint .
		npm run format:check
		npx --no-install knip
		npm run typecheck
		npm run test:coverage
		npm run generate:api'
	# The committed client is the generated one.
	git diff --exit-code -- web/src/api/schema.d.ts
	(cd web && node "$NODEDEVOPS/scripts/check-strict-tsc.mjs" tsconfig.json)
}
# hadolint, base age, size, dive, trivy, syft, and grype as the build and scan jobs run them
image_gates() {
	for name in api web; do
		image="sports-scraper-$name:local"
		docker build -q -t "$image" "$name"
		bash "$CONTAINER/scripts/check-container-local.sh" --dockerfile "$ROOT/$name/Dockerfile" --context "$ROOT/$name" \
			--size-class application --image "$image"
		size="$(docker image inspect "$image" --format '{{.Size}}')"
		echo "$image $size bytes (limit $MAX_BYTES)"
		test "$size" -le "$MAX_BYTES"
		# dockle with no exemption, as the build job runs it.
		sh "$CONTAINER/scripts/dockle-image.sh" "$image"
	done
}

echo "==> ops, api, web, and images, at the same time"
start_part ops_and_release
start_part api_gates
start_part web_gates
start_part image_gates
finish_parts
ran docs policy migration pins scaffold-verify threshold-drift backup
ran version-preflight
skipped version "a one-line output of the tag, which only a tag push has"
skipped supply-chain "needs the SBOM and the code scanning upload of a tag run"
skipped release "needs contents: write on a tag"
skipped release-digests "needs the published images and contents: write"
skipped release-env "needs the published images and contents: write. The stores check below reads the digest variables of the file"
skipped images "the same jobs run below as api-lint, web-lint, api-build, web-build, the scans, and compose-smoke"
skipped required "an aggregate of GitHub job results"
ran python-quality node-quality schema-drift
ran api-lint api-build api-scan web-lint web-build web-scan
echo "note: python-quality runs the tools of api/uv.lock here and the ci-python image in CI, so a tool release can differ"

echo "==> compose file for a virtual machine, with the forwarded client address (APP-HTTP-007)"
sh scripts/check-proxy-trust.sh
ran proxy-trust

echo "==> compose"
# The values of the hosted browser tests: demo races, no crawl of real sites, no model key.
envfile="$(mktemp)"
GITHUB_ENV="$envfile" sh scripts/e2e-env.sh
while IFS= read -r setting; do
	export "$setting"
done <"$envfile"
rm -f "$envfile"
docker compose up --wait --build --quiet-pull
curl -fsS "$API_URL/api/v1/health"
curl -fsS "$WEB_URL/api/v1/health" # through the web app
curl -fsS -o /dev/null "$WEB_URL/"

echo "==> header checks of compose-smoke"
# The http_checks of images.yml, run by the script that the hosted job runs, on the ports of the gate.
HTTP_CHECKS="$(workflow_value .github/workflows/images.yml compose-smoke http_checks | sed "s/127.0.0.1:5173/127.0.0.1:${WEB_PORT}/")" \
	python3 "$CONTAINER/scripts/http_checks.py"
ran compose-smoke

echo "==> forwarded client address (APP-HTTP-007), dev stack"
sh scripts/check-forwarded.sh "$(docker compose ps -q api)" "$(docker compose ps -q worker)"

echo "==> browser (node-e2e): Playwright and axe, from the pinned scripts and the pinned image"
PLAYWRIGHT_IMAGE="$(workflow_value .github/workflows/web-ci.yml browser playwright_image)"
AXE_PAGES="$(workflow_value .github/workflows/web-ci.yml browser axe_pages)"
export PLAYWRIGHT_IMAGE AXE_PAGES WORKSPACE="$ROOT" GATES="$NODEDEVOPS/scripts" BASE_URL="$WEB_URL" PASS_ENV="WEB_URL API_KEY"
export WEB_URL
(
	cd web
	docker run --rm --network host -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$ROOT:$ROOT" -w "$ROOT/web" "$NODE_IMAGE" npm ci --no-audit --no-fund
	bash "$GATES/in-browser-image.sh" env CI=1 npx --no-install playwright test --reporter=list
	npm ci --prefix "$GATES/browser" --no-audit --no-fund
	PASS_ENV="AXE_PAGES" bash "$GATES/in-browser-image.sh" node "$GATES/browser/axe.mjs"
)
ran browser

echo "==> jobs that only GitHub or a schedule can run"
skipped image-guard "runs only on a Dependabot pull request"
skipped api-publish "pushes and signs the image, which needs the registry and a tag"
skipped web-publish "pushes and signs the image, which needs the registry and a tag"
skipped dependency-review "needs the pull request diff from the GitHub API"
skipped codeql "needs the code scanning upload"
skipped scorecard "needs the GitHub API and runs on the default branch"
skipped mutation "weekly: mutmut for the API and StrykerJS for the web app. Both are reusable workflows of the ops repositories"
skipped eol-python "monthly: reads endoflife.date and writes issues"
skipped eol-node "monthly: reads endoflife.date and writes issues"
skipped rescan-api "weekly: scans the released image, which needs the registry and the code scanning upload"
skipped rescan-web "weekly: scans the released image, which needs the registry and the code scanning upload"
skipped deviation-reminder "weekly: writes issues"

echo "==> every job of the workflows is run or named above"
.cache/scaffold-venv/bin/python - "$RAN" "$SKIPPED" <<'PY'
import pathlib
import sys

import yaml

handled = set(sys.argv[1].split()) | set(sys.argv[2].split())
text = pathlib.Path("scripts/check-ci-local.sh").read_text(encoding="utf-8")
listed = set(next(line for line in text.splitlines() if line.startswith("# ci-jobs: ")).split()[2:])
found = {
    job
    for path in pathlib.Path(".github/workflows").glob("*.yml")
    for job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]
}
problems = sorted(found - listed) + sorted(listed - found) + sorted(listed - handled)
if problems:
    sys.exit("jobs that are not in the marker, or not run or named: " + " ".join(problems))
print(f"{len(found)} jobs: {len(set(sys.argv[1].split()))} run, {len(set(sys.argv[2].split()))} named as skipped")
PY

echo "==> check-ci-local passed"
