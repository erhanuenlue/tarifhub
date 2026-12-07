# Change Analyst: commands for agents

Read this before you test or start the Change Analyst: `tools/commentary_rag/`, the console page `/change-analyst` and
`deploy/docker-compose.analyst.yml`. It holds only the commands that cannot be guessed. The full reference is
`tools/commentary_rag/README.md`; the decisions are ADR-029 (change brief), ADR-030 (API), ADR-033 (local models) and
ADR-035 (edition import). Variable names are in `environment.md`.

## Test and lint

Run both from the repository root.

```bash
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai --extra dev --extra trace python -m pytest tools/commentary_rag -q
uvx ruff check --config services/ingestion/pyproject.toml tools/commentary_rag
```

- The suite needs `--extra trace` beside `--extra ai` and `--extra dev` (Commands in AGENTS.md names all three):
  `test_analyst_api.py` imports OpenTelemetry, which only that extra installs.
- The run stops before the first test when the `anthropic` client, `pytest-socket` or poppler's `pdftotext` is missing.
  Each test runs with Python sockets blocked (Unix sockets excepted).
- CI (job `commentary-rag`) fails on any skipped test and on any `test_*.py` under `tools/commentary_rag` that ran no
  test. Check the same locally with `-rs --junitxml=<file>` and read the suite attributes.

## Start

```bash
# Once: the two dated editions in a scratch SQLite database (no key, so the import's AI step cannot run).
export TARIFHUB_DB_URL="sqlite:///${TMPDIR:-/tmp}/tarifhub-al.db"
env -u ANTHROPIC_API_KEY UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" \
  uv run --project services/ingestion --frozen --offline --extra ai --extra dev \
  python -m tarifhub_ingest.cli --manifest data/manifests/bag-al.json

# The API, native, on that database:
HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" \
  uv run --project services/ingestion --frozen --offline --extra ai --extra dev --extra trace \
  uvicorn analyst_api:app --app-dir tools/commentary_rag --host 127.0.0.1 --port 8090

# The console, pointed at it, then http://127.0.0.1:3000/change-analyst:
cd apps/tarifguard && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev

# The standalone installation, then http://127.0.0.1:3300/change-analyst:
docker compose -f deploy/docker-compose.analyst.yml up --build -d

# The live browser test against a running console:
cd apps/tarifguard && ANALYST_E2E_URL=http://127.0.0.1:3000 npx playwright test -c playwright.analyst.config.ts
```

- The standalone installation needs no key and no file from a home directory. Its first start downloads the public
  originals and the e5 revision that the manifest pins; a later start needs no network (`ANALYST_OFFLINE=1`).
- A second installation beside the first: `-p <name>` with `ANALYST_CONSOLE_PORT` and `ANALYST_PHOENIX_PORT`.
- The Z6 notebook runs in place: `cd notebooks/z6-change-analyst`, then
  `uv run --no-project --with nbclient --with nbformat --with ipykernel python ausfuehren.py`.
