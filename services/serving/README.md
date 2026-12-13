# tarifhub Serving (L1 TarifCore)

Deterministic, **read-only** REST API over frozen Swiss ambulatory tariff records.
Python 3.12 + FastAPI + Pydantic v2. Every value returned is an unaltered, frozen,
versioned record read straight from the system of record: **no AI on the value path**.

## The inviolable rule

No AI computes or mutates a billing value at serve time. The only AI-adjacent seam is
semantic search, which uses an embedder to *rank* frozen rows by similarity; it never
computes, alters, or fabricates a value. No LLM client is importable anywhere in the
`tarifhub_serving` package; `tests/test_serving_boundary.py` enforces this with an AST
scan, and only `models` and `embeddings` are imported from the ingestion package.

## Endpoints

| Method & path | Description |
| --- | --- |
| `GET /health` | Liveness probe → `{"status":"ok"}` |
| `GET /api/v1/tariffs?system=&limit=&offset=` | Latest version of each frozen record, optional system filter, paginated, deterministically ordered |
| `GET /api/v1/tariffs/{system}/{code}` | Latest frozen record for a key; `404` if absent |
| `GET /api/v1/search?q=&limit=` | Semantic search. Postgres ranks via pgvector cosine (`<=>`); the offline SQLite mirror ranks via a deterministic in-process cosine over stored embeddings (same response shape, per ADR-017). A Postgres embedder dimension mismatch against `vector(1024)` fails closed with `501`, never a faked result |

OpenAPI/Swagger UI is served at `/docs`; the schema at `/openapi.json`.

## Config (env only)

- `TARIFHUB_DB_URL`: system of record. Default `sqlite:///./tarifhub_dev.db` (offline).
  Switch to a PostgreSQL 16 with pgvector that you run yourself with
  `postgresql://<user>:<password>@localhost:5432/<db>`, built from the `TARIFHUB_PG_USER`,
  `TARIFHUB_PG_PASSWORD` and `TARIFHUB_PG_DB` values exported in your shell. Loading the
  repository-root `.env` with `set -a; . ./.env; set +a` works only for a trusted file written
  in shell syntax (`NAME=value`, no spaces around `=`) and exports every variable in it;
  otherwise export the values explicitly. Then assemble the URL there without printing it:
  `export TARIFHUB_DB_URL="postgresql://${TARIFHUB_PG_USER:-tarifhub}:${TARIFHUB_PG_PASSWORD:?export it first}@localhost:5432/${TARIFHUB_PG_DB:-tarifhub}"`.
  The service bakes no URL: the shell that starts it sets it.

## Run locally

```bash
cd services/serving
uv sync --extra dev
./../../scripts/run_serving.sh        # uvicorn dev reload on :8000, Swagger at /docs
```

## Test (offline by default)

```bash
cd services/serving
uv run pytest -q          # SQLite mirror + stub embedder, no network, no containers
uv run ruff check .
```

The service starts natively only; its container image was removed on 13 Dec 2026 (ADR-009 addendum).
