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
(this folder)
├─ README.md                  this page
├─ ABGRENZUNG.md              INHERITED and NEW per folder, with counts (German)
├─ apps/
│  ├─ tarifguard/             EXTENDED   the console (Next.js); the pages under /change-analyst are new
│  └─ kassenflow/, meldepilot/  INHERITED  placeholders, out of scope
├─ data/
│  ├─ manifests/              NEW        address and SHA-256 of every BAG document in use
│  └─ raw/bag/al/             the BAG originals themselves: third-party files, see "Start"
├─ db/                        INHERITED  schema and forward-only migrations
├─ docs/                      EXTENDED   start with docs/index.md; architecture/, adr/, evidence/, method/,
│                                        diagrams/, img/, agents/, brand/
├─ notebooks/z6-change-analyst/  NEW     the executed notebook: cost, tokens, latency, traces, Z4 and Z5
├─ praesentation/             NEW        slides of the final presentation (PDF), their source, speaking notes, questions
├─ scripts/                   INHERITED  three helpers for the tariff database; NEW: analyst, which starts the Change Analyst
├─ services/
│  ├─ ingestion/              EXTENDED   import and freeze; new: import of dated editions, comparison of two editions
│  ├─ serving/                INHERITED  read API (REST, FHIR R4) and semantic search over the tariff records
│  ├─ mcp/                    INHERITED  read-only MCP tools over the read API
│  └─ intelligence/           INHERITED  rule checks without a language model
├─ tools/
│  ├─ commentary_rag/         NEW        the Change Analyst: answer, search, agent, checks, API, evaluation
│  ├─ search_eval/, bench/    INHERITED  measurements of the semantic search
│  └─ *.py                    NEW        write the navigation and the charts of docs/
├─ .github/workflows/         EXTENDED   tests and website on GitHub
├─ .gitlab-ci.yml             NEW        website on GitLab: needs a runner and, below a repository root, its path in the CI settings
└─ AGENTS.md, CLAUDE.md, .claude/        working rules of the coding agents
```

NEW, EXTENDED and INHERITED compare with the inherited base (commit 530f850). A service counts as extended only where its product code changed or grew. The modules of `tools/commentary_rag/` are listed one by one in the [map of the commentary tool](docs/architecture/05-building-block-view.md#map-of-the-commentary-tool). What only the repository on GitHub holds, and why, stands in [ABGRENZUNG.md, "Nicht in diesem Ordner"](ABGRENZUNG.md#nicht-in-diesem-ordner).

## Boundary: the inherited base and the project work

The project builds on an existing platform, the inherited base (commit 530f850 of 3 July 2026). Taken over were the import of the two official lists with its freeze, the read API with the semantic search over the tariff records, the MCP server, the rule checks, the database schema and the console. Everything after that commit is project work: above all the **Change Analyst**, with dated editions, their comparison, the search in the official commentaries, the answer, the agent and the evaluation.

To check it: [`ABGRENZUNG.md`](ABGRENZUNG.md) (German) counts for every folder which files were taken over, changed or added, and gives the commands that count again. GitHub shows [every change since the base](https://github.com/erhanuenlue/tarifhub/compare/530f850...main). The [account of the steps](docs/agents/cas-ai-engineering.md) names the pull requests and evidence of each one, and [changes since the interim reports](docs/method/changes-since-interim-reports.md) says what was delivered differently from the plan.

## What TarifHub does

A Swiss laboratory may bill an analysis only as the **Analysenliste** allows. The Federal Office of Public Health (BAG) publishes this list. It gives each analysis a position number and a number of tax points (Taxpunkte, TP); one tax point is worth one franc. New editions appear several times a year, as a workbook and as a PDF of more than 1000 pages, and the reasons for the changes stand in a separate commentary.

TarifHub reads an edition once and freezes every position as a record that is never edited, only followed by a new version. The Change Analyst then answers what a new edition raises: **what changed at a position, from when, and why.**

**No language model computes or changes a tariff value.** Values come from the official workbook through plain code. Where a model may help, it reads or searches text, and the page says so.

### What you can ask

The page is `/change-analyst`; the console speaks German. It compares the edition of 1 January 2026 with that of 1 July 2026, in which **174 positions changed**.

- **Six prepared questions** stand first, with the official names, for example «4700.00 Auftragstaxe». Two of them ask about a pair of positions that belong together, joined with +.
- **Every other changed position** can be picked from the list below «Fragen» ([evidence](docs/evidence/2026-12-24-all-changed-positions.md)).
- **Any other position number** can be typed into the search field. The page then says what the BAG's files prove: 1105 of the 1280 positions, for example, did not change ([evidence](docs/evidence/2026-12-25-position-lookup.md)).

After «Fragen» the page moves to the answer. Above it stands who wrote it: «Diese Antwort baut Code, kein Sprachmodell (KI), aus amtlichen Werten und Sätzen des BAG.» ([evidence, in German](docs/evidence/2026-12-27-plain-console.md)). The answer begins with what changed, in wording the author approved ([evidence](docs/evidence/2026-12-25-short-answers.md)). Then come the official values and texts of both editions and sentences of the commentary, each with a link that opens the original at the marked place. For 164 of the 174 positions the commentary gives a reason, for 9 it only describes the change, and for 1762.00 the page says that it names none.

Three things a reader should know:

- At 30 of the 174 positions the workbook and the PDF of July do not say the same. The page then shows both wordings and does not decide which is right ([evidence](docs/evidence/2026-12-25-list-notices.md)).
- The comparison reads the workbooks. Position 6299.50 was corrected in the PDF alone, so it is not among the 174 and has a note of its own beside the list.
- On a second page, `/change-analyst/vergleichsarm`, a model writes the answer. It is kept for comparison, called the **comparison arm** here, and labelled as model text.

State of the data: the editions of 1 January and 1 July 2026. The edition of 1 January 2027 is not imported; it is reserved as test material ([ADR-036](docs/adr/036-evaluation-data-and-judges.md)).

## Start

There are three ways to start. All show the same console.

| | Mock mode | Local route | Claude API route |
|---|---|---|---|
| For | a first look | the real application without a key | the same, with Claude as the model |
| Real | the console only | import, comparison, answers, search, local models | the same; Claude takes the place of the larger local model |
| Stored or invented | every answer | nothing, except the page of stored runs | nothing, except the page of stored runs |
| Needs | Node.js | Node.js, uv, poppler, Ollama with two models | Node.js, uv, poppler, Ollama with one model, a key |
| Cost | none | none | paid per call, under a limit you set |

**Run every command in the folder that holds this README** (on the university's server that is `projektarbeit/`, not the root of the clone).

### Mock mode: no key, no model

You need [Node.js](https://nodejs.org/) 22 with npm 10.

```bash
(cd apps/tarifguard && npm ci)
(cd apps/tarifguard && npm run dev:mock)
```

1. Open <http://localhost:3000/change-analyst>. It says «Noch kein vorbereiteter Vergleich gespeichert.»
2. Open <http://localhost:3000/change-analyst/vergleichsarm> and choose «Fassung 1. Juli 2026 importieren». This plays back a recorded import in a few seconds.
3. Go back to the first page and choose «Fragen».

A banner that begins with «Mock-Modus:» stands above every page. Nothing you see was made just now:

- The six prepared questions show answers recorded from the real API with approvals made for the tests, not with the author's.
- 19 other changed positions show answers recorded with the author's approvals, for example 1779.00 and 1762.00. The rest of the list answers «Antwort unbekannt».
- Of a number outside the 174 the mock knows a few, for example 1021.00 and 1999.00. Of any other it says that it could not be checked.
- `/search`, `/explain`, `/coding-check` and `/review` show invented example records.

Ctrl-C stops everything.

### Before a real start

Both real routes need this once:

1. **[uv](https://docs.astral.sh/uv/getting-started/installation/) 0.11 or newer and Node.js 22 with npm 10.**
2. **Ollama, and it has to run.** On a Mac the first line installs it and the second starts it in the background; the app from [ollama.com](https://ollama.com) does the same while it is open.

   ```bash
   brew install ollama
   brew services start ollama
   ```

   This check has to print a version. Without a running Ollama the models cannot be fetched, and an import ends as «teilweise».

   ```bash
   curl -fsS http://127.0.0.1:11434/api/version
   ```

   The first model reads the commentary during every import, on both routes. The second is the model of the local route; the Claude API route does not need it.

   ```bash
   ollama pull qwen3:4b-instruct-2507-q4_K_M
   ollama pull qwen3.5:9b-q4_K_M
   ```

3. **poppler, which reads the PDFs.** Tested is version 26.02.0. `brew install poppler` installs a newer one (26.12.0 on 27 December 2026). Answers are the same with it, but the stored search data belong to 26.02.0, so the page reports the result of the simple search as «nicht ermittelt». The tested version comes from conda-forge; these lines were tried on a Mac with Apple silicon and put it into a folder of its own:

   ```bash
   mkdir -p ~/.local/share/tarifhub/poppler
   curl -fsSL https://micro.mamba.pm/api/micromamba/osx-arm64/latest | tar -xj -C ~/.local/share/tarifhub/poppler bin/micromamba
   ~/.local/share/tarifhub/poppler/bin/micromamba create -y -r ~/.local/share/tarifhub/poppler/root -p ~/.local/share/tarifhub/poppler/env -c conda-forge poppler=26.02.0
   export PATH="$HOME/.local/share/tarifhub/poppler/env/bin:$PATH"
   pdftotext -v
   ```

   The last line has to print `pdftotext version 26.02.0`. The `export` holds for one terminal: use that one for the API.

**Memory and download.** Measured on a MacBook Pro with M1 Pro and 32 GB; a smaller machine was not tested. The API holds about 3.8 GB for its search model, and the local language model needs its own memory beside it. To download are 2.5 GB and 6.6 GB for the two Ollama models, 2.1 GB for the search model (multilingual-e5-large), and the packages of Python and Node.js (about 0.8 GB and 0.5 GB on the disk). The BAG originals are 24 MB. The folder handed in already holds the seven files the product reads, so only a handbook of 0.5 MB is fetched; a clone from GitHub fetches all eight.

**Other systems.** On Ubuntu 24.04 (x86_64) these parts ran: mock mode, the download, the import of January, the API with the stored runs, and the notebook. The search model, the import of July and the answers of a model were not tried there; for poppler replace `osx-arm64` by `linux-64`. On Windows nothing was tried: mock mode needs only Node.js (in PowerShell change into `apps/tarifguard` first), and the API needs WSL 2 with this folder inside its Linux file system. The LoRA experiment needs a Mac with Apple silicon.

### Local route: no key, no cost

First terminal. The first line fetches what is missing and imports the edition of January; run it once. The second starts the API.

```bash
env -u ANTHROPIC_API_KEY scripts/analyst provision --start-manifest data/manifests/bag-al-start.json
scripts/analyst start
```

If an original cannot be fetched, the first line stops and prints its path, address and SHA-256. Put a copy of the file at that path and run the line again.

Second terminal, the console:

```bash
(cd apps/tarifguard && npm ci && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev -- -H 127.0.0.1)
```

1. Open <http://127.0.0.1:3000/change-analyst/vergleichsarm> and choose «Fassung 1. Juli 2026 importieren». On the Mac named above this took one and a half to two minutes. An import begun right after the start of the API waits until the search model is loaded, 11 to 34 seconds.
2. Open <http://127.0.0.1:3000/change-analyst>, choose a question and then «Fragen». No model runs for this answer.
3. For a model choose «Agent» (it may search again), «Modell ordnet» (it may reorder sentences), or ask on the comparison arm.

The two databases are SQLite files in `~/.local/share/tarifhub/`; `TARIFHUB_DB_URL` and `TARIFHUB_ANALYST_STORE_URL` name others, and a value already set in your terminal is used. `/search`, `/explain` and `/coding-check` need the data service of the inherited base on port 8000, which this start does not run: `/search` then says «Die Tarifdaten sind nicht erreichbar». The Change Analyst does not use it.

**Without any model:** <http://127.0.0.1:3000/change-analyst/gespeichert> opens twelve real runs of 20 December 2026 from stored files. It needs the API and the console, no import, no key and no Ollama.

### Claude API route: your key, a limit

Prepare and import as on the local route; the model `qwen3.5:9b-q4_K_M` is not needed. Your key goes into a file named `.env` in this folder, one line per key. Git ignores it.

| Line in `.env` | Used for |
|---|---|
| `ANTHROPIC_API_KEY=...` | the model of this route |
| `OPENAI_API_KEY=...` | both checks of the comparison arm, on either route; without it that page shows only what code confirms |
| `TYPESAFE_API_KEY=...` | one more model for the first check, only when a setting names it |

Then start the API with this line in place of `scripts/analyst start`:

```bash
TARIFHUB_ANALYST_PROVIDER=claude TARIFHUB_ANALYST_LIMIT_USD=25 scripts/analyst --env-file .env start
```

- **25 is a ceiling, not a price.** It covers all Claude calls of this route together. Four recorded runs, two of them with Claude, cost USD 1.0041 in all ([evidence, in German](docs/evidence/2026-12-26-model-traces/README.md)).
- **Do not set it much lower.** Before it asks, the comparison arm sets aside the worst case of one attempt, USD 4.4352. With less left it refuses every question.
- **Keep the value.** The cost books remember the first limit. With another one no model is asked, and the page says «Kostengrenze geändert, die Kostenbücher gelten noch für die alte». For another limit name a new folder as well: `TARIFHUB_ANALYST_BOOKS=$HOME/.local/share/tarifhub/books-2`.

The checks by OpenAI are paid too and are not under this limit. To use them on the local route, start with `scripts/analyst --env-file .env start`. Without the key for Claude, or with a limit of 0, the comparison arm answers «Claude nicht freigegeben»; the answer built by code still works.

Every step with its measured times, updates, other local models and all settings: [commands of the Change Analyst](docs/agents/change-analyst.md#start) and [environment variables](docs/agents/environment.md).

## Models used

| Route or role | Model ID | What it does | Read from |
|---|---|---|---|
| Product page, answer (default on every route) | none | code builds the answer from the frozen records, the official texts and the approved commentary sentences | `tools/commentary_rag/evidence_answer.py:67` |
| Local route (the default): agent, model order and comparison arm | `qwen3.5:9b-q4_K_M` (Qwen3.5-9B through Ollama), since 24 December 2026 ([evidence](docs/evidence/2026-12-24-local-model-switch.md), ADR-033) | decides on further searches («Agent»), orders the approved sentences («Modell ordnet»), writes the answer of the comparison arm | `tools/commentary_rag/local_provider.py:80` to `:81`, `tools/commentary_rag/analyst_api.py:1645` to `:1648` |
| Claude API route: agent, model order and comparison arm | `claude-opus-5-5` | the same three roles | `tools/commentary_rag/generation.py:37` |
| Section reading of every import, on both routes | `qwen3:4b-instruct-2507-q4_K_M` | reads the commentary section by section during an import (ADR-035) | `tools/commentary_rag/analyst_api.py:2372` to `:2382`, `tools/commentary_rag/local_provider.py:71` |
| Embedding of the commentary passages | `intfloat/multilingual-e5-large`, revision `3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3` | ranks passages together with the keyword search BM25; the 176 questions of the product page were embedded once, offline | `tools/commentary_rag/analyst_provision.py:81` to `:82`, `tools/commentary_rag/evidence_queries.json:7`, `tools/commentary_rag/evidence_queries_changed.json:7` |
| First check of the comparison arm, the source check, with `OPENAI_API_KEY` | `openai/gpt-6-luna` and `openai/gpt-6.3-astra` by default, `typesafe/jev-1.14.0` on request | reads each statement of a model-written answer against its passages | `tools/commentary_rag/claim_verifier.json:7`, `:13`, `:25`, `:37` |
| Second check of the comparison arm, both routes, with `OPENAI_API_KEY` | `gpt-6.3-astra`, effort `high` (variant V1b) | can only withhold a statement that the source check released; its results stand under [Evaluation](#evaluation) | `tools/commentary_rag/second_check.json:3` to `:4`, `tools/commentary_rag/judge_v2.json:8` to `:9` |
| Field proposals before the freeze (inherited base) | `claude-opus-4-8` | proposes fields that are no tariff values; without a key a fixed mapping runs | `services/ingestion/src/tarifhub_ingest/config.py:27` |
| Semantic search over the tariff records (inherited base) | `intfloat/multilingual-e5-large` | ranks records; the tests use a fixed stand-in | `services/ingestion/src/tarifhub_ingest/embeddings/embedder.py:127` |
| Evaluation only: the Z4 answers | `claude-opus-5-5`, effort `high` | answered the frozen questions under the variants A, B and C | `tools/commentary_rag/z4/z4_live.py:198` (`generation.MODEL`, `tools/commentary_rag/generation.py:37`) |
| Evaluation only: the Z4 judges | `openai/gpt-6.2-astra`, `gemini/gemini-4-carbon`, `openai/gpt-6-luna`, `typesafe/jev-1.14.0` | scored the answers against the human reference | `tools/commentary_rag/z4/judges-protected.json:10`, `:21`, `:35`, `:44` |
| Experiment only: the Z3 LoRA extractor | `mlx-community/Qwen3-4B-Instruct-2507-4bit`, revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b` | base model of the LoRA experiment (ADR-034), not on the product path | `tools/commentary_rag/change_extractor.py:39` to `:40` |

