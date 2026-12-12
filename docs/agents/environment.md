# Environment and command gotchas for agents

Read this before you configure a run, a Compose stack or a Postgres test leg. Both sections were moved unchanged from
AGENTS.md on 2026-12-07, so that they load only when needed. They give variable names and defaults, never values:
no agent reads or writes a `.env*` file. "Commands" in the text means the Commands section of AGENTS.md.

## Command gotchas

Each one has burned a session.

- After any `uv run --extra ai` step (e5 recording), re-sync with `uv sync --frozen --extra dev` before running the offline suite: a polluted venv masks the e5-to-stub fallback. In CI the service test environments stay dev-only. The service images (serving, ingestion, mcp, intelligence) install no ai extra (serving and ingestion add the e5 extra only when built with `WITH_E5=1`); the Change Analyst image (`deploy/analyst/Dockerfile`) installs the ingestion ai and trace extras. In CI only the separate `commentary-rag` job installs the ingestion ai, dev and trace extras, on its own runner. Keep the two apart locally as well: the pilot gets its own `UV_PROJECT_ENVIRONMENT` (Commands).
- Every `docker compose` command on `docker-compose.yml` or `deploy/docker-compose.yml` (overlays included, `up -d db`, `ps` and `logs` too) stops until `TARIFHUB_PG_PASSWORD` and `TARIFHUB_MINIO_ROOT_PASSWORD` are set, even for a service that uses neither: Compose interpolates every service, inactive profiles included. It reads them from the shell or from the `.env` next to the first `-f` file: the repository-root `.env` for the root file, but `deploy/.env` (not the root one) for the deploy file, so for the deploy file pass `--env-file .env` from the repository root or export them. A `TARIFHUB_DB_URL` in `.env` no longer reaches any container (each container URL is built from the `TARIFHUB_PG_*` parts), so the old `@localhost`-in-serving breakage is gone. Postgres applies the password only when it initialises an empty data volume: an existing volume keeps the password it was created with (`ALTER ROLE` or a fresh volume).
- Compose reads `.env` for itself but never exports those variables to your shell. A host-side recipe that builds a Postgres URL (`scripts/run_serving.sh` with a Postgres `TARIFHUB_DB_URL`, `scripts/init_db.sh`, a `TARIFHUB_PG_TEST_URL`) needs `TARIFHUB_PG_*` exported in that shell; a human can load the root `.env` with `set -a; . ./.env; set +a` (it exports every variable in the file; AI never reads `.env`). Guard the expansion with `${TARIFHUB_PG_PASSWORD:?}` so an unset password stops the recipe instead of producing a URL with an empty one.
- When capturing test counts or coverage for docs, re-derive from a fresh run with `uv run --no-sync pytest -q --junitxml=out.xml` and read the testsuite attributes: the piped `-q` summary line is swallowed in this repo's services. Never trust committed doc numbers.

## Environment

Env-only config. Core set below; the full per-service inventory with defaults is each service's `src/*/config.py` (BaseSettings) and `services/ingestion/README.md`.

