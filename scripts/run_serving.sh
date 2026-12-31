#!/usr/bin/env bash
#
# Run the tarifhub serving service (FastAPI) in dev mode with live reload on :8000.
# Offline by default (SQLite). For Postgres+pgvector (enables semantic search), on a PostgreSQL
# you run yourself: export the TARIFHUB_PG_* credential variables in this shell first (or load
# the repository-root .env with `set -a; . ./.env; set +a`, which exports every variable in it);
# nothing here prints them.
#   export TARIFHUB_DB_URL="postgresql://${TARIFHUB_PG_USER:-tarifhub}:${TARIFHUB_PG_PASSWORD:?export it first}@localhost:5432/${TARIFHUB_PG_DB:-tarifhub}"
#   scripts/run_serving.sh
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/services/serving"

uv sync --extra dev

echo "Starting FastAPI dev server on http://localhost:8000 (Swagger UI at /docs)"
exec uv run uvicorn tarifhub_serving.main:app --host 127.0.0.1 --port 8000 --reload "$@"
