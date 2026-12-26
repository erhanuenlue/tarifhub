## Declaration of AI use and third-party material (Hilfsmittelverzeichnis)

This declaration for TarifHub is also the list of aids (Hilfsmittelverzeichnis) that the FFHS requires: it names every AI tool used for this work with its exact model ID and purpose, every third-party file copied into the repository, and the sources. The models that TarifHub itself calls are listed with their IDs under [Models used](#models-used).

| Tool | Model ID | Purpose | Where it shows |
|---|---|---|---|
| Claude Code (Anthropic) | `claude-opus-4-8` until 29 October 2026, `claude-opus-5-5` since (the pin in `.claude/settings.json`); `claude-fable-5-1` when switched with `tools/switch_model.sh`; in the inherited base also Claude Fable 5, whose exact ID is not recorded | wrote and refactored code, tests and documentation under the author's direction | whole repository |
| OpenAI Codex CLI | `gpt-5.5`; `gpt-5.6-sol` from 15 July 2026 (ADR-020); `gpt-6.2-sol` from November 2026 (PR #59); `gpt-6.3-astra` from 13 December 2026 (PR #170, `.claude/agents/codex-reviewer.md`) | independent, read-only reviews of prompts and diffs; it wrote no code | review findings in the pull requests |
| OpenAI Codex CLI | not recorded by the run; the Codex pin at the time was `gpt-6.2-sol` | pre-rated the blinded Phase 4 review packet; the author checked and confirmed every line before the key was opened | Phase 4 ratings, [§10](docs/arc42/10-quality-requirements.md#commentary-rag-pilot-recorded-evaluation) |
| Independent reviews of 19 December 2026 | Codex in the ChatGPT desktop app: `gpt-6.3-astra`; a ChatGPT temporary chat: the strongest model offered that day, ID not recorded; Gemini in Antigravity: `gemini-4-carbon`; Perplexity in research mode: model not recorded | read the state of the project against the course requirements, proposed designs and searched the literature; they reviewed and wrote no code | the author's checklist and the tickets that followed; no file of their own |
| Claude (Anthropic) | `claude-opus-5-5` | drafted the Z4 questions; the author reviewed, corrected and released them (ADR-036) | the frozen set `z4-primary-v1`, [freeze record](tools/commentary_rag/results/2026-12-08-z4-primary-v1.freeze.json) |
| Four Z4 judges | `gpt-6.2-astra` and `gemini-4-carbon` (reasoning), `gpt-6-luna` and `jev-1.14.0` (typed) | scored the Z4 answers and the control; validated against the author's ratings (ADR-036) | [Z4 evidence](docs/evidence/2026-12-11-z4-primary-run.md) |
| diagram-design and Archify (Claude Code skills, run locally) | the Claude Code model above | drew diagrams | `docs/diagrams/` |
| Eraser | the service's own, not stated | drew earlier diagrams | diagrams of the inherited base only |
| Context7 | none: a documentation service | looked up library documentation | no file of its own |

The author set the goals and constraints, took the decisions in `docs/adr/` and is responsible for the result. Where model output was accepted, corrected or rejected is recorded in the pull requests and in `docs/evidence/`.

**Third-party material.** Libraries are installed from the lockfiles (`services/*/uv.lock`, `apps/*/package-lock.json`) and are not copied. Copied into the GitHub repository, each with its licence:

- `.claude/skills/`: agent skills from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT). The skill `pr` reproduces, almost word for word, the menu of visuals of Dex Horthy's `show-me` skill from [humanlayer/humanlayer](https://github.com/humanlayer/humanlayer) (Apache-2.0, the repository's licence, read on 20 December 2026); `.claude/skills/pr/CREDITS.md` credits it.
- `tools/commentary_rag/templates/qwen3-4b-instruct-2507-4bit-50d42775.jinja`: the chat template of the model `mlx-community/Qwen3-4B-Instruct-2507-4bit` at revision `50d4277`, unchanged (Apache-2.0, Copyright 2024 Alibaba Cloud); origin, licence and retrieval date in [`tools/commentary_rag/templates/NOTICE`](tools/commentary_rag/templates/NOTICE).
- `docs/pitch/` and `docs/presentation/`: reveal.js (MIT) and the fonts Inter and JetBrains Mono (SIL Open Font License 1.1), licences beside them.
- `docs/diagrams/change-analyst-request-path.html`: the embedded Archify viewer (Apache-2.0 and MIT, its fonts under the SIL Open Font License 1.1; notices inside the file).

**Sources.** The data are public documents of the Federal Office of Public Health (BAG): the Analysenliste with its amendments, its commentaries and its handbook, and a sample of the Spezialitätenliste. The Analysenliste documents are pinned by URL and SHA-256 in [`data/manifests/`](data/manifests/) and downloaded, not committed; the Spezialitätenliste sample is in `services/ingestion/sample-data/`. The documentation and literature behind a decision are cited in its ADR (`docs/adr/`) and evidence page (`docs/evidence/`).

## Project structure

```
tarifhub/
├─ README.md                  this page
├─ ABGRENZUNG.md              the inherited base and the project work, per folder (German)
├─ services/
│  ├─ ingestion/              L0 import and freeze; NEW: the dated edition import and the edition comparison
│  ├─ serving/                L1 read API (REST, FHIR R4) and the semantic search over the tariff records
│  ├─ mcp/                    L1 read-only MCP tools over the serving API
│  └─ intelligence/           L2 rule checks
├─ apps/
│  ├─ tarifguard/             L3 console (Next.js); NEW: the page /change-analyst
│  └─ kassenflow/, meldepilot/  stubs for later work, out of scope
├─ tools/
│  ├─ commentary_rag/         NEW: the Change Analyst (evidence answer, agent, brief, API, evaluation)
│  ├─ search_eval/, bench/    evaluation and latency of the semantic search
│  └─ cas_check.py, submission_check.py, ffhs_copy.py  repository checks and the FFHS copy
├─ notebooks/z6-change-analyst/  NEW: the executed notebook: cost, tokens, latency, traces, Z4 and Z5
├─ data/manifests/            NEW: URL and SHA-256 of every public BAG document of the Analysenliste
├─ db/                        schema.sql and forward-only migrations
├─ docs/                      arc42/, adr/, evidence/, method/, diagrams/, agents/, presentation/
├─ .github/workflows/         CI and the documentation site
└─ AGENTS.md, .claude/        the working rules and the setup of the coding agents
```

NEW marks what the project work added after commit `530f850`. The other top-level folders (`knowledge/`, `prompts/`, `vault/`, `scripts/`) and `LEARNINGS.md` hold notes, prompts and helper scripts, nearly all from the inherited base.

## Inherited base and project work

TarifHub serves the Swiss outpatient tariff lists of the Federal Office of Public Health (BAG) as frozen, versioned records. The inherited base (commit `530f850`, submitted on 3 July 2026) is that platform, including the semantic search over the tariff records and the MCP server; the project work adds the **Change Analyst** on top of it.

**What a user can ask now.** A user can ask «What changed for position 4700.00 between the editions of 1 January and 1 July 2026, from which value to which, from when, and why?», which the inherited base could not serve: it could show a frozen record and its versions and search the tariff data, but it had no dated editions to compare and none of the BAG's commentaries, so it could not say from when a change applies or why it was made. The Change Analyst answers with the official values of both editions and the commentary sentences that give the reason, each opening its original at the cited place, built by code from checked evidence; a model may decide on further searches beside it, and a model-written answer stands as a measured comparison arm. The quality of an answer is measured by retrieval metrics on the commentary passages (Recall@5, MRR@5), by blind ratings of model-written answers against required statements and gold evidence, by judge models validated against the author's reference ratings and a control of planted errors (Z4, Z5), and by the author's line-by-line judgement of twelve live answers on the current answer surface ([Evaluation](#evaluation)).

| | Inherited base, commit `530f850` | Project work, `530f850..main` |
|---|---|---|
| What | The platform: ingestion, frozen and versioned records, the serving API (REST, FHIR R4), the semantic search over the tariff records, the MCP server, TarifIQ and the TarifGuard console (ADR-001 to ADR-019) | The **Change Analyst**: dated edition import, deterministic edition comparison, retrieval over the official commentaries, the change brief, the evidence answer that code builds, the bounded evidence agent, its API, console page, native start (Claude API or a local model through Ollama) and evaluation (ADR-021 to ADR-036 except ADR-022, which like ADR-020 is maintenance) |
| Where | `services/`, `apps/tarifguard/`, `db/` | New: `tools/commentary_rag/`, `notebooks/z6-change-analyst/`, `data/manifests/`. Extended: `services/ingestion`, `services/serving`, `apps/tarifguard` (page `/change-analyst`) |

- Per folder and module: [`ABGRENZUNG.md`](ABGRENZUNG.md) (German).
- What changed against the interim reports, and why: [`docs/method/changes-since-interim-reports.md`](docs/method/changes-since-interim-reports.md).
- The pull requests and evidence of each step: [`docs/agents/cas-ai-engineering.md`](docs/agents/cas-ai-engineering.md).

## Start: mock mode, the local route and the Claude API route

Mock mode shows the console with stored data and calls no model. The local route and the Claude API route run the real Change Analyst API on the public BAG documents; they differ only in the model that searches, orders and writes for the agent, the model order and the comparison arm.

### Models used

| Route or role | Model ID | What it does | Read from |
|---|---|---|---|
| Product page, evidence answer (default on every route) | none | code builds the answer from the frozen records, the official texts and the approved commentary sentences | `tools/commentary_rag/evidence_answer.py:55` |
| Local route (the default): agent, model order and comparison arm | `qwen3.5:9b-q4_K_M` (Qwen3.5-9B through Ollama), since 24 December 2026 ([evidence](docs/evidence/2026-12-24-local-model-switch.md), ADR-033) | decides on further searches («Agent»), orders the approved sentences («Modell ordnet»), writes the comparison arm's answer | `tools/commentary_rag/local_provider.py:80` to `:81`, `tools/commentary_rag/analyst_api.py:1590` to `:1593` |
| Claude API route: agent, model order and comparison arm | `claude-opus-5-5` | the same three roles | `tools/commentary_rag/generation.py:37` |
| Section reading of every import, on both routes | `qwen3:4b-instruct-2507-q4_K_M` | reads the commentary section by section during an import (ADR-035) | `tools/commentary_rag/analyst_api.py:2316` to `:2326`, `tools/commentary_rag/local_provider.py:71` |
| Embedding of the commentary passages | `intfloat/multilingual-e5-large`, revision `3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3` | ranks passages together with BM25; the questions of the evidence answer are embedded once, offline | `tools/commentary_rag/analyst_provision.py:72` to `:73`, `tools/commentary_rag/evidence_queries.json:7` |
| Source check of the comparison arm, with `OPENAI_API_KEY` | `openai/gpt-6-luna` and `openai/gpt-6.3-astra` by default, `typesafe/jev-1.14.0` on request | reads each statement of a model-written answer against its passages | `tools/commentary_rag/claim_verifier.json:7`, `:13`, `:25`, `:37` |
| Second check of the comparison arm, both routes | `gpt-6.3-astra`, effort `high` (variant V1b) | can only withhold a statement that the source check released; on the local route it fails one of its five rules: it released 2, 1 and 2 of the 7 statements that the source check had let through and Erhan found only partly supported, in three passes, a quarter is allowed, and withheld 0 of 33 supported ones ([evidence](docs/evidence/2026-12-24-local-model-switch.md)) | `tools/commentary_rag/second_check.json:3` to `:4`, `tools/commentary_rag/judge_v2.json:8` to `:9` |
| Pre-freeze field proposals (inherited base) | `claude-opus-4-8` | proposes non-billing fields before the freeze; without a key a deterministic mapping runs | `services/ingestion/src/tarifhub_ingest/config.py:27` |
| Semantic search over the tariff records (inherited base) | `intfloat/multilingual-e5-large` | ranks records; the tests use a deterministic stub | `services/ingestion/src/tarifhub_ingest/embeddings/embedder.py:127` |
| Evaluation only: the Z4 answers | `claude-opus-5-5`, effort `high` | answered the frozen questions under the variants A, B and C | `tools/commentary_rag/z4/z4_live.py:198` (`generation.MODEL`, `tools/commentary_rag/generation.py:37`) |
| Evaluation only: the Z4 judges | `openai/gpt-6.2-astra`, `gemini/gemini-4-carbon`, `openai/gpt-6-luna`, `typesafe/jev-1.14.0` | scored the answers against the human reference | `tools/commentary_rag/z4/judges-protected.json:10`, `:21`, `:35`, `:44` |
| Experiment only: the Z3 LoRA extractor | `mlx-community/Qwen3-4B-Instruct-2507-4bit`, revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b` | base model of the LoRA experiment (ADR-034), not on the product path | `tools/commentary_rag/change_extractor.py:39` to `:40` |

The providers called are Anthropic (the Claude API route and the Z4 answers), OpenAI and TypeSafe (the checks of the comparison arm and the Z4 judges) and Google (a Z4 judge only); on the local route without a check key nothing leaves the machine, because Ollama runs locally. Only public BAG material is sent to them: a question about a tariff position, values and passages of the public BAG lists and commentaries and, for the checks, the model's own statements about them; no personal or patient data.

### Mock mode: no key, no model

You need a POSIX shell and [Node.js](https://nodejs.org/) 22 with npm 10. Run both lines from the repository root:

```bash
(cd apps/tarifguard && npm ci)
(cd apps/tarifguard && npm run dev:mock)
```

Open <http://localhost:3000/change-analyst>. The script starts two mock APIs and the console; Ctrl-C stops all three. No backend, no container and no model is involved, and the page says so: a banner that starts with «Mock-Modus:» stands above it, a stored agent answer carries the chip «gespeicherte Antwort (Wiedergabe)» and a hand-written one «Mock-Antwort (Testdaten, nicht erzeugt)». A mock answer is never a model run.

| Page | Shows |
|---|---|
| `/change-analyst` | evidence answers, a brief, a comparison and an import recorded from the real Change Analyst API over public BAG documents (the evidence answers with test approvals, not the author's); the agent's answers are recorded or hand-written fixtures |
| `/search`, `/explain`, `/coding-check` | hand-written example records |
| `/review` | the built-in review queue; decisions are not stored |

### The local route and the Claude API route

Both routes need:

- [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.11 or newer, Node.js 22 with npm 10, and poppler (`brew install poppler`) for `pdftotext`, `pdfinfo` and `pdftoppm`.
- Ollama (`brew install ollama`, or the app from ollama.com) with two models, each pulled once (no key, no cost):
    - `ollama pull qwen3:4b-instruct-2507-q4_K_M`, about 2.5 GB, reads the commentary sections of every import (`_reader()` in `tools/commentary_rag/analyst_api.py`). Both routes need it, whichever model the agent uses.
    - `ollama pull qwen3.5:9b-q4_K_M`, about 6.6 GB, is the local route's model for the agent, the model order and the comparison arm. The Claude API route does not need it.
- About 2.1 GB for the pinned e5 revision and 24 MB for the BAG originals, which the provisioning step downloads once.

For this setup the API, the console and the local model run as native processes. From the repository root in one terminal,
choose the database locations, provision the originals and the January edition once, then start the local API.
The helper checks Python before every run and rebuilds a damaged environment with uv.

```bash
# 1. Keep any URLs already set. Otherwise use persistent SQLite files.
export TARIFHUB_DB_URL="${TARIFHUB_DB_URL-sqlite:///$HOME/.local/share/tarifhub/tarifhub-al.db}"
export TARIFHUB_ANALYST_STORE_URL="${TARIFHUB_ANALYST_STORE_URL-sqlite:///$HOME/.local/share/tarifhub/tarifhub-analyst-store.db}"

# 2. Once, without a key or a model call.
env -u ANTHROPIC_API_KEY scripts/analyst provision --start-manifest data/manifests/bag-al-start.json

# 3. Start the API.
scripts/analyst start
```

Each checkout has its own editable installation in `~/.local/share/tarifhub/venvs/<folder>-<hash>`.
The hash is the first eight hex digits of SHA-256 over the absolute checkout path. Set `TARIFHUB_VENV_ROOT`
to override the parent directory. Keep the environment outside `$TMPDIR`, where macOS can remove unused
files after three days, and outside `~/Documents`, where sync can offload files. A fresh installation
needs the uv cache or network access. To rebuild explicitly run `scripts/analyst repair`.

In a second terminal, from the repository root, start the console and open <http://127.0.0.1:3000/change-analyst>; the page offers "Fassung 1. Juli 2026 importieren":

```bash
(cd apps/tarifguard && npm ci && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev -- -H 127.0.0.1)
```

**The Claude API route.** Your key lives in the file `.env` at the repository root, which you create from the template with `cp .env.example .env`; Git ignores it (`.gitignore`, line 22) and no key is committed. The variable names are in [`docs/agents/environment.md`](docs/agents/environment.md). Put `ANTHROPIC_API_KEY` into `.env`, then start the API of the first terminal like this instead, with a dollar limit of your choice above 0:

```bash
TARIFHUB_ANALYST_PROVIDER=claude TARIFHUB_ANALYST_LIMIT_USD=2 scripts/analyst --env-file .env start
```

Without the key, or with a limit of 0, a Claude call answers 503 «Claude nicht freigegeben». On both routes the product page first shows the evidence answer, which calls no model; the model runs when you choose «Agent» or «Modell ordnet» on the page, or open the comparison arm `/change-analyst/vergleichsarm`. The steps, their measured times, how to pick another local model and the checks are in [`docs/agents/change-analyst.md`](docs/agents/change-analyst.md), section "Start".

**The stored live runs, with no key and no model.** The twelve live runs of 20 December 2026 open at <http://127.0.0.1:3000/change-analyst/gespeichert>, in the same console on the real API started above, on either route and without an import. Each is labelled GESPEICHERT with its route, model, date and run ID; opening one calls no model. This is not mock mode: the API reads that day's committed files, each pinned by its SHA-256, and no «Mock-Modus:» banner stands above them. Only opening a source needs the BAG originals. Details: [`docs/agents/change-analyst.md`](docs/agents/change-analyst.md#stored-runs-the-runs-of-20-december-2026-no-model-no-key), section "Stored runs".

### The inherited base with real records, offline

This freezes the bundled Spezialitätenliste sample (three records) in a scratch SQLite database and serves it on port 8000. uv downloads Python if it is missing (3.12 to 3.14; 3.15 has no `psycopg-binary` wheel yet):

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

### Research runs with your own keys

Configuration comes from environment variables only, read from your git-ignored `.env`.

| Variable | Used for |
|---|---|
| `ANTHROPIC_API_KEY` | field proposals before the freeze, the Claude API route and the research runs |
| `TARIFHUB_ANALYST_PROVIDER=claude`, `TARIFHUB_ANALYST_LIMIT_USD` | switch the API's agent from the local model to Claude, with a spending limit above 0 |
| `OPENAI_API_KEY`, `TYPESAFE_API_KEY` | the source check of the comparison arm (on when a key is set; without `OPENAI_API_KEY` only code-confirmed facts are shown there), and judges of the evaluation |
| `TARIFHUB_ANALYST_VERIFIER` | the source check: unset or `auto` (default judges with a key), `off`, or a list such as `luna,jev,astra` |
| `TARIFHUB_ANALYST_SECOND_CHECK` | the second check of the comparison arm, which needs `OPENAI_API_KEY`: unset is `enforced` on both routes; `shadow` only records it, `baseline` switches it off |
| `GEMINI_API_KEY` | a judge of the evaluation only |

Paid runs are guarded: each component books its cost in its own ledger with a limit and refuses a run that would exceed it. `prepare` is offline, only `run` calls a model. One cited answer:

```bash
HF_HUB_OFFLINE=1 scripts/analyst \
  python tools/commentary_rag/run_question.py prepare --case-id demo-1 --edition 2026-07-01 \
  --time-budget-s 120 --question "Was ändert sich bei Position 4700.00 per 1. Juli 2026?"
```

```bash
HF_HUB_OFFLINE=1 scripts/analyst --env-file .env \
  python tools/commentary_rag/run_question.py run --case-id demo-1 --edition 2026-07-01 \
  --time-budget-s 120 --question "Was ändert sich bei Position 4700.00 per 1. Juli 2026?"
```

Both need the cached e5 model and the BAG commentaries listed in `data/manifests/`. `--condition agent` uses the evidence agent instead of the fixed passages. All commands and limits are in [`tools/commentary_rag/README.md`](tools/commentary_rag/README.md).

## What it does

Swiss laboratories, hospitals and insurers bill outpatient services from official lists. The Federal Office of Public Health (BAG) publishes them: the **Analysenliste** gives each laboratory analysis a position number and a number of tax points (Taxpunkte) that set its price, and the **Spezialitätenliste** holds reimbursed medicines. Both change several times a year, in different file formats, with the reasons in a separate PDF commentary.

TarifHub reads these lists once, freezes every record with a version and a hash, and serves them through one API. The **Change Analyst** then answers the question each new edition raises: what changed, from which value to which, from when, and why. It compares two editions in plain code, finds the official passage behind each change, and builds the answer from that checked evidence.

### The one rule

> **No AI computes or changes a billing value at serve time.**

Models run only before a record is frozen, where they may fill non-billing fields, and in explain and search functions that never alter a value. A frozen record is immutable: its `record_hash` is a SHA-256 over the sorted canonical content, every update is a new version, and the audit log is append-only. A determinism boundary test in CI proves that no LLM client can even be imported on the value path.

## Architecture

[![Architecture overview: BAG sources feed the inherited base, which freezes records in PostgreSQL; the Change Analyst built in the project work imports, compares, retrieves and explains](docs/diagrams/architecture-overview.png)](docs/diagrams/architecture-overview.svg)

| Layer | What it does | Where | Origin |
|---|---|---|---|
| **L0 Ingestion** | load, parse, map, validate, score, flag, **freeze**; dated edition import and edition comparison | `services/ingestion/` | inherited, extended |
| **L1 Serving** (TarifCore) | read-only REST and FHIR R4 API: point in time, version diff, semantic search over the tariff records | `services/serving/` | inherited, extended |
| **L1 MCP** (TarifMCP) | read-only tools for AI agents: `search_tariffs`, `get_tariff`, `explain_record` | `services/mcp/` | inherited |
| **L2 Intelligence** (TarifIQ) | deterministic rule checks over frozen records, no LLM | `services/intelligence/` | inherited |
| **L3 Console** (TarifGuard) | search, record detail, human review, explain panel (rule-generated, no model), coding check, **Change Analyst page** | `apps/tarifguard/` | inherited, extended |
| **Change Analyst** | change brief and evidence answer without an LLM, bounded evidence agent, API, evaluation | `tools/commentary_rag/` | **new** |

PostgreSQL 16 with pgvector (`db/`, mirrored in SQLite for offline tests) is the only contract between L0 and L1. The container view and all other diagrams are in the [architecture documentation](docs/arc42/05-building-block-view.md).

### How the Change Analyst answers

On the product page `/change-analyst` the reader picks the prepared comparison of 1 January and 1 July 2026 and a question about one position or a pair of positions.

1. **Compare.** Plain code compares the frozen records of both editions field by field.
2. **Brief.** The change brief joins each change with the official passage that documents it. If no passage gives a reason, the reason stays open. No LLM is involved.
3. **Evidence answer.** Code builds the answer from checked evidence only: the tax points of both frozen records, the official texts before and after, and the commentary sentences the author approved one by one, each opening its original at the marked place. The result stands first, in short statements of six fixed forms that code derives from these values and sentences, each with its evidence; the earlier history is closed ([evidence](docs/evidence/2026-12-23-reader-first.md)). Where evidence or an approval is missing, a fixed notice stands. No model writes, orders or checks anything on this path ([evidence](docs/evidence/2026-12-20-evidence-answer.md)).
4. **Search.** The simple search, the default, records one hybrid ranking of 10 passages (BM25 and an e5 embedding, fused by reciprocal rank, strictly within the selected editions). With «Agent» a model decides whether to search again and with which words, at most twice; code runs each search and the page shows counts, ranks and passage IDs, never the model's words. With «Modell ordnet» a model may reorder the approved sentences within one position and role; anything but a complete permutation keeps the fixed order. Neither changes what is shown or approved ([evidence](docs/evidence/2026-12-20-agent-live/README.md)).
5. **Comparison arm.** `/change-analyst/vergleichsarm` keeps the earlier path, labelled as such: the model writes the answer from the verified facts and the top passages, may search at most twice and call the LLM at most three times, each call booked in a ledger with a spending limit before it is sent. Plain code reads each statement against the brief, the source check and the second check read it against the verbatim text of its passages, and only confirmed statements are shown ([calibration](docs/evidence/2026-12-14-claim-verifier-calibration.md), [second check](docs/evidence/2026-12-17-judge-v2-evaluation.md)). Below each shown statement that cites a passage, code says where the cited section names the position asked about, or that it does not find it there; that line is about the source and confirms nothing ([evidence](docs/evidence/2026-12-26-position-link.md)). The figure shows this path.

[![Request path of the comparison arm: a selection of positions and two editions is compared and turned into a change brief; the evidence agent gets the verified facts and the top 5 passages, may search twice, and its draft is checked against the brief](docs/diagrams/change-analyst-request-path.png)](docs/diagrams/change-analyst-request-path.png)

### How the Change Analyst was evaluated (Z4)

[![The Z4 evaluation: 20 frozen questions answered under variants A, B and C, 60 answers judged by four judges and checked against a human reference and a control of planted errors; only astra meets the ADR-036 thresholds](docs/diagrams/z4-evaluation.svg)](docs/evidence/2026-12-11-z4-primary-run.md)

Generated text is always labelled as such. A LoRA fine-tuning experiment on the local model (ADR-034, evidence on data set [V1](docs/evidence/2026-12-03-z3-change-extractor.md) and on the hand-corrected [V2](docs/evidence/2026-12-23-z3-dataset-v2.md)) and an OCR diagnostic are not part of the product path.

## Tests

All suites run offline, without a container or a key. The Change Analyst suite also needs `pdftotext` (Poppler). From the repository root:

```bash
export UV_PYTHON=3.14
(cd services/serving && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/ingestion && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/mcp && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/intelligence && uv sync --frozen --extra dev && uv run --no-sync pytest)
scripts/analyst python -m pytest tools/commentary_rag -q
(cd apps/tarifguard && npm ci && npx playwright install chromium && npm test)
```

On Linux, use `npx playwright install --with-deps chromium`. Results of the latest green CI run on `main` when this page was written: run 50684727783 on commit `45bebe0`, 20 December 2026 (Ubuntu 26.04, Python 3.14, Node 22.24):

| Suite | Result |
|---|---|
| `services/serving` | 125 passed, 2 skipped |
| `services/ingestion` | 357 passed, 3 skipped |
| `services/mcp` | 17 passed |
| `services/intelligence` | 63 passed |
| `tools/commentary_rag` (Change Analyst) | 4,761 passed |
| `apps/tarifguard`, Vitest | 323 passed in 28 files |
| `apps/tarifguard`, Playwright | 115 passed, 28 skipped |
| PostgreSQL legs (job `python-parity`, PostgreSQL 16 with pgvector) | 130 Postgres tests of the manifest import, the edition comparison and the editions API passed, none skipped; the read parity suite passed |

The counts of the four services come from the progress lines of the job log, which prints no summary line. Skipped tests are expected on a clone: the skipped Python tests need a PostgreSQL server (`TARIFHUB_PG_TEST_URL`), and on macOS one more needs a Linux file system. The skipped Playwright tests compare pixels with a public BAG PDF that is not committed, or capture screenshots. CI also runs ruff, gitleaks, Trivy and Syft. The triage of known `npm` advisories is in [`apps/tarifguard/SECURITY.md`](apps/tarifguard/SECURITY.md).

## Evaluation

Each step was planned and frozen before its run, has its own ledger and an evidence page.

| Step | What was measured | Result | Evidence |
|---|---|---|---|
| Phase 2, retrieval | Recall@5 and MRR@5 of BM25, dense (e5) and hybrid, on 8 development cases | hybrid with edition filter: Recall@5 0.667 → 0.833, MRR@5 0.667 → 0.722 after one correction | [retrieval](docs/evidence/2026-11-14-commentary-retrieval.md), [generation](docs/evidence/2026-11-15-commentary-generation.md) |
| Phase 3, agent | fixed top 5, fixed top 10 and the evidence agent on 6 frozen cases, rated blind | overall "yes": agent 5 of 5, top 10 4 of 5, top 5 3 of 5 (one run per cell, one rater) | [comparison](docs/evidence/2026-11-21-phase3-E-comparison.md), ADR-026 |
| Phase 4, coverage | an explicit coverage decision of the agent, one live repetition over 19 cases | three conditions solve 18 of 19 each; the planned main result was not demonstrated, closed as exploratory | [offline](docs/evidence/2026-11-25-phase4-coverage-decision-offline.md), [books](docs/evidence/2026-11-26-phase4-repetition-books-offline.md), ADR-027, ADR-028 |
| Z3, LoRA extractor | base model against three LoRA seeds (exploratory), 17 development gold entries; data set V1 with 132 derived labels, V2 with the 129 the author kept after checking them all | V1: the three seeds find 2, 0 and 1 of 17; V2: 0, 7 and 10 of 17; the base model 0 under the frozen contract. V2 against V1 by the rule frozen before the training: not decidable, because one seed got worse. H2 is not decidable on this material | [V1](docs/evidence/2026-12-03-z3-change-extractor.md), [V2](docs/evidence/2026-12-23-z3-dataset-v2.md), ADR-034 |
| Z4 and Z5, judges | three answer variants on unseen material, scored by four judges against a human reference | run on 9 to 11 December 2026: only `gpt-6.2-astra` meets the thresholds (kappa 0.69 against the human reference, no `ja` to 20 planted errors); by its verdicts B 19, A 18, C 16 `ja` of 20, no demonstrated difference (one rater, 20 answers, five families) | [evidence](docs/evidence/2026-12-11-z4-primary-run.md), [plan](tools/commentary_rag/z4/README.md), ADR-036 |
| Answer surface, live | twelve live answers on both routes on 20 December 2026, every shown line judged by the author (not blinded) | 122 of 122 lines with a source are backed by it, 116 of 140 lines fit the question, 10 of 12 answers are complete; the agent's search decision is measured, not evaluated (one run per cell) | [evidence](docs/evidence/2026-12-20-agent-live/README.md) |
| Z6, operation | cost, tokens, latency and traces of the Change Analyst, with Z4 and Z5 | executed notebook with its data; every output names its origin and exact model | [notebook](notebooks/z6-change-analyst/README.md) |

These are observations on a few cases checked by one person, not estimates for other questions. The limits are listed in [`tools/commentary_rag/README.md`](tools/commentary_rag/README.md#limitations).

## Documentation

- **Documentation site:** <https://erhanuenlue.github.io/tarifhub/>, built from [`docs/`](docs/index.md) (arc42, MkDocs Material)
- **Decisions:** [`docs/adr/`](docs/adr/), 36 ADRs: 001 to 019 from the inherited base, 020 to 036 from the project work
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