The providers called are Anthropic (the Claude API route and the Z4 answers), OpenAI (both checks of the comparison arm and two Z4 judges), TypeSafe (a Z4 judge, and the first check when a setting names it) and Google (a Z4 judge only). On the local route without a key for the checks nothing leaves the machine, because Ollama runs locally. Only public BAG material is sent: a question about a tariff position, values and passages of the public BAG lists and commentaries and, for the checks, the model's own statements about them. No personal or patient data is involved.

## Architecture

[![Overview in three columns: sources (sentences the author approved, the BAG files, the inherited base), import and search (edition comparison by code, section reader and search with a model), and two pages. On the product page code builds the answer; on the comparison page a model writes and a release gate checks. The LoRA experiment stands outside. Every place where a model runs is marked](docs/diagrams/project-overview.png)](docs/diagrams/project-overview.svg)

| Layer | What it does | Where | Origin |
|---|---|---|---|
| Ingestion | reads the official files, maps, checks and freezes them; imports dated editions and compares two of them | `services/ingestion/` | inherited, extended |
| Serving | read-only REST and FHIR R4 API: record at a date, versions, semantic search over the tariff records | `services/serving/` | inherited |
| MCP | three read-only tools for AI agents: `search_tariffs`, `get_tariff`, `explain_record` | `services/mcp/` | inherited |
| Intelligence | rule checks over frozen records, without a language model | `services/intelligence/` | inherited |
| Console | search, record detail, review, explanation by rules, coding check, and the pages of the Change Analyst | `apps/tarifguard/` | inherited, extended |
| Change Analyst | change brief, answer, search, agent, checks, API and evaluation | `tools/commentary_rag/` | **new** |

