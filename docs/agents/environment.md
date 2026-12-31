# Environment and command gotchas for agents

Read this before you configure a run or a Postgres test leg. Both sections were moved from AGENTS.md on 2026-12-07,
so that they load only when needed. They give variable names and defaults, never values: no agent reads or writes a
`.env*` file. "Commands" in the text means the Commands section of AGENTS.md. Everything here starts natively.

## Command gotchas

Each one has burned a session.

- After any `uv run --extra ai` step (e5 recording), re-sync with `uv sync --frozen --extra dev` before running the offline suite: a polluted venv masks the e5-to-stub fallback. In CI the service test environments stay dev-only; only the separate `commentary-tests` job installs the ingestion ai, dev and trace extras, on its own runners. Keep the two apart locally as well: the pilot gets its own `UV_PROJECT_ENVIRONMENT` (Commands).
- A host-side recipe that builds a Postgres URL (`scripts/run_serving.sh` with a Postgres `TARIFHUB_DB_URL`, `scripts/init_db.sh`, a `TARIFHUB_PG_TEST_URL`) needs `TARIFHUB_PG_*` exported in that shell; a human can load the root `.env` with `set -a; . ./.env; set +a` (it exports every variable in the file; AI never reads `.env`). Guard the expansion with `${TARIFHUB_PG_PASSWORD:?}` so an unset password stops the recipe instead of producing a URL with an empty one.
- When capturing test counts or coverage for docs, re-derive from a fresh run with `uv run --no-sync pytest -q --junitxml=out.xml` and read the testsuite attributes: the piped `-q` summary line is swallowed in this repo's services. Never trust committed doc numbers.

## Environment

Env-only config. Core set below; the full per-service inventory with defaults is each service's `src/*/config.py` (BaseSettings) and `services/ingestion/README.md`.

- `TARIFHUB_DB_URL`: default `sqlite:///./tarifhub_dev.db` (CWD-relative). Postgres form `postgresql://<user>:<password>@localhost:5432/<db>` for a PostgreSQL with pgvector that you run yourself, with the `TARIFHUB_PG_*` values below exported in that shell (see the host-recipe gotcha above).
- `TARIFHUB_PG_USER`, `TARIFHUB_PG_PASSWORD`, `TARIFHUB_PG_DB`: the names `scripts/init_db.sh` and `scripts/run_serving.sh` read from your shell for a PostgreSQL you run yourself (`init_db.sh` lets libpq's own `PG*` names win; no password default, an unset one stops it before `psql`); the user and database names default to `tarifhub`. They go unescaped into connection URLs, so each may contain only `A-Z`, `a-z`, `0-9` and `_`; `openssl rand -hex 16` gives a valid password.
- `TARIFHUB_REVIEW_THRESHOLD`: default 0.85; confidence below it, or any validation failure, stamps `requires_review` on the record. The record still freezes and is stored (review is post-freeze); a console approve/correct decision then re-freezes an immutable successor version.
- `TARIFHUB_EMBEDDINGS`: `stub|e5`, default stub (16-dim, fits only the SQLite mirror); `e5` needs the ai extra and is required for Postgres pgvector writes. Read by ingestion AND serving search via the shared embedder.
- `TARIFHUB_PG_TEST_URL`: unset = the Postgres parity/integration test legs skip silently; set it to enable them, only ever to a disposable PostgreSQL server with the pgvector extension that you start yourself; CI supplies a service container (job `python-parity`). No local start is documented, and none was tested natively on a Mac. Never point it at a database you keep: the legs create and drop scratch databases on that server, and `services/ingestion/tests/test_audit_pg_roundtrip.py` writes into the database the URL names.
- `ANTHROPIC_API_KEY`: unset = `ai_map` returns the deterministic `map_raw` result (`mappers/tariff_mapper.py`); the offline tests rely on this fallback.
- `OTEL_EXPORTER_OTLP_ENDPOINT`: opt-in serving telemetry; unset = true no-op.
- `SERVING_BASE_URL`: L1 base URL for the console BFF (REQUIRED there, `apps/tarifguard/lib/api.ts` throws without it), MCP and TarifIQ (default `http://localhost:8000` for those two). TarifIQ also accepts `TARIFIQ_SERVING_BASE_URL`, which takes precedence.
- `INGEST_BASE_URL`: console review proxy target (ingestion review API); unset = the console serves a bundled demo queue and review decisions are NOT persisted.
- `TARIFIQ_OFFLINE`: default true (bundled frozen tables, hermetic tests); truthy values are 1/true/yes/on. Set `0` plus a reachable `SERVING_BASE_URL` to read live frozen records.

All `.env*` files at any depth (including `.env.example`) are read- and edit-denied in `.claude/settings.json` (on GitHub only): `Read(...)` and `Edit(...)` rules, and Claude Code applies `Edit` rules to every file-writing tool (a `Write(...)` path rule would never match). The rule binds every harness: no AI reads or writes a `.env*` file. When a `.env*` change is needed, hand Erhan the exact command to run himself; when he asks, AI may stage and commit the result. For live runs load secrets with `uv run --env-file ../../.env ...` from the service dir; assert presence only, never print key material.

## Change Analyst variables

Names only, added with the Change Analyst on 2026-12-07. Default and meaning are where each name is read; the commands
are in `change-analyst.md`.

- API, store and provisioning (`tools/commentary_rag/analyst_api.py`, `analyst_store.py`, `analyst_provision.py`):
  `TARIFHUB_ANALYST_MANIFEST`, `TARIFHUB_ANALYST_START_MANIFEST`, `TARIFHUB_ANALYST_CACHE`, `TARIFHUB_ANALYST_RUNS`,
  `TARIFHUB_ANALYST_BOOKS`, `TARIFHUB_ANALYST_STORE_URL`, `TARIFHUB_ANALYST_PROVIDER`, `TARIFHUB_ANALYST_LOCAL_MODEL`,
  `TARIFHUB_ANALYST_OLLAMA`, `TARIFHUB_ANALYST_NUM_CTX`, `TARIFHUB_ANALYST_LIMIT_USD`, `TARIFHUB_ANALYST_SCHEMA_HINT`,
  `TARIFHUB_ANALYST_PROVISION_RECORD`.
- The local agent's own settings, added on 2026-12-13 (`_provider()` in `analyst_api.py`; unset, the values of the default model hold, since
  2026-12-24 `AGENT_DEFAULT_MODEL` and `_OWN_DEFAULTS` in `local_provider.py`): `TARIFHUB_ANALYST_AGENT_MODEL`, `TARIFHUB_ANALYST_THINK`, `TARIFHUB_ANALYST_MAX_OUTPUT`,
  `TARIFHUB_ANALYST_TEMPERATURE`, `TARIFHUB_ANALYST_SEED`.
