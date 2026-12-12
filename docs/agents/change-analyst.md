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

Native, from a fresh clone: run the steps in this order, the first three in one terminal from the repository root. The
times were measured on two fresh clones on 2026-12-12 (macOS, Apple silicon, uv and npm caches warm, a fast connection).

```bash
# 1. Both databases as SQLite files: the tariff records and the store (comparisons, briefs, import jobs, passage index).
export TARIFHUB_DB_URL="sqlite:///${TMPDIR:-/tmp}/tarifhub-al.db"
export TARIFHUB_ANALYST_STORE_URL="sqlite:///${TMPDIR:-/tmp}/tarifhub-analyst-store.db"

# 2. Once: the originals the manifest pins, the pinned e5 revision and the January edition (no key, no AI step).
env -u ANTHROPIC_API_KEY UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" \
  uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace \
  python tools/commentary_rag/analyst_provision.py --start-manifest data/manifests/bag-al-start.json \
  --record "${TMPDIR:-/tmp}/tarifhub-provision.json"

# 3. The API on both databases, in the foreground:
HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" \
  uv run --project services/ingestion --frozen --offline --extra ai --extra dev --extra trace \
  uvicorn analyst_api:app --app-dir tools/commentary_rag --host 127.0.0.1 --port 8090

# 4. A second terminal, from the repository root: the console, then http://127.0.0.1:3000/change-analyst
(cd apps/tarifguard && npm ci && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev)
```

- Step 2 is the provisioning of the standalone installation, run natively: it downloads exactly the documents
  `data/manifests/bag-al.json` pins (https on bag.admin.ch, no redirect, each kept only with its SHA-256) into
  `data/raw/`, which Git ignores; an edition the frozen holdout locks is neither fetched nor opened. It then fetches the
  pinned e5 revision into the Hugging Face cache (`HF_HOME`) and imports the January edition. Measured: 27 to 28 s,
  8 originals (24 MB) and 9 e5 files (2.1 GB). A second run downloads nothing.
- Step 3 is up in 2 to 6 s. Without `TARIFHUB_ANALYST_STORE_URL` the API answers 503 "Speicher nicht eingerichtet" and the
  page shows that text in its import panel.
- Step 4: `npm ci` took 31 to 72 s (506 packages, 511 MB), the console then answered in 3 to 8 s. The page lists both editions and offers
  "Fassung 1. Juli 2026 importieren". The import job reads the originals of step 2 and downloads nothing. Its section
  reading needs a local Ollama at `TARIFHUB_ANALYST_OLLAMA` (default `http://127.0.0.1:11434`) with the model
  `qwen3:4b-instruct-2507-q4_K_M` (pulled once with `ollama pull`, 2.5 GB). The steps before it (records, comparison,
  index, briefs) took 35 s; the first import after a start waits about 30 s more while the API loads e5.

The standalone installation and the live browser test:

```bash
# The standalone installation, then http://127.0.0.1:3300/change-analyst:
docker compose -f deploy/docker-compose.analyst.yml up --build -d

# The live browser test against a running console:
(cd apps/tarifguard && ANALYST_E2E_URL=http://127.0.0.1:3000 npx playwright test -c playwright.analyst.config.ts)
```

- The standalone installation needs no key and no file from a home directory. Its first start downloads the public
  originals and the e5 revision that the manifest pins; a later start needs no network (`ANALYST_OFFLINE=1`).
- A second installation beside the first sets `ANALYST_IMAGE_TAG=<name>` beside `-p <name>`, so its build does not
  retag the images the first one runs (default tag `local`), and moves its ports:
  `ANALYST_IMAGE_TAG=<name> ANALYST_CONSOLE_PORT=3310 ANALYST_PHOENIX_PORT=6016 docker compose -p <name> -f deploy/docker-compose.analyst.yml up --build -d`.
- The Z6 notebook runs in place: `cd notebooks/z6-change-analyst`, then
  `uv run --no-project --with nbclient --with nbformat --with ipykernel python ausfuehren.py`.