A frozen record carries a SHA-256 hash over its content, and each change adds a version. A test in CI fails as soon as code on the path of a value can import a client for a language model. The [building blocks](docs/architecture/05-building-block-view.md) show each part in detail.

### How the Change Analyst answers

[![Answer path of the product page: from the stored comparison, the approved sentences and the checked originals code builds the answer for the position a reader picks. The search record, the agent and the model order stand beside it and change no sentence](docs/diagrams/answer-path.png)](docs/diagrams/answer-path.svg)

On the product page ([ADR-037](docs/adr/037-evidence-answer.md)):

1. **Compare.** Code compares the frozen records and the texts of both editions.
2. **Find the official places.** The change brief joins each change with the document that prints it. If no passage gives a reason, the reason stays open.
3. **Build.** Code puts the answer together from the values, the texts and the approved sentences, in short statements of fixed forms. For the prepared questions the author approved the sentences one by one. For the other 170 positions the author approved sentences and forms for groups of positions, and code proves for each answer again why a sentence belongs to the position. Where evidence or an approval is missing, a fixed notice stands ([evidence, in German](docs/evidence/2026-12-20-evidence-answer.md)).
4. **Search beside it.** The simple search ranks ten passages of the commentary by keywords and by meaning, and the page says which of the shown sentences were among them. With «Agent» a model decides whether to search again, at most twice; it writes no sentence. With «Modell ordnet» a model may reorder sentences of the same position and role; code refuses anything but the same sentences in another order. At 135 of the 174 positions there is something to order, and at the ten lowered analyses no model is asked. Both were measured on the prepared questions only.