- `TARIFHUB_DB_URL`: default `sqlite:///./tarifhub_dev.db` (CWD-relative). Postgres form `postgresql://<user>:<password>@localhost:5432/<db>` from the host, with the `TARIFHUB_PG_*` values below exported in that shell (see the host-recipe gotcha above). A host-side setting only: Compose builds every container's Postgres URL (`@db:5432`) from the parts itself and never passes this variable in (the batch's default is its own SQLite mirror; it targets Postgres only under the e5 overlay).
- `TARIFHUB_PG_USER`, `TARIFHUB_PG_PASSWORD`, `TARIFHUB_PG_DB`, `TARIFHUB_MINIO_ROOT_USER`, `TARIFHUB_MINIO_ROOT_PASSWORD`: the local Compose credentials, one set for both Compose files and the overlays (the `db` service, its healthcheck and every Postgres URL of a container; MinIO's root login). The two passwords are required by every Compose command on either file (no checked-in value or default; an unset one stops `docker compose` with a message; see the Compose gotcha above), the user and database names default to `tarifhub`. `TARIFHUB_PG_USER`, `TARIFHUB_PG_PASSWORD` and `TARIFHUB_PG_DB` go unescaped into connection URLs, so each may contain only `A-Z`, `a-z`, `0-9` and `_`; the `db` container refuses anything else before Postgres starts (exit 64, message in its log). `openssl rand -hex 16` gives a valid password. MinIO needs a root user of at least 3 characters and a password of at least 8. Every published port binds to `127.0.0.1` only (arc42 §7); that isolation from the network needs Docker Engine 28.0.0 or later (older engines let hosts on the same network segment reach ports published to localhost).
- `TARIFHUB_COMPOSE_SERVING_URL`, `TARIFHUB_COMPOSE_TARIFIQ_URL`: root `docker-compose.yml` only; the serving and TarifIQ URLs its app and intelligence containers use. Defaults are the in-project services (`http://serving:8000`, `http://intelligence:8070`); set `TARIFHUB_COMPOSE_SERVING_URL=http://host.docker.internal:8000` only to run the `apps` profile alone against a host-run serving (`scripts/run_serving.sh`). A host `SERVING_BASE_URL` never reaches those containers.
- `TARIFHUB_REVIEW_THRESHOLD`: default 0.85; confidence below it, or any validation failure, stamps `requires_review` on the record. The record still freezes and is stored (review is post-freeze); a console approve/correct decision then re-freezes an immutable successor version.
- `TARIFHUB_EMBEDDINGS`: `stub|e5`, default stub (16-dim, fits only the SQLite mirror); `e5` needs the ai extra and is required for Postgres pgvector writes. Read by ingestion AND serving search via the shared embedder.
- `TARIFHUB_PG_TEST_URL`: unset = the Postgres parity/integration test legs skip silently; set it to enable them, only ever to a disposable database (CI's service container; locally the tmpfs stack of `deploy/docker-compose.verify.yml`, commands in its header). Never point it at a development stack's `tarifhub-db`: the legs create and drop scratch databases on that server, and `services/ingestion/tests/test_audit_pg_roundtrip.py` writes into the database the URL names.
- `ANTHROPIC_API_KEY`: unset = `ai_map` returns the deterministic `map_raw` result (`mappers/tariff_mapper.py`); the offline tests rely on this fallback.
- `OTEL_EXPORTER_OTLP_ENDPOINT`: opt-in serving telemetry; unset = true no-op.
- `SERVING_BASE_URL`: L1 base URL for the console BFF (REQUIRED there, `apps/tarifguard/lib/api.ts` throws without it), MCP and TarifIQ (default `http://localhost:8000` for those two). TarifIQ also accepts `TARIFIQ_SERVING_BASE_URL`, which takes precedence.
- `INGEST_BASE_URL`: console review proxy target (ingestion review API); unset = the console serves a bundled demo queue and review decisions are NOT persisted.
- `TARIFIQ_OFFLINE`: default true (bundled frozen tables, hermetic tests); truthy values are 1/true/yes/on. Set `0` plus a reachable `SERVING_BASE_URL` to read live frozen records.

All `.env*` files at any depth (including `.env.example`) are read- and edit-denied in `.claude/settings.json`: `Read(...)` and `Edit(...)` rules, and Claude Code applies `Edit` rules to every file-writing tool (a `Write(...)` path rule would never match). The rule binds every harness: no AI reads or writes a `.env*` file. When a `.env*` change is needed, hand Erhan the exact command to run himself; when he asks, AI may stage and commit the result. For live runs load secrets with `uv run --env-file ../../.env ...` from the service dir; assert presence only, never print key material.

## Change Analyst variables

Names only, added with the Change Analyst on 2026-12-07. Default and meaning are where each name is read; the commands
are in `change-analyst.md`.

- API, store and provisioning (`tools/commentary_rag/analyst_api.py`, `analyst_store.py`, `analyst_provision.py`):
  `TARIFHUB_ANALYST_MANIFEST`, `TARIFHUB_ANALYST_START_MANIFEST`, `TARIFHUB_ANALYST_CACHE`, `TARIFHUB_ANALYST_RUNS`,
  `TARIFHUB_ANALYST_BOOKS`, `TARIFHUB_ANALYST_STORE_URL`, `TARIFHUB_ANALYST_PG_HOST`, `TARIFHUB_ANALYST_PG_USER`,
  `TARIFHUB_ANALYST_PG_DB`, `TARIFHUB_ANALYST_PG_PASSWORD_FILE`, `TARIFHUB_ANALYST_PROVIDER`,
  `TARIFHUB_ANALYST_LOCAL_MODEL`, `TARIFHUB_ANALYST_OLLAMA`, `TARIFHUB_ANALYST_NUM_CTX`, `TARIFHUB_ANALYST_LIMIT_USD`,
  `TARIFHUB_ANALYST_SCHEMA_HINT`, `TARIFHUB_ANALYST_PROVISION_RECORD`.
- Console (`apps/tarifguard/lib/analyst.ts`, `apps/tarifguard/app/api/analyst/[...path]/route.ts`): `ANALYST_BASE_URL`,
  `CONSOLE_ALLOWED_HOSTS`.
- Standalone Compose (`deploy/docker-compose.analyst.yml`): `ANALYST_OFFLINE`, `ANALYST_CONSOLE_PORT`,
  `ANALYST_PHOENIX_PORT`, `ANALYST_IMAGE_TAG`.
- Z4 run command (`tools/commentary_rag/z4/z4_run.py`, added 2026-12-08): `ANTHROPIC_API_KEY` (the generator),
  `OPENAI_API_KEY`, `GEMINI_API_KEY` and `TYPESAFE_API_KEY` (the judges, named per judge in
  `tools/commentary_rag/z4/judges.json`), optional `ANTHROPIC_WORKSPACE_ID`, and `OTEL_EXPORTER_OTLP_ENDPOINT` for
  traces. A missing key is named and nothing is sent.
- Tests only: `PLAYWRIGHT_MOCK_ANALYST_PORT` (`apps/tarifguard/playwright.config.ts`), the `ANALYST_E2E_*` names
  (`apps/tarifguard/playwright.analyst.config.ts` and `apps/tarifguard/e2e-live/`) and the `HOLDOUT_TEST_*` names
  (`tools/commentary_rag/conftest.py`).
