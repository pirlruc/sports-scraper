#!/bin/sh
# APP-HTTP-007: a forwarded client address counts only from the proxy network. The observable is
# the refusal limit of the operator routes (guard.py): a client that sends 10 wrong keys in a
# minute gets 429, and the limit counts per client address. A forged X-Forwarded-For that the API
# believed would give every request its own address and so never reach 429.
#
# Usage: check-forwarded.sh API_CONTAINER WORKER_CONTAINER
# The stack must be up. Each probe sends 11 wrong keys with GET /api/v1/admin/jobs.
set -eu

API="${1:?container of the api service}"
WORKER="${2:?container of the worker service}"

# argv: URL, then "distinct" (a new forged address per request) or the one forged address to send.
PROBE='
import sys, urllib.request, urllib.error
url, forged = sys.argv[1], sys.argv[2]
codes = []
for number in range(11):
    request = urllib.request.Request(url, headers={"X-API-Key": "wrong-key-for-probe"})
    request.add_header("X-Forwarded-For", f"198.51.100.{number + 1}" if forged == "distinct" else forged)
    try:
        urllib.request.urlopen(request, timeout=10)
        codes.append(200)
    except urllib.error.HTTPError as error:
        codes.append(error.code)
print(*codes)
'

IMAGE="$(docker inspect -f '{{.Config.Image}}' "$API")"
NETWORK="$(docker inspect -f '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}}{{"\n"}}{{end}}' "$API" | grep '_proxy$')"
JOBS_PATH=/api/v1/admin/jobs
EXPECT_LIMITED="401 401 401 401 401 401 401 401 401 401 429"

check() {
	label="$1"
	got="$2"
	if [ "$got" != "$EXPECT_LIMITED" ]; then
		echo "FAIL $label: expected '$EXPECT_LIMITED', got '$got'" >&2
		exit 1
	fi
	echo "ok   $label: $got"
}

echo "==> forged X-Forwarded-For from the worker, which is not a proxy (APP-HTTP-007)"
# A new forged address per request. The API must count them all against the address of the worker.
check "worker direct, forged header ignored" \
	"$(docker exec "$WORKER" python -c "$PROBE" "http://api:8000$JOBS_PATH" distinct)"

echo "==> forged X-Forwarded-For through the web proxy"
# nginx replaces the header with the address that connected to it, so the forged values never reach
# the API. All 11 requests share the address of the client. The client is a throwaway container, so
# the count that this probe uses up is not the one of the host, which the browser tests share.
check "through web, forged header replaced by nginx" \
	"$(docker run --rm --network "$NETWORK" --entrypoint python "$IMAGE" -c "$PROBE" "http://web:8080$JOBS_PATH" distinct)"

echo "==> a host of the proxy network is believed"
# A throwaway container on the proxy network stands for a listed proxy. It sends one address, then
# a second one that has sent nothing. The first is limited and the second is not: the API counts
# the forwarded address and not the address of the proxy.
first="203.0.113.$(($(date +%s) % 100 + 100))"
second="203.0.113.$(($(date +%s) % 100 + 1))"
check "listed proxy, forwarded address counted" \
	"$(docker run --rm --network "$NETWORK" --entrypoint python "$IMAGE" -c "$PROBE" "http://api:8000$JOBS_PATH" "$first")"
other="$(docker run --rm --network "$NETWORK" --entrypoint python "$IMAGE" -c "
import urllib.request, urllib.error
request = urllib.request.Request('http://api:8000$JOBS_PATH', headers={'X-API-Key': 'wrong-key-for-probe', 'X-Forwarded-For': '$second'})
try:
    urllib.request.urlopen(request, timeout=10)
    print(200)
except urllib.error.HTTPError as error:
    print(error.code)
")"
if [ "$other" != "401" ]; then
	echo "FAIL listed proxy, another forwarded address: expected 401, got '$other'" >&2
	exit 1
fi
echo "ok   listed proxy, another forwarded address has its own count: $other"
echo "check-forwarded passed"
