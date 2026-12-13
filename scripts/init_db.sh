#!/usr/bin/env bash
#
# Apply the tarifhub migrations (db/migrations/*.sql, in filename order) to a
# running PostgreSQL (pgvector). db/schema.sql is the consolidated snapshot of
# the same chain and is NOT applied by this script.
# Start a PostgreSQL 16 with pgvector that you run yourself first (no local start is documented).
# This script reads TARIFHUB_PG_* (or libpq's PG* names) from the shell: export them in this
# shell first (or load the repository-root .env with `set -a; . ./.env; set +a`, which exports
# every variable in it).
# Nothing here prints them; without a password the script stops before calling psql.
#
set -euo pipefail

PGHOST="${PGHOST:-localhost}"
PGPORT="${PGPORT:-5432}"
# The repository's variable names; libpq's own PG* names still win when set. No password default.
PGUSER="${PGUSER:-${TARIFHUB_PG_USER:-tarifhub}}"
PGDATABASE="${PGDATABASE:-${TARIFHUB_PG_DB:-tarifhub}}"
export PGPASSWORD="${PGPASSWORD:-${TARIFHUB_PG_PASSWORD:?set TARIFHUB_PG_PASSWORD (or PGPASSWORD) for your PostgreSQL}}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Applying migrations to ${PGUSER}@${PGHOST}:${PGPORT}/${PGDATABASE}"
for migration in "$ROOT"/db/migrations/*.sql; do
  echo "  -> $(basename "$migration")"
  psql -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d "$PGDATABASE" -v ON_ERROR_STOP=1 -f "$migration"
done
echo "Schema is up to date."