[![The comparison arm: code prepares facts and at most five passages, a model writes single statements and may search again, then five checks follow in a fixed order, code checks, source check, numbers and places, second check, attribution. A statement is shown with its source, or withheld with the reason and without its wording](docs/diagrams/comparison-arm.svg)](docs/diagrams/comparison-arm.svg)

*The comparison arm, where a model writes the answer.* The model gets the verified facts and the first passages. One attempt has at most two searches and three model calls, each booked before it is sent. On the Claude API route a question whose answer was lost to the output limit is asked a second time. Code then holds each statement against the brief. The source check reads the remaining ones against their passages, and the second check reads only what the source check released. What code confirms by the official facts needs no model; every other statement is shown only when both checks confirm it. The limits from which a model's score counts as support were chosen on judged development examples, one per model; whether a score of 0.9 is right in nine of ten cases was not examined ([evidence](docs/evidence/2026-12-14-claim-verifier-calibration.md)). Below each shown statement that cites a passage, code says where the cited section names the position asked about, or that it does not find it there; that line is about the source and confirms nothing ([evidence](docs/evidence/2026-12-26-position-link.md)).

### How the judges were measured (Z4)

[![Two panels for four judge models. Agreement with the author's ratings of 20 answers, Cohen's kappa: 0.69 for gpt-6.2-astra, 0.41, 0.26 and 0.13 for the others, with the limit at 0.6. Answers with a planted error that a judge accepted at least in part: 2 of 20, 0 of 17, 4 of 20 and 4 of 20](docs/diagrams/measurement-judges.svg)](docs/evidence/2026-12-11-z4-primary-run.md)

