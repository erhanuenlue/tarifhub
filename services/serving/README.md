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
  Switch to Postgres with `postgresql://<user>:<password>@localhost:5432/<db>`, the
  `TARIFHUB_PG_USER`, `TARIFHUB_PG_PASSWORD` and `TARIFHUB_PG_DB` values the Compose stack
  uses (see the header of `docker-compose.yml`; its Postgres listens on `127.0.0.1:5432`).
  The image bakes no URL: Compose and Helm always set it.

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

## Container

```bash
# Build from the repo root (the image vendors the sibling ingestion package).
docker build -f services/serving/Dockerfile -t tarifhub-serving .
# Loopback-only publish; on Docker Desktop host.docker.internal reaches the Compose db that is
# published on 127.0.0.1:5432. The URL takes the same TARIFHUB_PG_* values as the stack.
docker run -p 127.0.0.1:8000:8000 \
  -e TARIFHUB_DB_URL="postgresql://${TARIFHUB_PG_USER:-tarifhub}:${TARIFHUB_PG_PASSWORD}@host.docker.internal:5432/${TARIFHUB_PG_DB:-tarifhub}" \
  tarifhub-serving
```
