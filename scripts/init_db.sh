#!/usr/bin/env bash
#
# Apply the tarifhub migrations (db/migrations/*.sql, in filename order) to a
# running PostgreSQL (pgvector). db/schema.sql is the consolidated snapshot of
# the same chain and is NOT applied by this script.
# Start the DB first, with the credential variables set as in the docker-compose.yml header:
#   docker compose up -d db
# This script reads TARIFHUB_PG_* (or libpq's PG* names) from the shell, and Compose never
# exports what it reads from .env to the shell: export them in this shell first (or load the
# repository-root .env with `set -a; . ./.env; set +a`, which exports every variable in it).
# Nothing here prints them; without a password the script stops before calling psql.
#
set -euo pipefail

PGHOST="${PGHOST:-localhost}"
PGPORT="${PGPORT:-5432}"
# The Compose stack's variables; libpq's own PG* names still win when set. No password default.
PGUSER="${PGUSER:-${TARIFHUB_PG_USER:-tarifhub}}"
PGDATABASE="${PGDATABASE:-${TARIFHUB_PG_DB:-tarifhub}}"
export PGPASSWORD="${PGPASSWORD:-${TARIFHUB_PG_PASSWORD:?set TARIFHUB_PG_PASSWORD (or PGPASSWORD), as for docker-compose.yml}}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Applying migrations to ${PGUSER}@${PGHOST}:${PGPORT}/${PGDATABASE}"
for migration in "$ROOT"/db/migrations/*.sql; do
  echo "  -> $(basename "$migration")"
  psql -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d "$PGDATABASE" -v ON_ERROR_STOP=1 -f "$migration"
done
echo "Schema is up to date."