In the evaluation Z4 a model answered 20 frozen questions in three variants, and four other models judged the answers. The judges are measured against the author's ratings. A specialist with tariff experience rated the same 20 answers blind: 14 of 20 verdicts are the same, Cohen's kappa 0.45 (agreement beyond chance; 1 is full agreement). More charts stand in [chapter 10](docs/architecture/10-quality-and-evaluation.md).

A LoRA fine-tuning experiment on the local model (ADR-034, evidence on data set [V1](docs/evidence/2026-12-03-z3-change-extractor.md) and on the hand-corrected [V2](docs/evidence/2026-12-23-z3-dataset-v2.md)) and an OCR diagnostic are not part of the product path.

## Tests

The suites need no key, no model and no database server. The one of the Change Analyst needs `pdftotext` from poppler. In this folder:

```bash
export UV_PYTHON=3.14
(cd services/ingestion && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/serving && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/mcp && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/intelligence && uv sync --frozen --extra dev && uv run --no-sync pytest)
scripts/analyst python -m pytest tools/commentary_rag -n 4 --dist loadfile -q
(cd apps/tarifguard && npm ci && npx playwright install chromium && npm test)
```

On Linux the browser needs `npx playwright install --with-deps chromium`. Results of CI run 52113809779 on `main`, commit `65c709c2`, 27 December 2026 (Ubuntu 26.04, Python 3.14, Node.js 22.24):

