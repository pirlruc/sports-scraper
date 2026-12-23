#!/bin/sh
# Shared by backup.sh, restore.sh, and check-backup.sh. Source it; it runs nothing.
# The tools run inside the postgres container and use its local socket, which trusts the superuser
# of the container. The user and database names are read from the container, and the password is
# never read or passed, so no credential is in an argument or in a URL (INFRA-DR-009).

# The stack comes from the usual Compose variables. The default is the machine of the README.
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
export COMPOSE_FILE

compose() {
	docker compose "$@"
}

# A variable of the postgres container, such as POSTGRES_USER.
container_var() {
	compose exec -T postgres printenv "$1" </dev/null
}

# Run a tool of the postgres container as its superuser, on the database named by $1.
# The rest of the arguments go to the tool. Standard input goes to the tool.
in_postgres() {
	# The names carry a prefix because a POSIX function shares the variables of its caller.
	pg_tool="$1"
	pg_database="$2"
	shift 2
	compose exec -T postgres "$pg_tool" -U "$(container_var POSTGRES_USER)" -d "$pg_database" "$@"
}

# Run SQL from standard input: unaligned, no headers, and stop at the first error.
sql() {
	in_postgres psql "$1" -v ON_ERROR_STOP=1 -At -q
}

# The restore waits until the database accepts connections (INFRA-DR-008).
wait_ready() {
	pg_tries=0
	until in_postgres pg_isready postgres -q >/dev/null 2>&1; do
		pg_tries=$((pg_tries + 1))
		if [ "$pg_tries" -ge 60 ]; then
			echo "error: postgres is not ready after 120 seconds" >&2
			return 1
		fi
		sleep 2
	done
}

# One line per table, "schema.table<TAB>rows", for the database named by $1.
table_counts() {
	sql "$1" <<'SQL'
SELECT format('%I.%I', n.nspname, c.relname) || E'\t' ||
       (xpath('/row/c/text()', query_to_xml(format('SELECT count(*) AS c FROM %I.%I', n.nspname, c.relname), false, true, '')))[1]::text
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'p')
  AND NOT c.relispartition
  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
  AND n.nspname NOT LIKE 'pg\_toast%'
ORDER BY 1;
SQL
}

# Triggers that a user wrote, one line per table and trigger name, for the database named by $1.
trigger_list() {
	sql "$1" <<'SQL'
SELECT format('%I.%I', n.nspname, c.relname) || E'\t' || t.tgname
FROM pg_trigger t
JOIN pg_class c ON c.oid = t.tgrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE NOT t.tgisinternal
ORDER BY 1;
SQL
}
