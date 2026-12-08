# TarifHub

## AI declaration (KI-Deklaration)

Author: Erhan Ünlü. This repository was written with AI coding agents, and AI models are part of what it builds. No part of the code, the tests or the documentation is exempt from this declaration. The author set the goals and constraints, took the decisions recorded in `docs/adr/` and is responsible for the result. Where AI output was accepted, corrected or rejected is recorded, for the earlier course, in `LEARNINGS.md` and `docs/method/ai-tools.md`, and for this project in the pull requests (`docs/agents/cas-ai-engineering.md` lists them) and the evidence files under `docs/evidence/`.

**AI tools used to build it**

| Tool | Used for | Parts affected |
|---|---|---|
| Claude Code (Anthropic): Claude Fable 5 and Claude Opus 4.8 up to the baseline commit, Claude Opus 5.5 and Claude Fable 5 after it (the `Co-Authored-By` trailers in `git log`) | planning, writing and refactoring code, tests and documentation; running the checks | the whole repository |
| OpenAI Codex CLI (gpt-5.5, then gpt-5.6-sol from 15 July 2026, ADR-020; the current seat is in `.claude/agents/codex-reviewer.md`) | independent read-only review of diffs and documents; in the earlier course also the curation of the journal | review findings on pull requests, `vault/daily/` |
| Eraser MCP and the `diagram-design` Claude plugin | drawing diagrams | the diagrams under `docs/` |
| Context7 | current library and API documentation | no file of its own |

This list is drawn from `docs/method/ai-tools.md` (the earlier course), ADR-020, `docs/agents/dev-tooling.md` and the commit trailers.

**AI inside the product**

- `services/ingestion`, before a record is frozen (`ai_map`): Claude (`claude-opus-4-8` by default) fills non-billing fields through schema-constrained output. Without `ANTHROPIC_API_KEY` a deterministic mapping runs instead, which is what every test and the quick start below use.
- Search: the multilingual-e5-large embedding model ranks frozen records and commentary passages. Offline runs use a deterministic stub embedder.
- `tools/commentary_rag` (the Change Analyst): `claude-opus-5-5` writes cited answers from retrieved BAG commentary passages, alone or inside the bounded evidence-seeking agent (ADR-025, ADR-026). A local Qwen3-4B-Instruct-2507 model reads the BAG commentary section by section during an import, through Ollama by default (ADR-035), and a 4-bit MLX build of it at a pinned revision is the base of the change-extractor experiment (ADR-033, ADR-034); the three ADRs are Proposed. What the model writes is shown as AI-generated and never reaches a tariff value. An OCR model, OCRia-nano-1, is an opt-in diagnostic outside the pipeline (`docs/agents/dev-tooling.md`).
- No AI computes or mutates a billing value at serve time (the rule below).

**Third-party code**