| Suite | Result |
|---|---|
| `services/ingestion` | 375 passed, 4 skipped |
| `services/serving` | 125 passed, 2 skipped |
| `services/mcp` | 17 passed |
| `services/intelligence` | 63 passed |
| `tools/commentary_rag` (Change Analyst), in three parts | 6447 passed, none skipped |
| `apps/tarifguard`, unit tests (Vitest) | 760 passed in 41 files |
| `apps/tarifguard`, browser tests (Playwright), in four parts | 221 passed, 28 skipped |
| the same database code against PostgreSQL 16 with pgvector | 130 passed, none skipped |

The skipped Python tests need a PostgreSQL server; the skipped browser tests compare pixels with an original that is not committed or take screenshots. CI also checks code style, looks for secrets and scans the packages for known vulnerabilities; which of those in `npm` packages stay, and why, stands in [`apps/tarifguard/SECURITY.md`](apps/tarifguard/SECURITY.md).

## Evaluation

**What the results mean for using the page.** On the product page a second program checked the values, the wording and the places of all 174 answers. Whether an answer is complete and useful was judged on a chosen sample only, by the author, so read the original where it matters. On the comparison arm a shown statement can go further than its source. The weakest results are the reasons the import links to a change (3 of 8 confirmed), the second check on the local route, which misses one of its rules, and the agent, which found more passages but changed no answer.

