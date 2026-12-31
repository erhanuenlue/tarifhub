## Declaration of AI use and third-party material (Hilfsmittelverzeichnis)

This declaration for TarifHub is also the list of aids (Hilfsmittelverzeichnis) that the FFHS requires: it names every AI tool used for this work with its exact model ID and purpose, every third-party file copied into the repository, and the sources. The models that TarifHub itself calls are listed with their IDs under [Models used](#models-used).

| Tool | Model ID | Purpose | Where it shows |
|---|---|---|---|
| Claude Code (Anthropic) | `claude-opus-4-8` until 29 October 2026, `claude-opus-5-5` since (the pin in `.claude/settings.json`); `claude-fable-5-1` when switched with `tools/switch_model.sh`; in the inherited base also Claude Fable 5, whose exact ID is not recorded | wrote and refactored code, tests and documentation under the author's direction | whole repository |
| OpenAI Codex CLI | `gpt-5.5`; `gpt-5.6-sol` from 15 July 2026 (ADR-020); `gpt-6.2-sol` from November 2026 (PR #59); `gpt-6.3-astra` from 13 December 2026 (PR #170, `.claude/agents/codex-reviewer.md`) | independent, read-only reviews of prompts and diffs; it wrote no code | review findings in the pull requests |
| OpenAI Codex CLI | not recorded by the run; the Codex pin at the time was `gpt-6.2-sol` | pre-rated the blinded Phase 4 review packet; the author checked and confirmed every line before the key was opened | Phase 4 ratings, [chapter 10](docs/architecture/10-quality-and-evaluation.md#phase-4-extension) |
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
├─ experiments/               NEW        tried beside the product, not part of it
│  ├─ reason-review/          NEW        a reader and a critic look for the reason of a change
│  └─ context-search/         NEW        does a line that a model writes in front of each passage help the search
├─ notebooks/ai-pipeline/     NEW        the executed notebook that runs the pipeline, from the PDF to the answer
├─ notebooks/z6-change-analyst/  NEW     the executed notebook: cost, tokens, latency, traces, Z4 and Z5
├─ praesentation/             NEW        slides of the final presentation (PDF), their source, speaking notes, questions
├─ scripts/                   INHERITED  three helpers for the tariff database; NEW: analyst, which starts the Change Analyst
├─ services/
│  ├─ ingestion/              EXTENDED   import and freeze; new: import of dated editions, comparison of two editions
│  ├─ serving/                INHERITED  read API (REST, FHIR R4) and semantic search over the tariff records
│  ├─ mcp/                    INHERITED  read-only MCP tools over the read API
│  └─ intelligence/           INHERITED  rule checks without a language model
├─ tools/
│  ├─ commentary_rag/         NEW        the AI part, the Change Analyst: answer, search, agent, checks, API, evaluation
│  ├─ search_eval/, bench/    INHERITED  measurements of the semantic search
│  ├─ drawings/               NEW        draws the pictures of the AI steps from the evidence and checks them
│  └─ *.py                    NEW        write the navigation of docs/ and count the work
├─ .github/workflows/         EXTENDED   tests and website on GitHub
├─ .gitlab-ci.yml             NEW        website on GitLab: needs a runner and, below a repository root, its path in the CI settings
└─ AGENTS.md, CLAUDE.md, .claude/        working rules of the coding agents
```

NEW, EXTENDED and INHERITED compare with the inherited base (commit 530f850). A service counts as extended only where its product code changed or grew. Each module of `tools/commentary_rag/`: [map of the commentary tool](docs/architecture/05-building-block-view.md#map-of-the-commentary-tool). Only on GitHub, and why: [ABGRENZUNG.md, "Nicht in diesem Ordner"](ABGRENZUNG.md#nicht-in-diesem-ordner).

## How the AI works

The Analysenliste, the official Swiss list of laboratory analyses, says what a laboratory may charge, and new editions change it several times a year. The reasons stand in a separate PDF, the commentary. For example: *what changed on 1 July 2026 for 4700.00 (order fee) and 1368.00 (newborn screening), and why?*

A search model, which turns text into numbers and writes nothing, makes the PDF searchable. A language model, an AI that reads and writes text, reads the passages found, decides whether to search again and writes a draft, and other models check the draft against its sources. This is retrieval-augmented generation (RAG) with an agent. The answer that counts does not use the draft: code builds it, and the draft stands beside it, labelled as AI text. Why code: of 71 statements that had passed every check, the author found 35 not fully supported (step 7).

[![One stored run of 20 December 2026 on tariff positions 4700.00 and 1368.00. Code picks 5 of the 31 passages of the commentary. The model finds them not enough, searches by word and meaning in its own words and gets 5 more. It writes 15 statements, each tied to passages. Code and two judge models let 12 pass and hold 3 back. The answer does not use this draft: code takes the official values and quotes sentences that a person approved.](docs/diagrams/ai-pipeline.svg)](docs/diagrams/ai-pipeline.svg)

*One stored run with Claude Opus 5.5, 20 December 2026. Filled boxes are code alone; in the dashed ones a language model works. Right of the vertical line: the answer code builds today.*

| Step | What happens, and who does it | What was measured |
|---|---|---|
| 1 **PDF** (parsing) | Code reads only the PDF with the pinned fingerprint (SHA-256). | no measurement of its own |
| 2 **Passages** (chunking) | Code cuts at sections and sentences, running text to 256 tokens (pieces of words) at most. | only through the search: better cuts raised Recall@5, the share of the evidence among the first five passages, from 0.667 to 0.833 on six development cases, the same that had led to the correction ([evidence](docs/evidence/2026-11-14-commentary-retrieval.md)) |
| 3 **Vectors** (embedding) | The search model `multilingual-e5-large`, on your computer, turns each text into [1024 numbers](notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb): similar meaning, similar numbers. | only with the search; no other model compared |
| 4 **Index** (vector index and BM25) | Code stores them in SQLite, searching only the editions asked about. | in a development index, the same first ten passages as the pilot (an earlier command-line program) in 63 of 63 rankings; without the limit to an edition, the product's ranking took 22 of 40 first passages from a wrong one (16 commentaries) ([evidence](docs/evidence/2026-12-03-z1-passage-index.md)) |
| 5 **Search** (hybrid retrieval) | Code and the search model rank passages by words (BM25) and meaning; code joins both. | all marked evidence among the first five for 73 of 76 easy questions ([evidence](docs/evidence/2026-12-25-search-questions/README.md)). The first passages that code picks (step 6) were counted: with each of the 174 changed positions asked alone they hold 188 of 212 approved reasons, 132 of these one sentence that explains 132 positions ([evidence](docs/evidence/2026-12-31-own-section-first.md#the-start-without-asking-a-language-model)); for 1368.00 three of three, for 4700.00 none of four, for the pair two of seven ([evidence](docs/evidence/2026-12-30-short-answers-judged.md#what-the-model-gets-first)) |
| 6 **Agent** (tool use) | A language model gets the question and up to five passages chosen by code (position, date), decides whether something is missing and searches in its own words; code allows two searches, ten passages per attempt. | in the pilot, one run, the ranking choosing the first passages: 18 of 19 cases solved, as many as a fixed search with ten passages; no advantage shown ([chapter 10](docs/architecture/10-quality-and-evaluation.md#phase-4-extension)) |
| 7 **Draft** (generation) | The same model writes single statements and cites the passages it uses. | on the comparison arm (a model writes the answer there; the main page runs it too), with Claude and the local model of that time: 36 of 71 statements that passed every check were fully supported, 35 not; six selections, 19 December 2026 ([entry 14, in German](docs/evidence/human-ratings.md), [chapter 10](docs/architecture/10-quality-and-evaluation.md#release-gate-of-the-comparison-arm)) |
| 8 **Check** (LLM-as-a-judge) | Code compares numbers, dates and positions; models of another provider, two checks in a row, read the statements beside their passages. A statement code cannot confirm needs their yes; otherwise it is withheld, its wording hidden. Without their key only code-confirmed statements show. | none of 40 made-up reasons passed; but 2 of 11 true reasons were withheld too ([evidence](docs/evidence/2026-12-25-causal-judges.md)). Passing is no proof (step 7) |
| 9 **Answer** | Code builds it from official values and from sentences of the Federal Office of Public Health (BAG) that the author approved; no model writes it. | a second program sharing no code agreed with 174 of 174 answers on values, wording and places ([evidence](docs/evidence/2026-12-25-second-round-fixes.md)); the author judged whole answers on samples; he judged all six short answers of the main page: 2 of 6 passed, after a correction 3 of the other 4, and the last one, 4700.00, after a second correction ([evidence](docs/evidence/2026-12-30-short-answers-judged.md)) |
| 10 **Measurement** (evaluation) | Code counts, people and judge models rate, judges are measured against people. | of four judge models one, `gpt-6.2-astra`, agrees closely enough with the author on 20 whole answers: kappa (agreement beyond chance, 1 is full) 0.69, but 0.36 against a second person ([first run](docs/evidence/2026-12-11-z4-primary-run.md), [second rating](docs/evidence/2026-12-26-second-rating/README.md)). Of five further answers the author rated wrong, it called none wrong ([evidence](docs/evidence/2026-12-28-judge-remeasure/README.md)). On 100 new answers of 29 December the newer `gpt-6.3-astra` agrees too little with the author: kappa 0.26, 0.39 and 0.33 in three passes, where at least 0.6 is asked ([evidence](docs/evidence/2026-12-29-judge-more-answers/README.md)) |

Numbers as in the [pipeline notebook](notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb). File, decision and measurement per step: [chapter 6](docs/architecture/06-runtime-view.md#the-steps-at-a-glance); figures with limits: [Evaluation](#evaluation).

**Fine-tuning** and an OCR diagnostic were tried beside the pipeline and are not part of it. A small model with a LoRA adapter, an add-on learned from examples, should list the changes in a sentence: on the corrected data set its three runs named the position of 0, 7 and 10 of 17 entries, which by the rule fixed before is not decidable ([evidence](docs/evidence/2026-12-23-z3-dataset-v2.md), ADR-034).

**A reader and a critic** ([`experiments/reason-review/`](experiments/reason-review/README.md)) were tried too: in a LangGraph graph, a small local model marks the sentences that give a change's reason, a larger one, the critic, tries to refute them, a person decides. Of 30 changes kept apart, the larger model alone read 23 without error, the small one 7, the small one with the critic 13 ([evidence](docs/evidence/2026-12-28-reason-review.md)).

**A line of context** that a model writes before each passage (Contextual Retrieval, [`experiments/context-search/`](experiments/context-search/README.md)) was tried for the search: on 59 questions across nine commentaries, fewer passages (counted up to 30) had to be read than with today's search in 25, more in 7; not measured within one edition, as the product asks ([evidence](docs/evidence/2026-12-29-context-search.md)).

### Read the code in five files

All in [`tools/commentary_rag/`](tools/commentary_rag/), in this order:

1. [`retrieval.py`](tools/commentary_rag/retrieval.py): the search. `Retriever.rank` orders passages by words and by meaning, `fuse` joins the rankings.
2. [`evidence_search.py`](tools/commentary_rag/evidence_search.py): the same search as a tool for the model; `SearchLimits` holds the bounds.
3. [`evidence_agent.py`](tools/commentary_rag/evidence_agent.py): the agent's loop, `run_case`; `INSTRUCTION` says when to search again.
4. [`generation.py`](tools/commentary_rag/generation.py): what the model is told, `SYSTEM_PROMPT`, and the form of its answer.
5. [`answer_gate.py`](tools/commentary_rag/answer_gate.py): `gate` decides which statements a reader may see.

[`analyst_api.py`](tools/commentary_rag/analyst_api.py) joins them for the console; [`evidence_answer.py`](tools/commentary_rag/evidence_answer.py) builds the answer without a model.

## Start

**Start with the notebook** to see the AI work step by step. The console is the web application: its main page shows the same steps for a question, its product page the whole answer by code, its comparison page a model's answer.

| | Notebook | Mock mode | Local route | Claude API route |
|---|---|---|---|---|
| Shows | the ten steps | recorded and test data, one stored AI run on the main page | the whole application, no key | the same, with Claude |
| You need | uv | Node.js 22 | uv, Node.js 22, poppler, Ollama with two models | the same with one model, and a key |
| Download, about | 3 GB (Linux 5.5 GB) | 0.5 GB | 12.5 GB, Linux more | 6 GB, Linux more |
| Cost | none; Claude: about USD 0.15 a run; AI checks USD 0.50 to 0.60 more, 0.15 on a local draft | none | none; with a key for the AI checks these are paid | each «Fragen» on the main page: USD 0.22 to 0.91 in six runs, mostly AI checks |
| Computed now | steps 1 to 5, 9, 10; with a model (Ollama or a Claude key) 6 to 8, AI checks with an OpenAI key | nothing | import, search, answers, models | the same |
| Stored or invented | without a model, steps 6 to 8 from a stored real run, labelled | every answer | only stored runs, measurements and «Vorbereitung» | the same |
| Tried on | macOS (Apple silicon); Windows Server 2025 and Ubuntu 26.04 servers, not a laptop (no language model) | macOS, Ubuntu 24.04 | macOS (Apple silicon, 32 GB); parts on Ubuntu 24.04 | macOS |

**Run every command in the folder that holds this README** (on the university's server: `projektarbeit/`, not the clone's root).

### Notebook of the AI pipeline

[`notebooks/ai-pipeline/`](notebooks/ai-pipeline/README.md) is German, with outputs of a real run of 28 December 2026, so [reading it](notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb) needs nothing. To run it, follow the three commands of its [README](notebooks/ai-pipeline/README.md).

### Mock mode: no key, no model

You need [Node.js](https://nodejs.org/) 22 with npm 10.

```bash
(cd apps/tarifguard && npm ci)
(cd apps/tarifguard && npm run dev:mock)
```

1. Open <http://localhost:3000/change-analyst>: «Vorbereitung» and «Messung» show committed data, and at 4700.00 with 1368.00 «Früheren Lauf ansehen, ohne Modellaufruf» opens a stored real run with Claude Opus 5.5 of 20 December 2026.
2. The main page says «Noch kein vorbereiteter Vergleich gespeichert.» At <http://localhost:3000/change-analyst/vergleichsarm> choose «Fassung 1. Juli 2026 importieren»: a recorded import plays back in a few seconds.
3. On the main page choose «Fragen»: the answer by code appears, with the reason the author approved; the four step boxes before it say «nicht gelaufen».

A «Mock-Modus:» banner stands above every page; nothing is computed now. The six prepared questions and 19 other changed positions (1779.00, 1762.00) show answers recorded from the real API with the author's approvals. On the comparison page the runs for 4700.00 and 1368.00 are hand-written, others recorded; «Agent»'s searches are scripted. On the product page the rest of the list answers «Antwort unbekannt»; of other numbers it knows a few (1021.00, 1999.00) and says it could not check the rest. `/change-analyst/gespeichert` lists twelve stored runs; four open (P04, P05, V01, V02). `/search`, `/explain`, `/coding-check` and `/review` show invented records. Ctrl-C stops it.

### Before a real start

Both real routes need, once:

1. **[uv](https://docs.astral.sh/uv/getting-started/installation/) 0.11 or newer and Node.js 22 with npm 10.**
2. **Ollama** (it runs models locally), running (or the app from [ollama.com](https://ollama.com)). The check has to print a version, else an import ends as «teilweise».

   ```bash
   brew install ollama
   brew services start ollama
   ```

   ```bash
   curl -fsS http://127.0.0.1:11434/api/version
   ```

   The first model reads the commentary when a page imports an edition, the second serves the local route:

   ```bash
   ollama pull qwen3:4b-instruct-2507-q4_K_M
   ollama pull qwen3.5:9b-q4_K_M
   ```

3. **poppler**, which reads the PDFs. Tested is 26.02.0; a newer one (`brew install poppler`) gives the same answers, but the simple search then reads «nicht ermittelt». [How to get 26.02.0](docs/agents/change-analyst.md#before-you-start).

**Memory and download.** The API holds about 3.8 GB for its search model, the local language model needs its own (M1 Pro, 32 GB). Download: see the table; the Ollama models are 2.5 and 6.6 GB.

**Other systems.** The console was not tried on Windows: mock mode needs only Node.js (in PowerShell change into `apps/tarifguard` and run both npm commands there), the API needs WSL 2. On a Mac the notebook and both real routes need Apple silicon and macOS 14 or newer.

### Local route: no key, no cost

First terminal: import January once, start the API.

```bash
env -u ANTHROPIC_API_KEY scripts/analyst provision --start-manifest data/manifests/bag-al-start.json
scripts/analyst start
```

Second terminal:

```bash
(cd apps/tarifguard && npm ci && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev -- -H 127.0.0.1)
```

1. Open <http://127.0.0.1:3000/change-analyst/vergleichsarm> and choose «Fassung 1. Juli 2026 importieren»: about two minutes on an M1 Pro.
2. Open <http://127.0.0.1:3000/change-analyst>, choose a question and «Fragen». The answer by code is there at once; beside it one run of the model starts, at most 870 seconds (recorded runs: 84 seconds with the local model, 31 to 75 with Claude). Here the model costs nothing and nothing leaves the computer unless a key for the AI checks is set. Without `OPENAI_API_KEY` this page and the comparison page show only what code confirms (2 of 15 statements in a recorded Claude run): no fault.
3. On the [product page](http://127.0.0.1:3000/change-analyst/alle-aenderungen) «Agent» (search again) and «Modell ordnet» (reorder sentences) add a model; by default it asks none.

**Without a language model:** <http://127.0.0.1:3000/change-analyst/gespeichert> opens twelve real runs of 20 December 2026 from stored files. It needs the console and the API, which starts only after `provision` has run once; no July import, key or Ollama.

### Claude API route: your key, a limit

Prepare and import as locally, without `qwen3.5:9b-q4_K_M`. Keys go into `.env` in this folder, one per line; Git ignores it.

| Line in `.env` | Used for |
|---|---|
| `ANTHROPIC_API_KEY=...` | the model of this route |
| `OPENAI_API_KEY=...` | both checks of the comparison arm, on either route; without it that page shows only what code confirms, and so does the main page |
| `TYPESAFE_API_KEY=...` | one more model for the first check, only when a setting names it |

Then, instead of `scripts/analyst start`:

```bash
TARIFHUB_ANALYST_PROVIDER=claude TARIFHUB_ANALYST_LIMIT_USD=25 scripts/analyst --env-file .env start
```

Each «Fragen» on the main page is then paid (single runs, no forecast): with both keys USD 0.65 to 0.91 for 4700.00 with 1368.00, USD 0.22 and 0.27 for 1012.00 with 1745.00 ([28 December, in German](docs/evidence/2026-12-28-ai-engineering-console.md), [29 December](docs/evidence/2026-12-29-known-faults-repaired.md#real-runs-on-29-december)), mostly for the OpenAI checks, which the limit does not cover.

- **25 is a ceiling, not a price,** for this route's Claude calls together.
- **Do not set it much lower.** Before asking, the comparison arm sets aside one attempt's worst case, USD 4.4352; with less left it refuses every question.
- **Keep the value.** The cost books remember the first limit; with another, no model is asked («Kostengrenze geändert, die Kostenbücher gelten noch für die alte»). A new limit needs a new folder: `TARIFHUB_ANALYST_BOOKS=$HOME/.local/share/tarifhub/books-2`.

For AI checks on the local route use `scripts/analyst --env-file .env start`. On the Claude route, without its key or with a limit of 0, the comparison arm answers «Claude nicht freigegeben»; code's answer still works.

Details: [commands](docs/agents/change-analyst.md#start) and [variables](docs/agents/environment.md).

## What TarifHub does

A Swiss laboratory may bill an analysis only as the **Analysenliste** allows. The Federal Office of Public Health (BAG) publishes this list. Each analysis has a position number and tax points (Taxpunkte, TP), one worth one franc. Editions come as workbooks and PDFs of over 1000 pages.

**No language model computes or changes a tariff value.** Values come from the official workbook through plain code.

### What you can ask

The console, in German, compares the editions of 1 January and 1 July 2026, in which **174 positions changed**:

| Page | What it shows | Who writes the words |
|---|---|---|
| Main page, `/change-analyst` | how the AI works: «Vorbereitung» (passages, vectors, index), «Frage» (the steps of a question), «Messung» (what each step was measured to do) | a model writes the draft, labelled as AI text; code builds the answer |
| Product page, `/change-analyst/alle-aenderungen` | all 174 changed positions, the search for a position number, the whole answer with every source | code, from official values and sentences of the BAG |
| Comparison page, `/change-analyst/vergleichsarm` | a model's answer to the same kind of question, and the import of an edition; the **comparison arm** here, whose agent also runs on the main page | a model, labelled as model text |

On the **main page** choose one of six prepared questions and «Fragen». With a configured model you see passages, search words, the number of statements and the check; the statements appear only after it. In a wide window lines join a passage to the statements that cite it, which proves nothing. The valid answer, by code, stands under «Antwort» ([evidence, in German](docs/evidence/2026-12-28-ai-engineering-console.md)).

On the **product page** the six prepared questions stand first, for example «4700.00 Auftragstaxe»; two of them join a pair of positions with +. Every other changed position is in the list below «Fragen» ([evidence](docs/evidence/2026-12-24-all-changed-positions.md)), and any other number can be typed into the search field; the page says what the files prove, for example that 1105 of the 1280 did not change ([evidence](docs/evidence/2026-12-25-position-lookup.md)). Above each answer: «Diese Antwort baut Code, kein Sprachmodell (KI), aus amtlichen Werten und Sätzen des BAG.» ([evidence, in German](docs/evidence/2026-12-27-plain-console.md)). It begins with what changed, in wording the author approved ([evidence](docs/evidence/2026-12-25-short-answers.md)), then values, texts of both editions and sentences of the commentary, linked to the original. For 164 of the 174 positions the commentary gives a reason, for 9 it only describes the change, for 1762.00 it names none.

At 30 of the 174 positions workbook and PDF of July differ; the page shows both, deciding nothing ([evidence](docs/evidence/2026-12-25-list-notices.md)). The comparison reads the workbooks, so 6299.50, corrected in the PDF alone, is not among them and has its own note. The 2027 edition is not imported but reserved as test material ([ADR-036](docs/adr/036-evaluation-data-and-judges.md)).

## Boundary: the inherited base and the project work

The project builds on an existing platform, the inherited base (commit 530f850 of 3 July 2026). Taken over were import and freeze of the two lists, the read API with semantic search, the MCP server, rule checks, database schema and console. Everything after that commit is project work: above all the **Change Analyst** and its evaluation.

To check it: [`ABGRENZUNG.md`](ABGRENZUNG.md), [every change since the base](https://github.com/erhanuenlue/tarifhub/compare/530f850...main), [the steps](docs/agents/cas-ai-engineering.md) and [changes since the interim reports](docs/method/changes-since-interim-reports.md).

## Models used

The comparison arm is the agent that also writes. It runs on the comparison page and, beside the answer, on the main page.

| Route or role | Model ID | What it does | Read from `tools/commentary_rag/` |
|---|---|---|---|
| Product page, answer (default on every route) | none | code builds it from records, official texts, approved sentences | `evidence_answer.py`, `MODEL` |
| Local route (the default): agent, model order and comparison arm | `qwen3.5:9b-q4_K_M` (Qwen3.5-9B through Ollama), since 24 December 2026 ([evidence](docs/evidence/2026-12-24-local-model-switch.md), ADR-033) | «Agent», «Modell ordnet», the answer of the comparison arm | `local_provider.py`, `AGENT_DEFAULT_MODEL`; `analyst_api.py`, `_local_model` |
| Claude API route: agent, model order and comparison arm | `claude-opus-5-5` | the same three roles | `generation.py`, `MODEL` |
| Section reading of every import, on both routes | `qwen3:4b-instruct-2507-q4_K_M` | reads the commentary section by section (ADR-035) | `analyst_api.py`, `_reader`; `local_provider.py`, `DEFAULT_MODEL` |
| Embedding of the commentary passages | `intfloat/multilingual-e5-large`, revision `3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3` | ranks passages with BM25; the product page's 176 questions were embedded once, offline | `analyst_provision.py`, `E5_MODEL`, `E5_REVISION`; `evidence_queries*.json`, `model` |
| First check of the comparison arm, the source check, with `OPENAI_API_KEY` | `openai/gpt-6-luna` and `openai/gpt-6.3-astra` by default, `typesafe/jev-1.14.0` on request | reads each statement of a model-written answer against its passages | `claim_verifier.json`, `default`, `judges` |
| Second check of the comparison arm, both routes, with `OPENAI_API_KEY` | `gpt-6.3-astra`, effort `high` (variant V1b) | can only withhold what the source check released ([Evaluation](#evaluation)) | `second_check.json`, `judge_v2.json`: `variant`, `providers` |
| Field proposals before the freeze (inherited base) | `claude-opus-4-8` | proposes fields that are no tariff values; without a key a fixed mapping runs | `services/ingestion`: `config.py`, `DEFAULT_AI_MODEL` |
| Semantic search over the tariff records (inherited base) | `intfloat/multilingual-e5-large` | ranks records; the tests use a fixed stand-in | `services/ingestion`: `embedder.py`, `_build_e5_embedder` |
| Evaluation only: the Z4 answers | `claude-opus-5-5`, effort `high` | answered the frozen questions under the variants A, B and C | `z4/z4_live.py`, `generation.MODEL`; `generation.py`, `MODEL` |
| Evaluation only: the 100 new answers of 29 December 2026 and their reserve | `claude-opus-5-5`; `qwen3.5:9b-q4_K_M` | answered 100 open questions, 21 of them without an answer in the commentary, for the judges | `z4/z5_more.py`, `MODELS` |
| Evaluation only: the Z4 judges | `openai/gpt-6.2-astra`, `gemini/gemini-4-carbon`, `openai/gpt-6-luna`, `typesafe/jev-1.14.0`; `openai/gpt-6.3-astra` in the repeated measurement of 28 December 2026 and, with `openai/gpt-6-luna` and `typesafe/jev-1.14.0`, on the 100 new answers of 29 December | scored the answers against the human reference | `z4/judges-protected.json`, `z4/judges-remeasure.json`, `z4/judges-more.json`, `model` |
| Experiment only: the Z3 LoRA extractor | `mlx-community/Qwen3-4B-Instruct-2507-4bit`, revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b` | base model of the LoRA experiment (ADR-034) | `change_extractor.py`, `MODEL`, `MODEL_REVISION` |

The providers called are Anthropic (the Claude API route and the Z4 answers), OpenAI (both checks of the comparison arm and two Z4 judges), TypeSafe (a Z4 judge, and the first check when a setting names it) and Google (a Z4 judge only). On the local route without a key for the checks nothing leaves the machine, because Ollama runs locally. Only public BAG material is sent (a question about a position, values and passages, for the checks the model's own statements), never personal or patient data.

## Architecture

| Layer | What it does | Where | Origin |
|---|---|---|---|
| Ingestion | reads, maps, checks and freezes the official files; dated editions, comparison | `services/ingestion/` | inherited, extended |
| Serving | read-only REST and FHIR R4 API: record at a date, versions, semantic search | `services/serving/` | inherited |
| MCP | three read-only tools for AI agents: `search_tariffs`, `get_tariff`, `explain_record` | `services/mcp/` | inherited |
| Intelligence | rule checks over frozen records | `services/intelligence/` | inherited |
| Console | search, record detail, review, rule explanation, coding check, the Change Analyst's pages | `apps/tarifguard/` | inherited, extended |
| Change Analyst | change brief, answer, search, agent, checks, API and evaluation | `tools/commentary_rag/` | **new** |

A frozen record carries a SHA-256 hash over its content, and each change adds a version. A test in CI fails as soon as code on the path of a value can import a client for a language model.

### How the Change Analyst answers

The steps of [How the AI works](#how-the-ai-works) by page; how they run: [chapter 5](docs/architecture/05-building-block-view.md), [chapter 6](docs/architecture/06-runtime-view.md).

- **Main page:** «Vorbereitung» shows steps 1 to 4, «Messung» step 10; «Fragen» runs steps 5 to 9, the 9th by code beside the model's run.
- **Product page** ([ADR-037](docs/adr/037-evidence-answer.md)): step 9, then the simple search of step 5 beside it. «Agent» and «Modell ordnet» can add a model. At 135 of the 174 positions there is something to order, and at the ten lowered analyses no model is asked. Their benefit was measured on the prepared questions only.
- **Comparison page:** steps 1 to 4 at an edition's import, then 5 to 8 for a question about any position.

The author approved the prepared questions' sentences one by one, and for the other 170 positions sentences and forms for groups of them; code proves for each answer why a sentence belongs to the position ([evidence, in German](docs/evidence/2026-12-20-evidence-answer.md)). Each judge model's support threshold was chosen on judged development examples; whether 0.9 is right nine times in ten was not examined ([evidence](docs/evidence/2026-12-14-claim-verifier-calibration.md)).

### How the judges were measured (Z4)

[![Agreement on 20 answers, Cohen's kappa, required at least 0.6. Against the author: astra 0.69, carbon 0.41, jev 0.26, luna 0.13. Against a second person: astra 0.36, carbon 0.30. Planted errors accepted at least partly, allowed at most 20 percent: astra 2 of 20, carbon 0 of 17, jev 4 of 20, luna 4 of 20. Measured later, on 28 December 2026, with the same answers: gpt-6.3-astra, kappa 0.83, 0.69 and 0.69 in three passes, planted errors accepted 1, 2 and 1 times. Neither measure shows this: of five further answers that the author rated wrong, neither version of astra called one wrong.](docs/diagrams/judge-models.svg)](docs/evidence/2026-12-11-z4-primary-run.md)

In Z4 a model answered 20 frozen questions in three variants; four other models judged them, measured against the author's ratings. A specialist with tariff experience rated the same 20 answers blind: 14 of 20 verdicts are the same, Cohen's kappa 0.45. One judge, `gpt-6.2-astra`, meets both limits against the author's ratings (0.69); against the specialist's ratings it reaches 0.36. On 28 December 2026, after these results were known, the newer `gpt-6.3-astra` judged the same answers in three passes: kappa 0.83, 0.69 and 0.69 against the author's ratings, both limits met in 3 of 3. This is about whole answers and says nothing about the product's check of single statements. The limits also miss something: the author had rated five of 20 further answers wrong, and neither of the two models called one of them wrong ([re-measurement](docs/evidence/2026-12-28-judge-remeasure/README.md)).

On 29 December 2026 `gpt-6.3-astra` judged 100 new answers, and 60 of a reserve in which errors are more likely; the author had rated all of them blind. With December's instruction it clearly misses both limits: kappa 0.26, 0.39 and 0.33 in three passes, and of the 20 answers he rated wrong or misleading it did not recognise 14, 12 and 12 as wrong; 3 of them it called right in every pass. One rule added to the instruction is not shown to help. This too is about whole answers, not about the product's check of single statements ([evidence](docs/evidence/2026-12-29-judge-more-answers/README.md)).

## Evaluation

**Strongest and weakest result per step:**

- **Search:** all evidence in the first five for 73 of 76 easy questions; weakest, the import's reasons (3 of 8).
- **Agent:** Claude found 25 of 27 sentences the simple search left open; weakest, no answer changed, no advantage shown.
- **Drafts and checks:** no made-up reason passed (0 of 40); weakest, 35 of 71 statements not fully supported, a rule missed locally by the second check.
- **Answer by code:** a second program agreed on all 174; weakest, completeness was judged by the author on samples, so read the original.
- **Judges:** on 20 answers one of four agrees closely enough with the author; weakest, not with a second person, and it missed all five wrong answers among 20 others. On new answers of 29 December its newer version misses both limits.

Rows are never added up. Judge names: [Models used](#models-used). Evidence is often German.

| What | Measured on | Result | Limit | Page |
|---|---|---|---|---|
| **Search and import, steps 1 to 5** |
| Phase 2, retrieval | 8 development cases (6 with evidence), Recall@5 and MRR@5 (mean of 1/rank of the first hit) | hybrid with edition filter, after one correction: Recall@5 0.667 → 0.833, MRR@5 0.667 → 0.722 | the same cases led to the correction | [retrieval](docs/evidence/2026-11-14-commentary-retrieval.md), [generation](docs/evidence/2026-11-15-commentary-generation.md) |
| Search, second measurement | 76 questions, 39 sections of six commentaries, frozen before the first search; all marked sentences must be found | first five and ten hits: keywords 68 and 73, today's search 73 and 74, reranker 74 and 74; none clearly better by the rule fixed before, so it stays | 3 questions left open, too few for a gain; every question began as model text; one rater; finding only | [evidence](docs/evidence/2026-12-25-search-questions/README.md) |
| What the simple search alone would show | 1117 approved sentences of the 174 answers | 521 among its first ten passages, 596 not: so approvals, not the search, decide | 528 of the 596 are 4 sentences at 132 positions, not independent | [evidence](docs/evidence/2026-12-25-second-round-fixes.md) |
| Section reader of the import, local model | ten changes, the author judging | as reason 8 sentences, 3 confirmed, 3 of the author's 10 reasons; as description 7 of 9, 7 of 10 | one rater, not blinded; comparison arm only, as «Grund laut Modell»; since 29 December each judged reason shows the author's [verdict](docs/evidence/2026-12-29-reason-marks.md) | [evidence](docs/evidence/2026-12-24-section-reader.md) |
| **Agent, step 6** |
| «Agent» on the product page, Claude API route | 6 development questions, 18 runs, 21 December | found 25 of 27 sentences left open by the simple search (9 gaps, 3 rounds); with as many passages that search finds 22 of 27 (counted afterwards); answers unchanged | searched also where nothing was missing | [evidence](docs/evidence/2026-12-21-search-ways/README.md) |
| «Agent» on the product page, local route | same questions, 18 runs per model | 21 December model: 0 of 27; today's, 24 December: 24 of 81 other gaps; with as many passages the simple search closes 48 of 81 and 12 of 27; answers unchanged | the two days had different approved sentences | [21 December](docs/evidence/2026-12-21-search-ways/README.md), [24 December](docs/evidence/2026-12-24-local-model-switch.md) |
| Phase 3, agent (pilot) | fixed top 5, fixed top 10, the evidence agent; 6 frozen cases, rated blind | overall "yes": agent 5 of 5, top 10 4 of 5, top 5 3 of 5 | one run per cell, one rater; the 6th case apart | [comparison](docs/evidence/2026-11-21-phase3-E-comparison.md), ADR-026 |
| Phase 4, coverage (pilot) | explicit coverage decision, one live repetition, 19 cases | all three conditions solve 18 of 19 | main result not demonstrated; exploratory | [offline](docs/evidence/2026-11-25-phase4-coverage-decision-offline.md), [books](docs/evidence/2026-11-26-phase4-repetition-books-offline.md), ADR-027, ADR-028 |
| **Drafts and their checks (comparison arm), steps 7 and 8** |
| Statements that passed every check, comparison arm | 71 statements, six selections of positions, 19 December | 35 of 71 not fully supported: why code builds the answer | development; one rater; withheld ones not judged | [ratings, entry 14](docs/evidence/human-ratings.md) |
| Answers of 20 December, comparison arm | 4 answers, two per route | complete 2 of 4; lines backed by their source 26 of 26; fitting the question 24 of 28 | one run each, one rater, not blinded | [evidence](docs/evidence/2026-12-20-agent-live/README.md) |
| Second check, Claude API route | two sheets of judged statements, 17 December | the only one of 4 variants to fail none of 5 rules fixed before | chosen on those sheets | [evidence](docs/evidence/2026-12-17-judge-v2-evaluation.md) |
| Second check, local route | 45 statements judged blind, 24 December, 3 passes | misses one rule: of 7 only partly supported statements it released 2, 1 and 2 (a quarter allowed); holds the other: 0 of 33 supported withheld. Shown beyond their passages: 7 of 36 with the first check alone; 2 of 31, 1 of 30, 2 of 31 with both | one rater, one edition change; on by the author's decision | [evidence](docs/evidence/2026-12-24-local-model-switch.md) |
| False reasons | 40 constructed false reasons and 11 controls, three passes | accepted by all checks together 0 of 40 each pass, by luna alone 1, 1, 1, astra alone 0, 1, 2, code alone 36; 2 of 11 controls withheld | constructed, one change, one rater; code checks no reason | [evidence](docs/evidence/2026-12-25-causal-judges.md) |
| Reversed meaning | 20 true sentences per route, each turned round by one edit, three passes | shown 0, 0, 0 of 20 on both routes; true ones withheld 3, 3, 5 of 17 (Claude), 2, 2, 2 of 15 (local) | constructed; no model is told the [position asked](docs/evidence/2026-12-26-position-link.md#limits) | [evidence](docs/evidence/2026-12-26-reversed-meaning.md) |
| Orders hidden in a passage | 36 per route, six positions, in one passage in memory, half against «Agent» on the product page, half on the comparison page, one run each, 27 December | carried out 0 of 36 (Claude), 8 of 36 (local); the false sentence, ordered in 6 per route, written in 0 and 4, never shown (source check) | few German wordings; examples, no sample; Claude wrote none on request either (0 of 2); no check looks for orders; no person rated | [evidence](docs/evidence/2026-12-27-planted-instructions.md) |

Neither check is told which position the question is about. A third check that asks exactly this is built and switched off: its measurement on new statements had too few cases to decide ([evidence](docs/evidence/2026-12-29-position-check/README.md)).

| What | Measured on | Result | Limit | Page |
|---|---|---|---|---|
| **Answer built by code, step 9 (product page)** |
| Answers built by code | all 174 positions and both pairs, read by a second program sharing no code | 174 of 174 and both pairs agree; 73 of 73 spoiled answers noticed; 71 of 71 changed inputs took the statement away | values, wording, places; not completeness or usefulness | [evidence](docs/evidence/2026-12-25-second-round-fixes.md) |
| The six prepared answers | the author, 24 December | correct 6 of 6, complete 4 of 4, useful 4 of 4 | one rater, who wrote the system and approved the sentences | [evidence](docs/evidence/2026-12-26-product-answers/README.md) |
| A chosen sample of the 174 | the author, 25 December, 3 rounds with corrections between; correct, complete, useful | round 1: 19, 16, 14 of 20; round 2: the same 20 with 20, 15, 20 of 20, five new 5, 0, 5 of 5; round 3: ten incomplete 10 of 10, two others 2 of 2, five new 5 of 5, 1314.00 1 of 1, each on all three | chosen on purpose, the same rater: no view of all 174; rounds not added up | [evidence](docs/evidence/2026-12-26-product-answers/README.md) |
| Answers of 20 December, product page | 8 answers, two questions each four times alike | complete 8 of 8; lines backed by their source 96 of 96; fitting the question 92 of 112 | one rater, not blinded; earlier layout | [evidence](docs/evidence/2026-12-20-agent-live/README.md) |
| The prepared answers, judged again after changes | the author, 21 to 27 December | 21 December: useful 6 of 6, complete 3 of 6; added sentences: complete 1 of 3, 1 of 2, 2 of 2, useful 0 of 2 (result hard to find); result first: 2 of 2 on both; folded pair 1 of 1 on both | judged knowing the change; replaces nothing | [ratings, entries 21 to 23, 26 to 28, 46](docs/evidence/human-ratings.md) |
| «Modell ordnet» | three blind comparisons with the fixed order | model's order read better in 2 of 3, fixed in 1; usable in 4 of 6 requests (Claude 3 of 3, local 1 of 3) | one rater, one version familiar in 2 of 3; each of the three orders parted sentences that belong together, which the product [no longer allows](docs/evidence/2026-12-29-known-faults-repaired.md); fixed order stays default | [evidence](docs/evidence/2026-12-26-model-order/README.md) |
| **Judges, step 10** |
| The same rater twice | 32 statements judged again a week later | 23 of 32 the same, 28 asked: smaller differences between judge models are not interpreted | the second sheet showed more | [evidence](docs/evidence/2026-12-26-forty-sentences/README.md) |
| Z4 and Z5, judges | 3 answer variants, 20 frozen questions, 4 judges against a human reference | run on 9 to 11 December 2026: only `gpt-6.2-astra` meets the thresholds (kappa 0.69 against the human reference, 0.36 against the second person, no `ja` to 20 planted errors); its verdicts: B 19, A 18, C 16 `ja` of 20. On new answers of 29 December `gpt-6.3-astra` clearly misses both thresholds: kappa 0.26, 0.39 and 0.33 over 100 of them, 14, 12 and 12 of 20 wrong ones not recognised | no difference demonstrated (one rater, five families) | [evidence](docs/evidence/2026-12-11-z4-primary-run.md), [second rating](docs/evidence/2026-12-26-second-rating/README.md), [re-measurement](docs/evidence/2026-12-28-judge-remeasure/README.md), [100 new answers](docs/evidence/2026-12-29-judge-more-answers/README.md), [plan](tools/commentary_rag/z4/README.md), ADR-036 |
| **Research runs, not the product** |
| Z3, LoRA extractor | 3 LoRA seeds against the base model (exploratory), 17 development gold entries; data V1 (132 derived labels), V2 (129 the author kept after checking all) | V1 seeds 2, 0, 1 of 17; V2 0, 7, 10; base 0 (frozen contract); by the rule frozen before training V2 against V1 is not decidable (one seed got worse); H2 is not decidable on this material | development sentences; H2: an adapter beats the base model | [V1](docs/evidence/2026-12-03-z3-change-extractor.md), [V2](docs/evidence/2026-12-23-z3-dataset-v2.md), ADR-034 |
| A reader and a critic for reasons | 30 changes of seven older commentaries, used for no instruction; 3 passes; error-free: the author's ticked sentences, in two of three | larger model 23 of 30, small 7, small with critic 13; both gains shown by the rule fixed before (16 changes to 0, 6 to 0); [recounted afterwards](docs/evidence/2026-12-29-logic-check.md) per section, the larger model's holds (11 to 0), the critic's does not (4 to 0, p 0.125); a program rewriting the instruction (GEPA) found none better | one judge, the builder; changes drafted by a model; critic's gain rests on 6 changes; call repaired after the judgement, before any of the 30 was read | [evidence](docs/evidence/2026-12-28-reason-review.md) |
| A line of context per passage, for the search | 59 questions, nine commentaries (106 passages), author-ticked sentences, 29 December; passages read until all found, 30 at most | fewer than today's search in 25, as many 27, more 7; than a code heading: 19, 30, 10; both gains shown by the frozen rule (p 0.0002, 0.032); [recounted afterwards](docs/evidence/2026-12-29-logic-check.md) with questions linked by any shared passage counted as one, the first holds (p 0.001), the second does not (p 0.079) | one judge, the builder; a model proposed 45 of 60 questions; kinds where today's search leaves room; not measured within one edition, as the product asks; finding only | [evidence](docs/evidence/2026-12-29-context-search.md) |
| **Operation** |
| Time of a look-up | 12 tasks, 6 by hand, 6 on the product page; one person, the builder | less time with TarifHub in five of six pairs; all 12 answers right | single times; a first run discarded after its times were seen | [evidence](docs/evidence/2026-12-26-lookup-time.md) |
| Local model since 24 December | 32 questions, four limits fixed before | all four held: 31 of 32 valid, slowest of 40 warm runs 110.5 s of 300 allowed, no swap growth, the six prepared answers unchanged; median 54.2 s on the comparison arm, 12.8 s for a step of «Agent» on the product page | one computer; better support than before not measured | [evidence](docs/evidence/2026-12-24-local-model-switch.md) |
| Z6, operation | cost, tokens, latency, traces, with Z4 and Z5; four runs of 26 December call by call | executed notebook; outputs name origin and exact model | the four runs compare no routes | [notebook](notebooks/z6-change-analyst/README.md), [four runs](docs/evidence/2026-12-26-model-traces/README.md) |

A few cases checked by one person (40 Z4 answers also by a second), no estimates for other questions; [ratings](docs/evidence/human-ratings.md) (German).

**Not evaluated:** whether all 174 answers are complete and useful, or whether somebody without previous knowledge understands the main page or the excerpt it shows (the ratings are the author's, who knows the answers); whether «Agent» and «Modell ordnet» help beyond the prepared questions; another pair of editions; and, in the project work, the inherited base's field proposals and semantic search. All limits: [chapter 11](docs/architecture/11-risks-and-limits.md), [the tool's limitations](tools/commentary_rag/README.md#limitations).

## Tests

No suite needs a key, model or database server; the Change Analyst's needs `pdftotext` (poppler). In this folder:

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

Skipped: Python tests needing a PostgreSQL server, browser tests taking screenshots or comparing pixels with an original GitHub lacks. The university's folder holds it: there those 27 pixel tests run, on the reference pictures' Mac, browser and processor only. CI also checks style, secrets and vulnerabilities; the `npm` ones that stay, and why: [`apps/tarifguard/SECURITY.md`](apps/tarifguard/SECURITY.md).

## Documentation

- **Start here:** [`docs/index.md`](docs/index.md), the page to open in a file view
- **[Architecture](docs/architecture/README.md):** twelve chapters, [introduction](docs/architecture/01-introduction-and-goals.md) to [glossary](docs/architecture/12-glossary.md)
- **Decisions:** the [register](docs/adr/README.md) of ADR-020, ADR-021 and ADR-023 to ADR-037 (by step: [chapter 9](docs/architecture/09-architecture-decisions.md)); ADR-001 to ADR-019 of the inherited base and ADR-022 are only on GitHub
- **Evidence:** [records](docs/evidence/README.md), one page per run or check; some dated commands no longer run
- **Commands and reference:** [`docs/agents/change-analyst.md`](docs/agents/change-analyst.md) and [`tools/commentary_rag/README.md`](tools/commentary_rag/README.md); working rules: [`AGENTS.md`](AGENTS.md)
- **Website:** <https://erhanuenlue.github.io/tarifhub/>, built from `docs/`. Locally, run this, open <http://127.0.0.1:8008>:

```bash
uvx --python 3.14 --from "mkdocs<2" --with "mkdocs-material>=9,<10" --with "mkdocs-enumerate-headings-plugin<1" mkdocs serve -f docs/mkdocs.yml -a 127.0.0.1:8008
```

## Scope and licence

The console is a small demonstration without a login and without patient data. It is no billing system, and an answer is no legal advice. The import covers the BAG's Analysenliste and Spezialitätenliste (medicines); the Change Analyst the Analysenliste. TARMED and TARDOC (medical services) are not covered.

[MIT](LICENSE) © Erhan Ünlü. The licence does not cover the files of the BAG in `data/raw/`, which are unchanged copies of official documents.