- The reader of the import (`tools/commentary_rag/import_reader.py`, added 2026-12-29): `TARIFHUB_ANALYST_IMPORT_READER` (`local` or
  `reviewed`; unset, `decision` in `import_reader.json`, which is `local`; any other value fails the import before it reads). With `reviewed`
  Claude reads only where the API runs the Claude route, with `ANTHROPIC_API_KEY`, and `TARIFHUB_ANALYST_LIMIT_USD` is then the guard of each
  import by itself. The commentary test suite deletes the variable. The measurement
  (`docs/evidence/2026-12-29-reviewed-reader/measure.py`) reads `TARIFHUB_ANTHROPIC_KEY`.
- Console (`apps/tarifguard/lib/analyst.ts`, `apps/tarifguard/app/api/analyst/[...path]/route.ts`): `ANALYST_BASE_URL`,
  `CONSOLE_ALLOWED_HOSTS`.
- The evidence answer (`_evidence_approvals()` in `analyst_api.py`, added 2026-12-20): `TARIFHUB_EVIDENCE_APPROVALS`, one
  approvals file read in place of both files in effect; unset, the API reads both, `docs/evidence/2026-12-20-evidence-answer/approvals.json` and
  `docs/evidence/2026-12-25-second-round-fixes/approvals.json`.
- The source check of the agent's answer (`tools/commentary_rag/claim_verifier.py`, added 2026-12-14, #176):
  `TARIFHUB_ANALYST_VERIFIER` (`auto` when unset: the default judges whose key is set; `off`; or a comma
  list of judge names from `claim_verifier.json`), and the judges' keys `OPENAI_API_KEY` (luna, astra) and
  `TYPESAFE_API_KEY` (jev). Without a key the check is off, only code-confirmed facts are shown, and the console says so. The commentary test suite deletes
  all three and `GEMINI_API_KEY` in `tools/commentary_rag/conftest.py`, so a key in the shell never reaches a test.
- Z4 run command (`tools/commentary_rag/z4/z4_run.py`, added 2026-12-08): `ANTHROPIC_API_KEY` (the generator),
  `OPENAI_API_KEY`, `GEMINI_API_KEY` and `TYPESAFE_API_KEY` (the judges, named per judge in
  `tools/commentary_rag/z4/judges.json`), optional `ANTHROPIC_WORKSPACE_ID`, and `OTEL_EXPORTER_OTLP_ENDPOINT` for
  traces. A missing key is named and nothing is sent.
- The second check of the agent's answer (`tools/commentary_rag/second_check.py`, added 2026-12-17, #184):
  `TARIFHUB_ANALYST_SECOND_CHECK` (`enforced`, `shadow` or `baseline`; unset, the route's mode in `second_check.json`, which is
  `enforced` for both routes; any other value refuses the run), and the key `OPENAI_API_KEY`. Without the key the check stays in
  force and only code-confirmed facts are shown. The commentary test suite deletes the variable too.
- The third check of the agent's answer, on the position asked about (`tools/commentary_rag/position_check.py`, added 2026-12-29):
  `TARIFHUB_ANALYST_POSITION_CHECK` (`enforced`, `shadow` or `baseline`; unset, the route's mode in `position_check.json`, which is
  `baseline` for both routes, so it is off; any other value refuses the run), and the key `OPENAI_API_KEY`. The commentary test suite deletes the
  variable too.
- Second judge, the measurement (`tools/commentary_rag/judge_runs.py`, `judge_v0.py`, added 2026-12-16): `OPENAI_API_KEY` and
  `GEMINI_API_KEY`, named in `tools/commentary_rag/judge_v2.json`. The product never calls the Google variants.
- Tests only: `PLAYWRIGHT_MOCK_ANALYST_PORT` (`apps/tarifguard/playwright.config.ts`), the `ANALYST_E2E_*` names
  (`apps/tarifguard/playwright.analyst.config.ts` and `apps/tarifguard/e2e-live/`) and the `HOLDOUT_TEST_*` names
  (`tools/commentary_rag/conftest.py`).