Each row has its own cases and is not added to another. luna, astra, jev and carbon are short for the judge models named under [Models used](#models-used). Many evidence pages are in German.

| What, and where it runs | Measured on | Result | Limit | Page |
|---|---|---|---|---|
| **Product page** | | | | |
| Answers built by code | all 174 positions and both pairs, read again by a second program that shares no code with the answer | 174 of 174 answers and both pairs agree; 73 of 73 answers spoiled on purpose were noticed; 71 of 71 changed inputs took the statement away | shows that values, wording and places are right, not that an answer is complete or useful | [evidence](docs/evidence/2026-12-25-second-round-fixes.md) |
| The six prepared answers | the author, 24 December | correct 6 of 6, complete 4 of 4, useful 4 of 4 | one rater, who wrote the system and approved the sentences | [evidence](docs/evidence/2026-12-26-product-answers/README.md) |
| A chosen sample of the 174 | the author, 25 December, three rounds with corrections between them; correct, complete, useful | round 1: 19, 16 and 14 of 20. Round 2: the same 20 with 20, 15 and 20 of 20, five new ones with 5, 0 and 5 of 5. Round 3: the ten incomplete ones 10 of 10, two others 2 of 2, five new ones 5 of 5 and 1314.00 1 of 1, each on all three | chosen on purpose, the same rater: says nothing about all 174; rounds are not added up | [evidence](docs/evidence/2026-12-26-product-answers/README.md) |
| Answers of 20 December | 8 answers: two questions, each shown four times with the same content | complete 8 of 8; lines backed by their source 96 of 96; lines that fit the question 92 of 112 | one rater, not blinded; an earlier layout | [evidence](docs/evidence/2026-12-20-agent-live/README.md) |
| The prepared answers, judged again after each change | the author, 21 to 27 December | 21 December: useful 6 of 6, complete 3 of 6. After added sentences complete 1 of 3, then 1 of 2, then 2 of 2, but useful 0 of 2, because the result was hard to find. With the result first 2 of 2 on both; the pair with folded sentences 1 of 1 on both | later judgements made knowing the change; they replace no earlier one | [ratings, entries 21 to 23, 26 to 28 and 46](docs/evidence/human-ratings.md) |
| «Agent», Claude API route | six questions, 18 runs, 21 December | found 25 of 27 sentences the simple search had left open (nine gaps in three rounds); the answer stayed the same in every run | six development questions; it also searched where nothing was missing | [evidence](docs/evidence/2026-12-21-search-ways/README.md) |
| «Agent», local route | the same questions, 18 runs per model | the model of 21 December found 0 of 27; today's model found 24 of 81 other gaps on 24 December; the answer stayed the same in every run | the two days had different approved sentences | [21 December](docs/evidence/2026-12-21-search-ways/README.md), [24 December](docs/evidence/2026-12-24-local-model-switch.md) |
| «Modell ordnet» | three blind comparisons with the fixed order | the model's order read better in 2 of 3, the fixed one in 1; a usable order came in 4 of 6 requests, with Claude in 3 of 3 and with the local model in 1 of 3 | one rater, who ticked in 2 of the 3 that one version looked familiar; the fixed order stays the default | [evidence](docs/evidence/2026-12-26-model-order/README.md) |
| Time of a look-up | twelve tasks, six by hand and six on the product page, one person, who built it | less time with TarifHub in five of six pairs; all twelve answers right | single times only; a first run was discarded after its times were seen | [evidence](docs/evidence/2026-12-26-lookup-time.md) |
| **Search and import** | | | | |
| Phase 2, retrieval | Recall@5 and MRR@5 of BM25, dense (e5) and hybrid, on 8 development cases; Recall@5, the share of the evidence among the first five hits, counts the six with evidence; MRR@5 says how far up the first hit stands | hybrid with edition filter: Recall@5 0.667 → 0.833, MRR@5 0.667 → 0.722 after one correction | the same cases had led to the correction | [retrieval](docs/evidence/2026-11-14-commentary-retrieval.md), [generation](docs/evidence/2026-11-15-commentary-generation.md) |
| Search, second measurement | 76 questions in 39 sections of six commentaries, frozen before the first search; a question counts only when every sentence the author marked is found | among the first five and the first ten hits: keywords alone 68 and 73, today's search 73 and 74, with a reranker 74 and 74. By the rule fixed before, none is clearly better, so the search stays | today's search left only three questions open, so none could have become clearly better; every question began as a model's text; one rater; measures the finding, not the answer | [evidence](docs/evidence/2026-12-25-search-questions/README.md) |
| What the simple search alone would show | the 1117 approved sentences of the 174 answers | 521 were among its first ten passages, 596 were not; that is why approvals and not the search decide what is shown | 528 of the 596 are the same four sentences at 132 positions, no independent cases | [evidence](docs/evidence/2026-12-25-second-round-fixes.md) |
| Section reader of the import, local model | ten changes, judged by the author | as a reason it shows 8 sentences, 3 confirmed, and 3 of the 10 reasons the author found; as a description 7 of 9 and 7 of 10 | one rater, not blinded; shown on the comparison arm as «Grund laut Modell», not used by the product page | [evidence](docs/evidence/2026-12-24-section-reader.md) |
| **Comparison arm** | | | | |
| Answers of 20 December | 4 answers, two per route | complete 2 of 4; lines backed by their source 26 of 26; lines that fit the question 24 of 28 | one run each, one rater, not blinded | [evidence](docs/evidence/2026-12-20-agent-live/README.md) |
| Statements that passed every check | 71 shown statements on six selections of positions, 19 December | 35 of 71 not fully supported; the reason why code builds the answer of the product page | development; one rater; withheld statements not judged | [ratings, entry 14](docs/evidence/human-ratings.md) |
| Second check, Claude API route | two sheets of judged statements, 17 December | the only one of four variants that failed none of five rules fixed before | the sheets on which it was chosen | [evidence](docs/evidence/2026-12-17-judge-v2-evaluation.md) |
| Second check, local route | 45 statements judged blind, 24 December, three passes | misses one rule: of 7 only partly supported statements it released 2, 1 and 2, where a quarter is allowed. Holds the other: 0 of 33 supported ones withheld. Statements shown that go further than their passages: 7 of 36 with the first check alone, 2 of 31, 1 of 30 and 2 of 31 with both | one rater, one change of edition; it stays on by the author's decision | [evidence](docs/evidence/2026-12-24-local-model-switch.md) |
| False reasons | 40 constructed false reasons and 11 controls, three passes | accepted by all checks together 0 of 40 in each pass, by luna alone 1, 1 and 1, by astra alone 0, 1 and 2, by code alone 36; 2 of the 11 controls withheld | constructed, one change, one rater; code still does not check a reason | [evidence](docs/evidence/2026-12-25-causal-judges.md) |
| Reversed meaning | 20 true sentences per route, each turned round by one edit, three passes | shown 0, 0 and 0 of 20 on both routes; true ones withheld 3, 3 and 5 of 17 on the Claude API route, 2, 2 and 2 of 15 on the local one | constructed; no model is told the position asked about ([why](docs/evidence/2026-12-26-position-link.md#limits)) | [evidence](docs/evidence/2026-12-26-reversed-meaning.md) |
| The same rater twice | 32 statements judged again after a week | 23 of 32 the same, where the rule asked for 28, so smaller differences between judge models are not interpreted | the second sheet showed more than the first | [evidence](docs/evidence/2026-12-26-forty-sentences/README.md) |
| Local model since 24 December | 32 questions and four limits fixed before | all four held: 31 of 32 with a valid answer, the slowest of 40 warm runs 110.5 s of 300 allowed, no growth of swap memory, the six prepared answers unchanged. Median 54.2 s here, 12.8 s for a step of «Agent» on the product page | one computer; whether it writes better supported statements than the model before was not measured | [evidence](docs/evidence/2026-12-24-local-model-switch.md) |
| **Research runs, not the product** | | | | |
| Phase 3, agent | fixed top 5, fixed top 10 and the evidence agent on 6 frozen cases, rated blind | overall "yes": agent 5 of 5, top 10 4 of 5, top 5 3 of 5 | one run per cell, one rater; the sixth case is reported apart | [comparison](docs/evidence/2026-11-21-phase3-E-comparison.md), ADR-026 |
| Phase 4, coverage | an explicit coverage decision of the agent, one live repetition over 19 cases | three conditions solve 18 of 19 each | the planned main result was not demonstrated, closed as exploratory | [offline](docs/evidence/2026-11-25-phase4-coverage-decision-offline.md), [books](docs/evidence/2026-11-26-phase4-repetition-books-offline.md), ADR-027, ADR-028 |
| Z3, LoRA extractor | base model against three LoRA seeds (exploratory), 17 development gold entries; data set V1 with 132 derived labels, V2 with the 129 the author kept after checking them all | V1: the three seeds find 2, 0 and 1 of 17; V2: 0, 7 and 10 of 17; the base model 0 under the frozen contract. V2 against V1 by the rule frozen before the training: not decidable, because one seed got worse. H2 is not decidable on this material | development sentences only; H2 is the hypothesis that a trained adapter extracts better than the base model | [V1](docs/evidence/2026-12-03-z3-change-extractor.md), [V2](docs/evidence/2026-12-23-z3-dataset-v2.md), ADR-034 |
| Z4 and Z5, judges | three answer variants on 20 frozen questions, scored by four judges against a human reference | run on 9 to 11 December 2026: only `gpt-6.2-astra` meets the thresholds (kappa 0.69 against the human reference, 0.36 against the second person, no `ja` to 20 planted errors); by its verdicts B 19, A 18, C 16 `ja` of 20 | no demonstrated difference (judges measured against one rater, 20 answers, five families; a second person gave the same verdict on 14 of the 20, kappa 0.45) | [evidence](docs/evidence/2026-12-11-z4-primary-run.md), [second rating](docs/evidence/2026-12-26-second-rating/README.md), [plan](tools/commentary_rag/z4/README.md), ADR-036 |
| Z6, operation | cost, tokens, latency and traces of the Change Analyst, with Z4 and Z5; four runs of 26 December call by call | executed notebook with its data; every output names its origin and exact model | the four runs compare no routes | [notebook](notebooks/z6-change-analyst/README.md), [four runs](docs/evidence/2026-12-26-model-traces/README.md) |

These are observations on a few cases checked by one person, 40 answers of Z4 also by a second, not estimates for other questions. The author's own ratings, with one entry by the specialist, stand in the [inventory of ratings](docs/evidence/human-ratings.md) (German).

**Not evaluated:** whether all 174 answers are complete and useful; «Agent» and «Modell ordnet» beyond the prepared questions; another pair of editions. In the project work the field proposals of the inherited base were not evaluated either, and the semantic search over the tariff records was not measured again. All limits: [chapter 11](docs/architecture/11-risks-and-limits.md) and the [limitations of the commentary tool](tools/commentary_rag/README.md#limitations).

## Documentation

- **Start here:** [`docs/index.md`](docs/index.md), the page to open in the file view of a repository; it leads to every other page
- **[Architecture](docs/architecture/README.md)** in twelve chapters, from the [introduction and goals](docs/architecture/01-introduction-and-goals.md) to the [glossary](docs/architecture/12-glossary.md); which concepts of the module the project uses stands in [chapter 1](docs/architecture/01-introduction-and-goals.md#concepts-of-the-module-in-this-project)
- **The way here:** [journey](docs/journey.md), the course of the project
- **Research:** [open problems](docs/method/research-on-open-problems.md), what the literature and two other models say about the weak points, and what was decided
- **Decisions:** the [register](docs/adr/README.md) lists ADR-020, ADR-021 and ADR-023 to ADR-037 of the project work, and [chapter 9](docs/architecture/09-architecture-decisions.md) tells them by step; ADR-001 to ADR-019 of the inherited base and ADR-022 are only on GitHub
- **Evidence:** the [records](docs/evidence/README.md), one page per run or check. Dated records keep the commands of their day, so some no longer run on today's state
- **Commands and reference:** [`docs/agents/change-analyst.md`](docs/agents/change-analyst.md) and [`tools/commentary_rag/README.md`](tools/commentary_rag/README.md); [`AGENTS.md`](AGENTS.md) holds the working rules
- **Website:** <https://erhanuenlue.github.io/tarifhub/>, built from `docs/` on GitHub

To read the website on your own computer, run this and open <http://127.0.0.1:8008>:

```bash
uvx --python 3.14 --from "mkdocs<2" --with "mkdocs-material>=9,<10" --with "mkdocs-enumerate-headings-plugin<1" mkdocs serve -f docs/mkdocs.yml -a 127.0.0.1:8008
```

## Scope and licence

The console is a small demonstration without a login and without patient data. It is no billing system, and an answer is no legal advice. The import covers two public BAG lists, the Analysenliste and the Spezialitätenliste (medicines); the Change Analyst covers the Analysenliste. The tariffs for medical services, TARMED and TARDOC, are not covered.

[MIT](LICENSE) © Erhan Ünlü. The licence does not cover the files of the BAG in `data/raw/`, which are unchanged copies of official documents.
