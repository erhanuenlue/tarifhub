# TarifHub

**One machine interface to Swiss ambulatory tariff data: every record frozen, versioned and traceable to its official source, and every change between two editions explained with cited evidence.**

## Tools used and third-party code

Declaration of AI use and third-party code, as required for the FFHS submission.

| Tool | Role | Scope |
|---|---|---|
| Claude Code (Anthropic): Claude Fable 5 and Opus 4.8 up to `530f850`, then Claude Opus 5.5 and Fable 5 | wrote and refactored code, tests and documentation under the author's direction | whole repository |
| OpenAI Codex CLI: gpt-5.5, gpt-5.6-sol from 15 July 2026, gpt-6.2-sol from 22 November 2026 (ADR-020) | independent, read-only review | review findings in the pull requests |
| diagram-design and Archify (Claude Code skills, run locally) | drew diagrams | `docs/diagrams/` |
| Eraser | drew earlier diagrams | diagrams of the inherited base only |
| Context7 | library documentation lookup | no file of its own |
| Claude Opus 5.5 (`claude-opus-5-5`) | drafted the Z4 questions; the author reviewed, corrected and released them (ADR-036) | the frozen set `z4-primary-v1`, [freeze record](tools/commentary_rag/results/2026-12-08-z4-primary-v1.freeze.json) |
| OpenAI Codex CLI | pre-rated the blinded Phase 4 review packet; the author checked and confirmed every line before the key was opened | Phase 4 ratings, [§10](docs/arc42/10-quality-requirements.md#commentary-rag-pilot-recorded-evaluation) |
| Four Z4 judges: `gpt-6.2-astra` and `gemini-4-carbon` (reasoning), `gpt-6-luna` and `jev-1.14.0` (typed) | scored the Z4 answers and the control; validated against the author's ratings (ADR-036) | [Z4 evidence](docs/evidence/2026-12-11-z4-primary-run.md) |

The author set the goals and constraints, took the decisions in `docs/adr/` and is responsible for the result. Where model output was accepted, corrected or rejected is recorded in the pull requests and in `docs/evidence/`.

**Third-party code.** Libraries are installed from the lockfiles (`services/*/uv.lock`, `apps/*/package-lock.json`) and are not copied. Copied into the GitHub repository:

- `.claude/skills/`: agent skills from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT)
- `docs/pitch/` and `docs/presentation/`: reveal.js with two fonts (licences beside them)
- `tools/commentary_rag/templates/`: the chat template of the Qwen3 MLX build (pinned by SHA-256, ADR-033)
- `docs/diagrams/change-analyst-request-path.html`: the embedded Archify viewer (Apache-2.0 and MIT, notices inside the file)

