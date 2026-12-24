#!/bin/sh
# The environment of the hosted browser tests: the stack of docker-compose.yml with the demo races,
# no crawl of real sites, and no model key. nodedevops node-e2e runs this before the stack starts
# and reads GITHUB_ENV. Locally, scripts/check-ci-local.sh sets the same values.
set -eu

cat >>"${GITHUB_ENV:?GITHUB_ENV names the file of the job}" <<'ENV'
POSTGRES_USER=sports
POSTGRES_PASSWORD=sports-e2e-only
POSTGRES_DB=sports
API_KEY=test-api-key-0123456789ab
SEED_DEMO=1
SCHEDULE_ENABLED=false
LLM_DEFAULT_API_KEY=
ENV
