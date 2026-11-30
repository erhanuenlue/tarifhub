#!/usr/bin/env bash
#
# Run the tarifhub serving service (FastAPI) in dev mode with live reload on :8000.
# Offline by default (SQLite). For Postgres+pgvector (enables semantic search): Compose reads
# the credential variables of the docker-compose.yml header from .env but never exports them
# to your shell, so export them in this shell first (or load the repository-root .env with
# `set -a; . ./.env; set +a`, which exports every variable in it); nothing here prints them.
#   docker compose up -d db
#   export TARIFHUB_DB_URL="postgresql://${TARIFHUB_PG_USER:-tarifhub}:${TARIFHUB_PG_PASSWORD:?export it first}@localhost:5432/${TARIFHUB_PG_DB:-tarifhub}"
#   scripts/run_serving.sh
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/services/serving"

uv sync --extra dev

echo "Starting FastAPI dev server on http://localhost:8000 (Swagger UI at /docs)"
exec uv run uvicorn tarifhub_serving.main:app --host 0.0.0.0 --port 8000 --reload "$@"