[![CI](https://github.com/erhanuenlue/tarifhub/actions/workflows/ci.yml/badge.svg)](https://github.com/erhanuenlue/tarifhub/actions/workflows/ci.yml)
[![Docs](https://github.com/erhanuenlue/tarifhub/actions/workflows/docs.yml/badge.svg)](https://erhanuenlue.github.io/tarifhub/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![Python 3.12 to 3.14](https://img.shields.io/badge/python-3.12_to_3.14-blue.svg)
![PostgreSQL 16 with pgvector](https://img.shields.io/badge/PostgreSQL_16-pgvector-336791.svg)
![Next.js 15](https://img.shields.io/badge/Next.js-15-black.svg)

## Inherited base and this project

| | Inherited base, commit `530f850` | This project, `530f850..main` |
|---|---|---|
| What | The platform: ingestion, frozen and versioned records, the serving API (REST, FHIR R4), semantic search, MCP tools, TarifIQ and the TarifGuard console (ADR-001 to ADR-019) | The **Change Analyst**: dated edition import, deterministic edition comparison, retrieval over the official commentaries, the change brief, the bounded evidence agent, its API, console page, native start (Claude API or a local model through Ollama) and evaluation (ADR-020 to ADR-036) |
| Where | `services/`, `apps/tarifguard/`, `db/` | New: `tools/commentary_rag/`, `notebooks/z6-change-analyst/`, `data/manifests/`. Extended: `services/ingestion`, `services/serving`, `apps/tarifguard` (page `/change-analyst`) |

`git diff --stat 530f850..main` lists every changed file in a full clone; a static list per folder, for a shallow clone or the FFHS copy, is in the account below. The full account with pull requests and evidence is in [`docs/agents/cas-ai-engineering.md`](docs/agents/cas-ai-engineering.md).

## What it does

Swiss laboratories, hospitals and insurers bill outpatient services from official lists. The Federal Office of Public Health (BAG) publishes them: the **Analysenliste** gives each laboratory analysis a position number and a number of tax points (Taxpunkte) that set its price, and the **Spezialitätenliste** holds reimbursed medicines. Both change several times a year, in different file formats, with the reasons in a separate PDF commentary.

TarifHub reads these lists once, freezes every record with a version and a hash, and serves them through one API. The **Change Analyst** then answers the question each new edition raises: what changed, from which value to which, from when, and why. It compares two editions in plain code, finds the official passage behind each change, and shows both as a **change brief**. An **evidence agent** can add a written answer that cites its sources.

## The one rule

> **No AI computes or changes a billing value at serve time.**

Models run only before a record is frozen, where they may fill non-billing fields, and in explain and search functions that never alter a value. A frozen record is immutable: its `record_hash` is a SHA-256 over the sorted canonical content, every update is a new version, and the audit log is append-only. A determinism boundary test in CI proves that no LLM client can even be imported on the value path.

## Architecture

[![Architecture overview: BAG sources feed the inherited base, which freezes records in PostgreSQL; the Change Analyst built in this project imports, compares, retrieves and explains](docs/diagrams/architecture-overview.png)](docs/diagrams/architecture-overview.svg)

| Layer | What it does | Where | Origin |
|---|---|---|---|
| **L0 Ingestion** | load, parse, map, validate, score, flag, **freeze**; dated edition import and edition comparison | `services/ingestion/` | inherited, extended |
| **L1 Serving** (TarifCore) | read-only REST and FHIR R4 API: point in time, version diff, semantic search | `services/serving/` | inherited, extended |
| **L1 MCP** (TarifMCP) | read-only tools for AI agents: `search_tariffs`, `get_tariff`, `explain_record` | `services/mcp/` | inherited |
| **L2 Intelligence** (TarifIQ) | deterministic rule checks over frozen records, no LLM | `services/intelligence/` | inherited |
| **L3 Console** (TarifGuard) | search, record detail, human review, explain panel (rule-generated, no model), coding check, **Change Analyst page** | `apps/tarifguard/` | inherited, extended |
| **Change Analyst** | change brief without an LLM, bounded evidence agent, API, evaluation | `tools/commentary_rag/` | **new** |

PostgreSQL 16 with pgvector (`db/`, mirrored in SQLite for offline tests) is the only contract between L0 and L1. The container view and all other diagrams are in the [architecture documentation](docs/arc42/05-building-block-view.md).

### How the Change Analyst answers

[![Request path: a selection of positions and two editions is compared and turned into a change brief; the evidence agent gets the verified facts and the top 5 passages, may search twice, and its draft is checked against the brief](docs/diagrams/change-analyst-request-path.png)](https://erhanuenlue.github.io/tarifhub/diagrams/change-analyst-request-path.html)

1. **Compare.** The user picks positions and two editions. Plain code compares the frozen records field by field.
2. **Brief.** The change brief joins each change with the official passage that documents it. If no passage gives a reason, the reason stays open. No LLM is involved.
3. **Search.** Retrieval ranks the commentary passages with BM25 and an e5 embedding, fused by reciprocal rank, strictly within the selected editions.
4. **Answer.** The evidence agent may search at most twice and call the LLM at most three times. Every call is booked in a ledger with a spending limit before it is sent.
5. **Check.** Plain code reads each statement against the brief: whether it cites a passage, its tax-point steps, denied changes and effective dates. A statement that only repeats facts the official amendment confirms is confirmed by the code itself, with the amendment's page. A statement that fails a check is held back, never rewritten.
6. **Source check.** With a judge key, typed decision models read each remaining statement against the verbatim text of its passages, in parallel. They never touch a tariff value ([calibration](docs/evidence/2026-12-14-claim-verifier-calibration.md)).
7. **Release.** Only confirmed statements leave the API. "Bestätigt" means that every judge found the statement in its passages, or that the code matched every part of it against the officially confirmed brief, and that every number in it is accounted for. Any other statement appears as its number, a mark and a plain reason, without its wording; the wording stays in the run record on disk. Without `OPENAI_API_KEY` only code-confirmed facts are shown. The console shows the official change first, from the brief and not from the model ([evidence](docs/evidence/2026-12-15-verify-display.md)).

### How the Change Analyst was evaluated (Z4)

[![The Z4 evaluation: 20 frozen questions answered under variants A, B and C, 60 answers judged by four judges and checked against a human reference and a control of planted errors; only astra meets the ADR-036 thresholds](docs/diagrams/z4-evaluation.svg)](docs/evidence/2026-12-11-z4-primary-run.md)

### Models in the product

| Model | Where | Role |
|---|---|---|
| `claude-opus-4-8` (LLM) | `services/ingestion`, before the freeze | proposes non-billing fields through schema-constrained output; without a key a deterministic mapping runs |
| `claude-opus-5-5` (LLM) | Change Analyst | cited answers and the evidence agent (ADR-025, ADR-026) |
| Qwen3-4B-Instruct-2507 (local LLM) | Change Analyst, through Ollama | reads the commentary section by section during an import and is the agent's default without a key (ADR-033, ADR-035) |
| multilingual-e5-large (embedding) | search and retrieval | ranks records and passages; tests use a deterministic stub |
| `gpt-6-luna` and `gpt-6.3-astra` (OpenAI), `jev-1.14.0` (TypeSafe) | Change Analyst, after the code checks, only with a key | the source check: each statement against its passages; default luna and astra, chosen by a development calibration ([evidence](docs/evidence/2026-12-14-claim-verifier-calibration.md)) |
| Four judges (LLM-as-a-judge) | evaluation only | score answers against a human reference; named in `tools/commentary_rag/z4/judges.json` and `judges-protected.json` (ADR-036) |

Generated text is always labelled as such. A LoRA fine-tuning experiment on the local model (ADR-034, [evidence](docs/evidence/2026-12-03-z3-change-extractor.md)) and an OCR diagnostic are not part of the product path.

## Project structure

```
tarifhub/
├─ services/
│  ├─ ingestion/              L0, with the dated edition import and the edition comparison
│  ├─ serving/                L1 read API (REST, FHIR R4) and search
│  ├─ mcp/                    L1 MCP tools over the serving API
│  └─ intelligence/           L2 rule checks
├─ apps/
│  ├─ tarifguard/             L3 console (Next.js)
│  └─ kassenflow/, meldepilot/  stubs for later work, out of scope
├─ tools/
│  ├─ commentary_rag/         NEW: the Change Analyst (agent, brief, API, evaluation)
│  └─ search_eval/, bench/    evaluation and latency of the semantic search
├─ notebooks/z6-change-analyst/  NEW: executed notebook on cost, tokens, latency and traces
├─ data/manifests/            NEW: path, SHA-256 and download URL of each BAG document
├─ db/                        schema.sql and forward-only migrations
├─ docs/                      arc42, adr/, evidence/, diagrams/, agents/
└─ .github/workflows/         CI and the documentation site
```

NEW marks what this project added after commit `530f850`.

## Quick start (mock mode, no key)

You need a POSIX shell and [Node.js](https://nodejs.org/) 22 with npm 10. Run both lines from the repository root:

```bash
(cd apps/tarifguard && npm ci)
(cd apps/tarifguard && npm run dev:mock)
```

Open <http://localhost:3000/change-analyst>. The script starts two mock APIs and the console; Ctrl-C stops all three. No backend, no container and no model is involved:

| Page | Shows |
|---|---|
| `/change-analyst` | a brief, a comparison and an import recorded from the real Change Analyst API over public BAG documents; the agent's answers are recorded or hand-written fixtures |
| `/search`, `/explain`, `/coding-check` | hand-written example records |
| `/review` | the built-in review queue; decisions are not stored |

**Real records, still offline.** This needs [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.11 or newer, which downloads Python if it is missing (3.12 to 3.14; 3.15 has no `psycopg-binary` wheel yet). It freezes the bundled Spezialitätenliste sample (three records) in a scratch SQLite database and serves it on port 8000:

```bash
export UV_PYTHON=3.14
export TARIFHUB_DB_URL="sqlite:///${TMPDIR:-/tmp}/tarifhub-quickstart.db"
(cd services/ingestion && uv sync --frozen --extra dev)
(cd services/serving && uv sync --frozen --extra dev)
(cd services/ingestion && env -u ANTHROPIC_API_KEY uv run --no-sync python -m tarifhub_ingest.cli --path sample-data/input/bag_epl_sample.ndjson --system SL)
(cd services/serving && uv run --no-sync uvicorn tarifhub_serving.main:app --host 127.0.0.1 --port 8000)
```

Stop the mock start, then point the console at it from a second terminal:

```bash
(cd apps/tarifguard && SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev)
```

**The Change Analyst on the real documents.** [`docs/agents/change-analyst.md`](docs/agents/change-analyst.md), section "Start", has the prerequisites and the commands of the native start: the API on port 8090 and the console on port 3000, after a provisioning step that downloads the public BAG originals the manifest pins (by URL and SHA-256) and the pinned e5 revision once. By default the agent uses a local model through Ollama (`ollama pull qwen3:4b-instruct-2507-q4_K_M`, about 2.5 GB; no key, no cost); Claude needs your own key and a dollar limit above 0. The same page says how to pick another local model. Docker is not needed and not supported. The mock start above calls no model: its answers are stored fixtures, recorded from runs of the real API or hand-written, so a mock answer is never mistaken for a model run (the console marks it "gespeicherte Antwort (Wiedergabe)").

## With your own API keys

Configuration comes from environment variables only: `cp .env.example .env` and fill in what you need. `.env` is ignored by Git and no key is committed.

| Variable | Used for |
|---|---|
| `ANTHROPIC_API_KEY` | field proposals before the freeze, cited answers and the evidence agent |
| `TARIFHUB_ANALYST_PROVIDER=claude`, `TARIFHUB_ANALYST_LIMIT_USD` | switch the console's agent from the local model to Claude, with a spending limit above 0 |
| `OPENAI_API_KEY`, `TYPESAFE_API_KEY` | the source check of the agent's answer (on when a key is set; without `OPENAI_API_KEY` only code-confirmed facts are shown), and judges of the evaluation |
| `TARIFHUB_ANALYST_VERIFIER` | the source check: unset or `auto` (default judges with a key), `off`, or a list such as `luna,jev,astra` |
| `TARIFHUB_ANALYST_SECOND_CHECK` | the second check of the agent's answer, which needs `OPENAI_API_KEY`: unset is `enforced` on both routes; `shadow` only records it, `baseline` switches it off |
| `GEMINI_API_KEY` | a judge of the evaluation only |

With a judge key the statements of an agent answer and the text of their passages (public BAG commentary) go to OpenAI or TypeSafe; with the local model and no judge key nothing leaves the machine. Details in [`docs/agents/change-analyst.md`](docs/agents/change-analyst.md), sections "The source check" and "The second check".

Paid runs are guarded: each component books its cost in its own ledger with a limit and refuses a run that would exceed it. `prepare` is offline, only `run` calls a model. One cited answer:

```bash
HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" \
  uv run --project services/ingestion --frozen --extra ai --extra dev \
  python tools/commentary_rag/run_question.py prepare --case-id demo-1 --edition 2026-07-01 \
  --time-budget-s 120 --question "Was ändert sich bei Position 4700.00 per 1. Juli 2026?"
```

```bash
HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" \
  uv run --project services/ingestion --frozen --extra ai --extra dev --env-file .env \
  python tools/commentary_rag/run_question.py run --case-id demo-1 --edition 2026-07-01 \
  --time-budget-s 120 --question "Was ändert sich bei Position 4700.00 per 1. Juli 2026?"
```

Both need the cached e5 model and the BAG commentaries listed in `data/manifests/`. `--condition agent` uses the evidence agent instead of the fixed passages. All commands and limits are in [`tools/commentary_rag/README.md`](tools/commentary_rag/README.md).

## Tests

All suites run offline, without a container or a key. The Change Analyst suite also needs `pdftotext` (Poppler). From the repository root:

```bash
export UV_PYTHON=3.14
(cd services/serving && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/ingestion && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/mcp && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/intelligence && uv sync --frozen --extra dev && uv run --no-sync pytest)
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python -m pytest tools/commentary_rag -q
(cd apps/tarifguard && npm ci && npx playwright install chromium && npm test)
```

On Linux, use `npx playwright install --with-deps chromium`. Results on 11 December 2026 (macOS, Python 3.14, Node 22):

| Suite | Result |
|---|---|
| `services/serving` | 125 passed, 2 skipped |
| `services/ingestion` | 356 passed, 4 skipped |
| `services/mcp` | 17 passed |
| `services/intelligence` | 63 passed |
| `tools/commentary_rag` (Change Analyst) | 2,270 passed (13 December 2026) |
| `apps/tarifguard`, Vitest | 85 passed in 12 files |
| `apps/tarifguard`, Playwright | 36 passed, 28 skipped |

Skipped tests are expected on a clone. Five Python tests need a PostgreSQL server (`TARIFHUB_PG_TEST_URL`) and one a Linux file system. The skipped Playwright tests compare pixels with a public BAG PDF that is not committed, or capture screenshots. CI also runs ruff, gitleaks, Trivy and Syft. The triage of known `npm` advisories is in [`apps/tarifguard/SECURITY.md`](apps/tarifguard/SECURITY.md).

## Evaluation

Each step was planned and frozen before its run, has its own ledger and an evidence page.

| Step | What was measured | Result | Evidence |
|---|---|---|---|
| Phase 2, retrieval | Recall@5 and MRR@5 of BM25, dense (e5) and hybrid, on 8 development cases | hybrid with edition filter: Recall@5 0.667 → 0.833, MRR@5 0.667 → 0.722 after one correction | [retrieval](docs/evidence/2026-11-14-commentary-retrieval.md), [generation](docs/evidence/2026-11-15-commentary-generation.md) |
| Phase 3, agent | fixed top 5, fixed top 10 and the evidence agent on 6 frozen cases, rated blind | overall "yes": agent 5 of 5, top 10 4 of 5, top 5 3 of 5 (one run per cell, one rater) | [comparison](docs/evidence/2026-11-21-phase3-E-comparison.md), ADR-026 |
| Phase 4, coverage | an explicit coverage decision of the agent, one live repetition over 19 cases | three conditions solve 18 of 19 each; the planned main result was not demonstrated, closed as exploratory | [offline](docs/evidence/2026-11-25-phase4-coverage-decision-offline.md), [books](docs/evidence/2026-11-26-phase4-repetition-books-offline.md), ADR-027, ADR-028 |
| Z3, LoRA extractor | base model against three LoRA seeds (exploratory), 17 development gold entries | the three seeds find 2, 0 and 1 of 17, the base model 0 under the frozen contract; H2 is not decidable on this material | [evidence](docs/evidence/2026-12-03-z3-change-extractor.md), ADR-034 |
| Z4 and Z5, judges | three answer variants on unseen material, scored by four judges against a human reference | run on 9 to 11 December 2026: only `gpt-6.2-astra` meets the thresholds (kappa 0.69 against the human reference, no `ja` to 20 planted errors); by its verdicts B 19, A 18, C 16 `ja` of 20, no demonstrated difference (one rater, 20 answers, five families) | [evidence](docs/evidence/2026-12-11-z4-primary-run.md), [plan](tools/commentary_rag/z4/README.md), ADR-036 |
| Z6, operation | cost, tokens, latency and traces of the Change Analyst | executed notebook with its data | [notebook](notebooks/z6-change-analyst/README.md) |

These are observations on a few cases checked by one person, not estimates for other questions. The limits are listed in [`tools/commentary_rag/README.md`](tools/commentary_rag/README.md#limitations).

## Documentation

- **Documentation site:** <https://erhanuenlue.github.io/tarifhub/>, built from `docs/` (arc42, MkDocs Material)
- **Decisions:** [`docs/adr/`](docs/adr/), 36 ADRs: 001 to 019 from the inherited base, 020 to 036 from this project
- **Evidence:** [`docs/evidence/`](docs/evidence/), one page per run or check
- **Change Analyst:** [`docs/agents/change-analyst.md`](docs/agents/change-analyst.md) for the commands, [`tools/commentary_rag/README.md`](tools/commentary_rag/README.md) for the full reference
- **Contributing:** [`AGENTS.md`](AGENTS.md) holds the rule, the freeze line, the commands and the workflow

To serve the site locally, then open <http://127.0.0.1:8008>:

```bash
uvx --python 3.14 --from "mkdocs<2" --with "mkdocs-material>=9,<10" --with "mkdocs-enumerate-headings-plugin<1" mkdocs serve -f docs/mkdocs.yml -a 127.0.0.1:8008
```

## Scope

The console is a deliberately small demo: no authentication and no patient data. It shows the platform's concepts and is not a production billing system. Two public BAG sources are covered, the Analysenliste and the Spezialitätenliste. TARMED and TARDOC are out of scope.

## License

[MIT](LICENSE) © Erhan Ünlü