- Libraries are installed from the lockfiles (`services/*/uv.lock`, `apps/*/package-lock.json`) and are not copied into the repository.
- Copied into the repository: the agent skills under `.claude/skills/` (from [mattpocock/skills](https://github.com/mattpocock/skills), MIT, commit `bbadaa6`; `new-source` and `tarifhub-evals` are this project's own), reveal.js with two font files under `docs/presentation/` and `docs/pitch/` (their licences lie beside them), and the chat template of the Qwen3 MLX build named above (`tools/commentary_rag/templates/`, pinned by SHA-256, ADR-033; `tools/commentary_rag/change_extractor.py` records the source model as Apache-2.0, and no licence file lies beside the template).
- No other third-party source code is known to be copied into the repository.

## Two courses, one repository

| | Earlier course: FFHS CAS AI-Assisted Software Engineering | This project: FFHS CAS AI Engineering |
|---|---|---|
| State | submitted 3 July 2026, baseline commit `530f850` | the commits on `main` after the baseline |
| What it produced | the platform: ingestion with pre-freeze AI mapping, frozen and versioned records, the serving API (REST, FHIR R4), semantic search, the MCP tools, TarifIQ and the TarifGuard console (ADR-001 to ADR-019) | the Change Analyst: dated multi-edition import of the Analysenliste (ADR-021), deterministic edition comparison (ADR-023, ADR-024), retrieval and cited answers over the BAG commentaries (ADR-025), the bounded evidence-seeking agent and its evaluation (ADR-026 to ADR-028), the change brief, its API, the console page and a standalone installation (ADR-029 to ADR-035) |
| Where it lives | `services/`, `apps/tarifguard/`, `db/`, `deploy/` | `tools/commentary_rag/`, `data/manifests/`, `notebooks/z6-change-analyst/`, the console's `/change-analyst` page, `deploy/docker-compose.analyst.yml`, and additions in `services/ingestion` and `services/serving` |

`git diff --stat 530f850..main` lists what this project changed. The full account, with pull requests and evidence, is in [`docs/agents/cas-ai-engineering.md`](docs/agents/cas-ai-engineering.md).

---

<div align="center">

<img src="docs/brand/assets/logo-primary.svg" alt="tarifhub" height="84">

**One trustworthy machine interface to Swiss ambulatory tariff data: AI‑assisted above a deterministic freeze line, immutable and versioned below it.**

[![CI](https://github.com/erhanuenlue/tarifhub/actions/workflows/ci.yml/badge.svg)](https://github.com/erhanuenlue/tarifhub/actions/workflows/ci.yml)
[![Docs](https://github.com/erhanuenlue/tarifhub/actions/workflows/docs.yml/badge.svg)](https://erhanuenlue.github.io/tarifhub/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.12_to_3.14-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-Pydantic_v2-009688.svg)
![Postgres](https://img.shields.io/badge/PostgreSQL_16-pgvector-336791.svg)

[Documentation](https://erhanuenlue.github.io/tarifhub/) · [Architecture (arc42)](https://erhanuenlue.github.io/tarifhub/arc42/01-introduction-goals/) · [How it was built](aise-harness/) · [Landing page](https://tarifhub-landing.vercel.app/) · [Survey](https://tarifhub-survey.vercel.app/) · [Pitch deck](https://erhanuenlue.github.io/tarifhub/pitch/)

</div>

---

tarifhub's commercial vision is one trustworthy machine interface to the full breadth of Switzerland's fragmented ambulatory tariff data. The submitted CAS/MVP harmonises two BAG sources, the EAL (Analysenliste) XLSX and the ePL/SL (Spezialitätenliste) FHIR R5 feed, **once**, with AI assistance, into a canonical, versioned, deterministic record, then serves it through a read‑only API, FHIR R4, and MCP tools for AI agents. TARMED and TARDOC remain out of scope for the submitted MVP. That platform was the capstone project of the **FFHS CAS AI-Assisted Software Engineering** (submitted 3 July 2026). The project of the **FFHS CAS AI Engineering** builds the **Change Analyst** on top of it: it compares two dated editions of the Analysenliste deterministically, joins each change with the verified BAG sources that document it (the change brief, built without a model), and lets a bounded agent answer questions with citations. Generated text never computes or replaces a tariff value. Both are the seed of a commercial platform, on a single codebase.

## The one inviolable rule

> **No AI ever computes or mutates a billing value at serve time.**

AI runs only *pre‑freeze* (filling non‑billing fields with schema‑constrained structured output) and in explain/search seams that never alter a value. Frozen records are immutable: a SHA‑256 `record_hash` over sorted canonical content, every update is a new version, and the audit log is append‑only. A **determinism boundary test** (no LLM client is even *importable* on the value path) keeps CI honest.

## Architecture

The platform's layers, decoupled by the freeze line, and the Change Analyst beside them:

| Layer | What it does | Where |
|---|---|---|
| **L0 · Ingestion** | AI‑assisted harmonisation: load, parse, map, validate, score, flag, **freeze** | `services/ingestion/` |
| **L1 · Serving** (TarifCore) | Deterministic read API: REST + FHIR R4, point‑in‑time + diff, semantic search | `services/serving/` |
| **L1 · MCP** (TarifMCP) | Read‑only tools (`search_tariffs`, `get_tariff`, `explain_record`) for AI agents | `services/mcp/` |
| **L2 · Intelligence** (TarifIQ) | Deterministic rule checks over frozen records, offline from bundled tables, no LLM | `services/intelligence/` |
| **L3 · Console** (TarifGuard) | Master-detail search, frozen-record detail, human review form, labelled AI explain panel, coding check, Change Analyst page | `apps/tarifguard/` |
| **Change Analyst** (CAS AI Engineering) | The change brief (the deterministic edition comparison joined with cited BAG sources, without a model), a bounded evidence-seeking agent and the API behind the console page; outside the tariff services, and generated text never reaches a tariff value | `tools/commentary_rag/` |

The database (`db/`, PostgreSQL 16 + pgvector, mirrored in SQLite for offline tests) is the **only** contract between L0 and L1. Deployment manifests (Docker Compose, Helm) live in `deploy/`.

## Project structure

```
tarifhub/
├─ services/
│  ├─ ingestion/              L0: load, parse, map (AI only before the freeze), validate, score, freeze;
│  │                          since this project also the dated edition import and the edition comparison
│  ├─ serving/                L1 TarifCore: deterministic read API (REST, FHIR R4), search
│  ├─ mcp/                    L1 TarifMCP: read-only MCP tools over the serving API
│  └─ intelligence/           L2 TarifIQ: deterministic rule checks over frozen records
├─ apps/
│  ├─ tarifguard/             L3 console (Next.js): search, detail, review, explain, coding check, Change Analyst
│  └─ kassenflow/, meldepilot/  future-work stubs, out of scope
├─ tools/
│  ├─ commentary_rag/         NEW: the Change Analyst (retrieval, cited answers, bounded agent, change brief, API)
│  ├─ search_eval/            retrieval evaluation harness of the semantic search
│  └─ cas_check.py, loop.sh, shipboard/ ...  build tooling of the earlier course
├─ notebooks/z6-change-analyst/  NEW: the executed notebook (costs, tokens, latency, traces) with its data
├─ data/manifests/            NEW: manifests of the BAG documents (path, SHA-256, download URL); the documents are not committed
├─ db/                        schema.sql and forward-only migrations
├─ deploy/                    Docker Compose files (NEW: docker-compose.analyst.yml, analyst/) and the Helm chart
├─ docs/                      arc42 site, ADRs (adr/), evidence (evidence/), instructions for agents (agents/)
├─ scripts/                   local start scripts
├─ aise-harness/, prompts/, vault/, knowledge/, LEARNINGS.md   how the earlier course's platform was built
├─ .claude/, AGENTS.md, CLAUDE.md   instructions, skills and hooks for coding agents
└─ .github/workflows/         CI (ci.yml) and the docs site (docs.yml)
```

NEW marks what the CAS AI Engineering project added after the baseline commit `530f850`.

## Quick start (offline, no API key)

Everything in this section runs offline once the packages are installed: a SQLite mirror, a deterministic stub embedder, mock APIs for the console, no container and no key.

**Prerequisites**

| Tool | Version | Note |
|---|---|---|
| A POSIX shell | macOS or Linux | checked on macOS (arm64); CI runs on Ubuntu |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | 0.11 or newer | checked with 0.11.4; CI installs the latest (0.13.13 on 2026-12-07) |
| Python | 3.12 to 3.14, none needed beforehand | the first line below names 3.14, and uv downloads it if it is missing. CI pins no interpreter; its run of 2026-12-07 used 3.14. On 3.15 the install fails: `psycopg-binary` 3.3.4 has no wheel for it yet |
| [Node.js](https://nodejs.org/) with npm | Node 22, npm 10 | CI uses Node 22; checked with 22.23.2 and npm 10.9.8 |

**Install and test.** Run this from the repository root. Each line returns to the root and the block holds no comment, so it can be pasted as a whole (also into zsh):

```bash
export UV_PYTHON=3.14
(cd services/serving && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/ingestion && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/mcp && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/intelligence && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd apps/tarifguard && npm ci && npx playwright install chromium && npm test)
```

`--extra dev` installs the test runner (a plain `uv sync` leaves `pytest` out), and `--frozen` installs exactly what `uv.lock` pins. `npx playwright install chromium` downloads the one browser the console tests drive, once per machine; on Linux use `npx playwright install --with-deps chromium`, as CI does, which also installs the system libraries and asks for root.

What a green run printed on 2026-12-08 (macOS, Python 3.14). Each suite ends with its own summary line, and the pass counts grow as tests are added:

| Line | Suite | Result |
|---|---|---|
| 2 | `services/serving` | 125 passed, 2 skipped |
| 3 | `services/ingestion` | 356 passed, 4 skipped |
| 4 | `services/mcp` | 17 passed |
| 5 | `services/intelligence` | 63 passed |
| 6 | console, Vitest | 85 passed in 12 files |
| 6 | console, Playwright | 36 passed, 28 skipped |

The skipped tests are expected on a clone:

- Python, 6 skipped: five need a PostgreSQL server (`TARIFHUB_PG_TEST_URL`, see `docs/agents/environment.md`), one needs a Linux file system (on Linux it runs).
- Playwright, 28 skipped: 27 in `e2e/original-page-control.spec.ts` compare pixels and run only with the authentic BAG amendment PDF of 1 July 2026 (public, not committed; `ANALYST_E2E_AMENDMENT_PDF`) on the renderer the reference screenshots were made with; one is the screenshot capture (`CAPTURE=1`). CI skips the same 28.
- Three of the four Python suites end with `1 warning`, a deprecation notice from a dependency. It is not a failure.

`npm ci` ends with an advisory count (25 on 2026-12-08: 17 moderate, 5 high, 3 critical). 24 of the 25 flagged packages are development and test tooling that the built console does not ship. `npm audit --omit=dev` reports one flagged package in the shipped tree: `next` 15.5.28, moderate. [`apps/tarifguard/SECURITY.md`](apps/tarifguard/SECURITY.md) holds the triage; its last update (2026-10-29) is older than the `next` advisories, and nothing is fixed or re-triaged here.

**Start the console with data (mock mode).** No backend is needed:

```bash
(cd apps/tarifguard && npm run dev:mock)
```

Open <http://localhost:3000>. The script starts the two mock APIs of the browser tests and the console pointed at both (`apps/tarifguard/tests/dev-mock.mjs`); Ctrl-C stops all three. Stop it before you run the tests again or start the console another way: two development servers in one directory break each other. What you see is fixture data, not tariff data:

| Page | Shows |
|---|---|
| `/search`, a record's detail, `/explain`, `/coding-check` | hand-written example records of the mock serving API (`tests/mock-serving.mjs`) |
| `/review` | the console's built-in review queue; decisions are not stored |
| `/change-analyst` | a brief, a comparison and an import recorded from the real Change Analyst API over public BAG documents (`tests/mock-analyst.mjs`). The agent's answers are recorded or hand-written fixtures, no model is called, and the page images of the originals are a blank placeholder |

A plain `npm run dev` starts the console without any backend: search and detail then answer `SERVING_BASE_URL is not set`.

## Real data

**The serving API, offline.** After the quick start, seed a scratch SQLite database with the bundled Spezialitätenliste sample (three records; no key, so the AI step before the freeze cannot run) and serve it on port 8000:

```bash
export TARIFHUB_DB_URL="sqlite:///${TMPDIR:-/tmp}/tarifhub-quickstart.db"
(cd services/ingestion && env -u ANTHROPIC_API_KEY uv run --no-sync python -m tarifhub_ingest.cli --path sample-data/input/bag_epl_sample.ndjson --system SL)
(cd services/serving && uv run --no-sync uvicorn tarifhub_serving.main:app --host 127.0.0.1 --port 8000)
```

In a second terminal, from the repository root, start the console on it (stop the mock start first if it is still running):

```bash
(cd apps/tarifguard && SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev)
```

<http://localhost:3000/search> then lists the three frozen records, and <http://127.0.0.1:8000/docs> is the API's Swagger UI.

**The Change Analyst.** [`docs/agents/change-analyst.md`](docs/agents/change-analyst.md), section "Start", holds the commands: the native start (API on port 8090, console pointed at it) and the standalone installation with Docker (`deploy/docker-compose.analyst.yml`, console on port 3300), which needs no key and downloads the public BAG originals on its first start. The full reference is [`tools/commentary_rag/README.md`](tools/commentary_rag/README.md).

**PostgreSQL instead of the SQLite mirror.** Export `TARIFHUB_PG_PASSWORD` and `TARIFHUB_MINIO_ROOT_PASSWORD` (the Compose files require both and hold no credential; see their headers), run `docker compose -f deploy/docker-compose.yml up -d db` (published on `127.0.0.1:5432` only) and set `TARIFHUB_DB_URL` to `postgresql://<user>:<password>@localhost:5432/<db>` with the same values. Config is environment-only: `cp .env.example .env`. No real secret is committed anywhere (`.env*` is git-ignored; only `.env.example` is tracked).

## Documentation site

The site is published at <https://erhanuenlue.github.io/tarifhub/>. To serve it locally, with the package versions the site is built with (`.github/workflows/docs.yml`) and on a port that the serving API does not use:

```bash
uvx --python 3.14 --from "mkdocs<2" --with "mkdocs-material>=9,<10" --with "mkdocs-enumerate-headings-plugin<1" mkdocs serve -f docs/mkdocs.yml -a 127.0.0.1:8008
```

Then open <http://127.0.0.1:8008>.

## Stack

Python 3.12 to 3.14 (the images run 3.12; CI pins none and ran 3.14 on 2026-12-07) · FastAPI · Pydantic v2 (one canonical `TariffRecord` end to end) · PostgreSQL 16 + pgvector · Claude schema‑constrained structured output (pre‑freeze only) · Next.js App Router · Docker + Helm · GitHub Actions (ruff, pytest, gitleaks, Trivy, Syft). The Change Analyst adds hybrid retrieval (BM25 and multilingual-e5, fused by reciprocal rank) and `claude-opus-5-5` for cited answers.

## Two repositories in one

From the earlier course this repo holds **both** halves of that project:

- **The graded product + thesis**: `services/`, `apps/`, `db/`, `deploy/`, and the arc42 documentation under `docs/`.
- **The agentic build system that produced it**: documented as a guided tour in **[`aise-harness/`](aise-harness/)**. tarifhub was built with a closed‑loop, multi‑model, human‑gated AI software‑engineering pipeline; that harness (prompts, agents, governance hooks, the live dashboard, the journal) is kept on purpose as criterion‑15 evidence of *how* the work was done.

The CAS AI Engineering work follows the workflow in `AGENTS.md` instead: one ticket, one branch, one small draft pull request, which the author marks ready and merges.

## Documentation & decisions

The architecture is documented as an arc42 site (MkDocs Material) under `docs/`, published to GitHub Pages via `.github/workflows/docs.yml` at **https://erhanuenlue.github.io/tarifhub/**. Architecture decisions are recorded in `docs/adr/` (35 ADRs: 001 to 019 from the earlier course, 020 to 035 written after the baseline). Contributors should read `AGENTS.md` (the inviolable rule, the freeze line, commands, the workflow and the review contract) and, for Claude Code, `CLAUDE.md` (the skills to reach for). `docs/agents/` holds what an agent needs for one area: environment variables, the Change Analyst's commands and the frame of the two courses.

## Scope

The TarifGuard console is a deliberately small demo: no authentication, no patient data, no benchmarking. It demonstrates the platform's concepts and is not a production billing system. Runtime evidence (test output, pipeline results, screenshots) is captured under `docs/`, so the architecture and behaviour can be reviewed directly from the repository.

## License

[MIT](LICENSE) © Erhan Ünlü
