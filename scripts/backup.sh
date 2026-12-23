#!/bin/sh
# Back up every store of the stack (INFRA-DR-008). Usage: sh scripts/backup.sh [directory]
#
# The catalog is the one store. It is a logical dump of the database in the custom format, taken
# from the running postgres container, not a copy of the volume of a running database
# (INFRA-DR-005). The file is written whole or not at all. Copy it off the machine afterwards.
# COMPOSE_FILE and COMPOSE_PROJECT_NAME pick the stack. The default file is docker-compose.prod.yml.
#
# STORES are the named volumes of the Compose files that this script backs up. EXCLUDED are the
# ones it leaves out on purpose: sports_cache holds fetched pages that the worker downloads again,
# and the heartbeat file of the worker. Losing it costs polite crawl time, not data. The
# check-backup.sh check compares these two lists with restore.sh and with the Compose volumes.
set -eu

STORES="sports_pg"
EXCLUDED="sports_cache"

. "$(dirname "$0")/backup-lib.sh"

directory="${1:-backups}"
mkdir -p "$directory"
# The dump holds the whole catalog, so only the owner reads it.
umask 077

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="$directory/sports-$stamp.dump"
partial="$target.partial"
trap 'rm -f "$partial"' EXIT

wait_ready
in_postgres pg_dump "$(container_var POSTGRES_DB)" -Fc >"$partial"
# A dump that pg_restore cannot list is not a backup.
compose exec -T postgres pg_restore --list <"$partial" >/dev/null
mv "$partial" "$target"
echo "backed up ($STORES) to $target ($(wc -c <"$target") bytes); not backed up: $EXCLUDED"
