#!/usr/bin/env bash
#
# Run the tarifhub serving service (FastAPI) in dev mode with live reload on :8000.
# Offline by default (SQLite). For Postgres+pgvector (enables semantic search), with the
# credential variables set as in the docker-compose.yml header (both passwords required):
#   docker compose up -d db
#   export TARIFHUB_DB_URL="postgresql://${TARIFHUB_PG_USER:-tarifhub}:${TARIFHUB_PG_PASSWORD}@localhost:5432/${TARIFHUB_PG_DB:-tarifhub}"
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/services/serving"

uv sync --extra dev

echo "Starting FastAPI dev server on http://localhost:8000 (Swagger UI at /docs)"
exec uv run uvicorn tarifhub_serving.main:app --host 0.0.0.0 --port 8000 --reload "$@"
