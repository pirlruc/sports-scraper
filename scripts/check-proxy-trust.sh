#!/bin/sh
# Run docker-compose.prod.yml with the images of this checkout, and check that the API trusts a
# forwarded client address only from the web proxy (APP-HTTP-007), that every image of the file has
# a digest (DOCKER-COMPOSE-001), and that only the web port is published (DOCKER-COMPOSE-006).
# The proxy-trust job of the ops workflow and scripts/check-ci-local.sh both run it.
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

export COMPOSE_DISABLE_ENV_FILE=1 COMPOSE_PROJECT_NAME=sports-gate-vm
export POSTGRES_USER=sports POSTGRES_PASSWORD=sports-gate-only POSTGRES_DB=sports
export API_KEY=test-api-key-0123456789ab SCHEDULE_ENABLED=false LLM_DEFAULT_API_KEY=
# Its own port and subnet, so it runs beside a local stack.
export WEB_PORT=15174 PROXY_SUBNET=10.213.77.64/28
# The images are built here and have no registry digest, so a second file puts their local tags in
# place of the digests. The first check below reads the real file.
no_digest=sha256:0000000000000000000000000000000000000000000000000000000000000000
export SPORTS_VERSION=gate SPORTS_API_DIGEST="$no_digest" SPORTS_WEB_DIGEST="$no_digest"

pinned_images="$(docker compose -f docker-compose.prod.yml config --images)"
echo "$pinned_images"
if echo "$pinned_images" | grep -v '@sha256:[0-9a-f]\{64\}$'; then
	echo "an image of docker-compose.prod.yml has no digest" >&2
	exit 1
fi

mkdir -p .cache
cat >.cache/prod-local-images.yml <<'YML'
services:
  migrate:
    image: ghcr.io/pirlruc/sports-scraper-api:gate
  api:
    image: ghcr.io/pirlruc/sports-scraper-api:gate
  worker:
    image: ghcr.io/pirlruc/sports-scraper-api:gate
  web:
    image: ghcr.io/pirlruc/sports-scraper-web:gate
YML

stack() {
	docker compose -f docker-compose.prod.yml -f .cache/prod-local-images.yml "$@"
}
trap 'stack down -v --remove-orphans >/dev/null 2>&1 || true' EXIT

docker build -q -t ghcr.io/pirlruc/sports-scraper-api:gate api
docker build -q -t ghcr.io/pirlruc/sports-scraper-web:gate web
docker compose -f docker-compose.prod.yml pull --quiet postgres
stack up --wait --pull never
curl -fsS "http://127.0.0.1:$WEB_PORT/api/v1/health"
echo
sh scripts/check-forwarded.sh "$(stack ps -q api)" "$(stack ps -q worker)"

published="$(stack ps --format '{{.Ports}}' | grep -oE '[0-9a-f.:]*->' || true)"
if [ "$published" != "127.0.0.1:$WEB_PORT->" ]; then
	echo "unexpected published ports: $published" >&2
	exit 1
fi
echo "check-proxy-trust passed"
