# Deployment view

<!-- page-navigation-top:start -->

Previous: [6. Runtime view](06-runtime-view.md) · [Contents](../index.md) · Next: [8. Crosscutting concepts](08-crosscutting-concepts.md)

<!-- page-navigation-top:end -->

This chapter says where the Change Analyst runs, which programs have to be started, where they keep their data and what they need from outside. It tells the three ways to start the application, the notebook that runs the pipeline without it, and what a first start does. The commands themselves stand in one place, [Change Analyst: commands, section Start](../agents/change-analyst.md#start).

## Processes on one Mac

Everything runs on one computer, for one person, as ordinary programs started from a clone of the repository. There is no server elsewhere and no database service: the data lies in files.

| Process | What it does | Started with | Port |
|---|---|---|---|
| API of the Change Analyst | builds briefs and answers, serves the originals, runs the import, holds the search model | `scripts/analyst start` | 8090 |
| Console (TarifGuard, part of the inherited base, with the pages of the Change Analyst) | shows the pages and passes requests on to the API | `npm run dev` in [`apps/tarifguard/`](../../apps/tarifguard/) | 3000 |
| Ollama | runs the local models on the Mac's GPU | its own app or service | 11434 |

Two kinds of helper process come and go. During an import the API starts the manifest import as a child process of its own, without `ANTHROPIC_API_KEY` ([ADR-035](../adr/035-edition-import-section-reading.md)). For pages of a PDF it calls the command-line programs of poppler, which have to be installed.

**Why native.** Ollama uses the Mac's GPU through Metal when it runs natively. That is the recorded reason for this form, in use since 13 December 2026 ([ADR-030](../adr/030-change-analyst-api.md), note of that day).

**The API answers first and loads the search model beside it.** The model e5 turns search words into vectors and is large. The API therefore starts without waiting for it:

| What | Figure |
|---|---|
| The API is up | after 2 to 6 s |
| The search model is loaded | after 11 s, or 34 s when the file comes from the disk |
| Memory the API holds from then on | about 3.8 GB on a Mac |

The first row was measured on two fresh clones on 12 December 2026. The other two are the figures of the [start steps](../agents/change-analyst.md#steps); they round the [measurement of 26 December 2026, in German](../evidence/2026-12-26-model-traces/README.md) on one Mac, which gives 33.5 s for the very first start with the file from the disk, 11.0 to 11.2 s for three later starts, and 3753 to 3818 MB of memory. A request that needs the model earlier waits for it. If the loading fails, the terminal says so in one line, everything that needs no search model works, and the next request that needs it tries again.

**An import takes minutes, not seconds.** Natively, the import of the edition of 1 July 2026 took 2 min 4 s on 13 December 2026. Of this the section reader took 71.7 s in 10 calls ([record](../evidence/2026-12-13-demo-claude-runs.md#environment): Apple M1 Pro, 32 GB, local model `qwen3:4b-instruct-2507-q4_K_M`). It is one run. The record does not say that a click in the browser started it. The steps of an import are told in the [runtime view](06-runtime-view.md#edition-import-from-the-browser).

## Three routes

There are three ways to start. They differ in which model answers when a step asks one:

| | Route A: local model through Ollama | Route B: Claude through the API | Route C: the console's mock |
|---|---|---|---|
| Role | the default of the software | the main path of the live demo | a look at the pages without an API |
| Model of the comparison arm (comparison page and main page), of «Agent» and of «Modell ordnet» | `qwen3.5:9b-q4_K_M` | `claude-opus-5-5` | none, stored test data |
| Section reader of the import | `qwen3:4b-instruct-2507-q4_K_M` | `qwen3:4b-instruct-2507-q4_K_M` | none |
| Needs a key | no | yes, with a dollar limit above 0 | no |
| Needs Ollama | yes, with both models | yes, for the import | no |
| Costs of the answering model | none | paid per call, held by a limit | none |

**Default and demo are two different things.** The software starts on route A when nothing is set, because that route needs no key. The live demo uses route B, by the author's decision of 12 December 2026 ([ADR-033](../adr/033-local-models.md), note of 27 December 2026). Neither fact says that one route answers better. Results of the local models stand in [chapter 10, "Local models"](10-quality-and-evaluation.md#local-models).

**On the product page the answer is the same work of code on routes A and B.** No model writes it ([ADR-037](../adr/037-evidence-answer.md)). The route matters there only for «Agent» and «Modell ordnet». On the main page it decides which model searches and writes the draft; the excerpt of the answer is the same work of code there too.

**Route A needs two local models for a full start.** Each has its own work, and each is pulled once:

- `qwen3.5:9b-q4_K_M` (6.6 GB) decides on further searches, orders sentences on request and writes on the comparison page and on the main page. In the code it is `AGENT_DEFAULT_MODEL`.
- `qwen3:4b-instruct-2507-q4_K_M` (2.5 GB) reads the commentary during an import. In the code it is `DEFAULT_MODEL`, in the same file [`tools/commentary_rag/local_provider.py`](../../tools/commentary_rag/local_provider.py).

The smaller model stays the section reader for one recorded reason. Its name is part of the key of a stored comparison, and the approvals of the product page hold under that key ([ADR-033](../adr/033-local-models.md), note of 24 December 2026). Another section reader would make a new comparison without approved sentences.

**Route B needs Ollama as well.** The section reader asks the local model, whichever route the agent uses, unless `TARIFHUB_ANALYST_IMPORT_READER` (below) is set to `reviewed` on route B with a key and a limit above 0. So route B needs the smaller local model, a key and the network. Without a key, or with a limit of 0, the comparison page answers «Claude nicht freigegeben», and the main page says «Kein Sprachmodell eingerichtet» and shows the answer by code alone. The limit belongs to the books of the route: [chapter 8](08-crosscutting-concepts.md#books-and-spending-protection).

**Route C shows stored test data.** One command, `npm run dev:mock`, starts the console with two small stand-ins for the APIs behind it. No model runs, and none can: the answers are files, recorded from the real API or written by hand, for the six prepared questions with the author's approvals in force. The console says so in a banner that begins with «Mock-Modus:», on the main page as well, and there the four steps before the answer say «nicht gelaufen». Like a fresh installation it begins with the edition of January alone: the import on the comparison page, played back from a recording, comes before the first question. What mock, replay and live mean is told in [chapter 8](08-crosscutting-concepts.md#mock-replay-and-live).

The start of each route: [route A](../agents/change-analyst.md#route-a-a-local-model-through-ollama-the-default-no-key-no-cost), [route B](../agents/change-analyst.md#route-b-claude-through-the-api-your-key-a-dollar-limit), [route C](../agents/change-analyst.md#route-c-the-consoles-mock-stored-fixtures-no-model).

**Beside the three routes of the application.** The pipeline notebook is a fourth way to run the code: one Jupyter process without a server or console, with its own SQLite files in a temporary folder. On native Windows it replaces two file locks of `generation.py` and `agent_search.py` by locks inside that process, because its cost books belong to it alone. The notebook was seen running on 28 December 2026 on GitHub's runners with Windows Server 2025 and Ubuntu 26.04, without a key and with no real language model asked there, and on the author's Mac with Claude and with the local model. Its [README](../../notebooks/ai-pipeline/README.md) has the commands, which differ between the systems.

## Stores

All data lies in files on the same computer. None of the places below is part of the repository's history, except the last row.

| Store | What it holds | Where |
|---|---|---|
| Tariff records | the frozen records of the imported editions (tariff store of the inherited base) | SQLite file, named by `TARIFHUB_DB_URL`; by default `~/.local/share/tarifhub/tarifhub-al.db` |
| Store of the Change Analyst | comparisons, briefs, import jobs, section readings, the passage index | SQLite file, named by `TARIFHUB_ANALYST_STORE_URL`; by default `~/.local/share/tarifhub/tarifhub-analyst-store.db` |
| Run records | one JSON file per brief and per answer of the comparison arm | `TARIFHUB_ANALYST_RUNS`; by default a folder in the system's temporary directory |
| Books | what each route reserved and spent, one ledger file for each kind of model work | `TARIFHUB_ANALYST_BOOKS`; by default a folder below the run records |
| Page images | rendered pages of the originals | `TARIFHUB_ANALYST_CACHE`; by default a folder in the system's temporary directory |
| Search model | the files of e5, 2.1 GB | the Hugging Face cache, `HF_HOME` |
| Originals of the BAG | the pinned files | the local folder data/raw, which Git ignores |
| Approvals, manifests, stored runs | what the author approved, which files are pinned, the twelve runs of 20 December 2026 | committed files under [`docs/evidence/`](../evidence/) and [`data/manifests/`](../../data/manifests/) |

**Two database files keep values and explanations apart.** The tariff records are written only by the manifest import. The Change Analyst opens that file read-only when it builds a brief or an answer. What an import works out beyond the records goes into the second file ([no model on the value path](08-crosscutting-concepts.md#no-model-on-the-value-path)).

**The temporary directory is temporary.** The system may clear it. Whoever wants to keep the run records and the books names a folder of their own for them.

## What runs offline

Once an installation is set up, most of it needs no network and no key:

| Part | What it still needs |
|---|---|
| A second run of the provisioning step | nothing: it finds every file with its hash and downloads nothing |
| The evidence answer of the product page with «Einfache Suche», and its excerpt on the main page | the API and its files; no model, no judge and no key is on this path |
| The views «Vorbereitung» and «Messung» of the main page | the console; they read committed files |
| What stands beside the answer: list notices, look-up of a position number, reading notes | the API and the originals; code reads them |
| The stored runs | the API; the originals only to open a source |
| Route A, with the import and the draft of the main page | Ollama with its two models on the same computer |
| Route C | the packages of the console, installed once |
| The tests of the code | their installed packages; network access from Python is blocked while they run |

Three limits belong to this:

- **On the comparison page and on the main page the checks by judges need the network and a key.** Without a key both pages show only statements that code confirmed ([context and scope](03-context-and-scope.md#model-providers)).
- **Route B needs the network** for every step that asks Claude.
- **The search model is never fetched while the API runs.** `scripts/analyst start` sets `HF_HUB_OFFLINE=1`, so a missing file is an error and no silent download.

Whether an installation is complete can be checked: with `--offline` the provisioning step opens no connection and fails when anything it needs is missing. Only the handbook may be absent ([ADR-021](../adr/021-al-manifest-import.md), note of 23 December 2026).

## Ports and keys

**Ports.** Started as documented, on all three routes, the API, the console and the stand-ins of route C listen on the loopback address 127.0.0.1, so no other computer reaches them.

| Port | Who listens | Note |
|---|---|---|
| 8090 | API of the Change Analyst | `scripts/analyst start` binds it to 127.0.0.1 |
| 3000 | Console | routes A and B need the option `-H 127.0.0.1` of the documented command; route C sets it itself |
| 11434 | Ollama | the address the API asks when `TARIFHUB_ANALYST_OLLAMA` is not set |
| 8788, 8789 | the two stand-ins of route C | only while the mock runs; both answer on 127.0.0.1 only |

The option for the console matters on routes A and B: without it the development server listens on every interface of the computer.

The console also expects `SERVING_BASE_URL`, the address of a service of the inherited base. The pages of the Change Analyst do not use that service, and it need not run. Whoever starts services of the inherited base beside it should know that three of them, ingestion, intelligence and MCP, listen on every interface unless a setting says otherwise (their default host is `0.0.0.0`).

**Keys.** A key stands only in a local env file that Git ignores, and is handed to the API at its start. It is never committed, and no page of the console asks for one. The table gives names, never values:

| Variable | Needed for |
|---|---|
| `ANTHROPIC_API_KEY` | route B |
| `OPENAI_API_KEY` | the source check and the second check of the comparison arm, on the comparison page and on the main page |
| `TYPESAFE_API_KEY` | one further judge of the source check, only when the setting names it |

**Settings.** These variables decide how the API runs. The full list is in [environment.md](../agents/environment.md#change-analyst-variables).

| Variable | What it sets |
|---|---|
| `TARIFHUB_ANALYST_PROVIDER` | `local` (route A, also when unset) or `claude` (route B) |
| `TARIFHUB_ANALYST_LIMIT_USD` | the dollar limit of route B |
| `TARIFHUB_ANALYST_AGENT_MODEL` | another local model for the agent, the model order and the comparison arm |
| `TARIFHUB_ANALYST_LOCAL_MODEL` | another local model for these and for the section reader; the approvals then no longer hold for a new import |
| `TARIFHUB_ANALYST_IMPORT_READER` | `local` or `reviewed`: who reads the commentary at an import; `reviewed`, a larger Claude model with a critic, reads only on route B with a key and a limit above 0; when it is not set, the small local model, as decided in `tools/commentary_rag/import_reader.json` |
| `TARIFHUB_ANALYST_VERIFIER`, `TARIFHUB_ANALYST_SECOND_CHECK`, `TARIFHUB_ANALYST_POSITION_CHECK` | which judges check on the comparison arm, and in which mode; the last one sets the third check, which is off on both routes when it is not set |
| `ANALYST_BASE_URL` | where the console finds the API |
| `CONSOLE_ALLOWED_HOSTS` | further host names from which the console accepts a request that starts something |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | where traces go; without it there are none |

The rule behind both, and where the code enforces it, is told in [chapter 8](08-crosscutting-concepts.md#keys-and-loopback).

## First start and BAG originals

A first start needs four tools (poppler, uv, Node.js with npm, Ollama), the local models and four steps: name the two database files, provision, start the API, start the console. Of poppler the tested version is 26.02.0; [the commands of the Change Analyst](../agents/change-analyst.md#before-you-start), "Before you start", say how to get it and what a newer one changes. The version matters because it is part of the settings of the product index (`settings` in [`tools/commentary_rag/product_index.py`](../../tools/commentary_rag/product_index.py)), and the search vectors stored with the code belong to those settings: with another version the answers stay the same, and the page reports the result of the simple search as «nicht ermittelt».

**Provisioning is the step that fetches.** The documented command `scripts/analyst provision --start-manifest data/manifests/bag-al-start.json` needs no key and calls no language model. It does three things in this order:

1. It makes sure that every original pinned in [`data/manifests/bag-al.json`](../../data/manifests/bag-al.json) lies at its path with the right SHA-256. A file that is already there and matches is used as it is. A missing one is fetched from its address at the BAG.
2. It fetches the pinned revision of the search model, unless the cache already holds it.
3. It imports the edition of 1 January 2026 into the tariff records.

On two fresh clones on 12 December 2026 this took 27 to 28 s, with 8 originals (24 MB) and 9 files of the search model (2.1 GB), over a fast connection ([steps](../agents/change-analyst.md#steps)). The edition of 1 July 2026 is then imported from the comparison page. That import downloads nothing.

**When an original cannot be had,** the step says so and does not guess:

| Case | What happens |
|---|---|
| A download breaks off | three attempts in all; this holds for the originals, not for the search model |
| One of the seven originals the product reads cannot be fetched | the step stops and prints path, address, reason and SHA-256; the way out is a copy of the file at that path, then the same step again |
| A copy put at the path has another SHA-256 | it is refused |
| The handbook 2.0 is absent and cannot be fetched | a notice, the name under `absent` in the last line, and the step goes on; so does the import of July |
| A handbook file with other bytes that cannot be replaced | the step stops |

The handbook is the exception because the product does not read it, and because the BAG's page lists version 2.1 only.

**Where the originals are.** They are not committed to the repository on GitHub; Git ignores the local folder data/raw, where they lie. The folder handed in on the university's GitLab also holds unchanged copies of the seven BAG files the product reads, by the author's decision of 23 December 2026; the repository on GitHub does not, and there is no written consent of the BAG. What the author's assessment of the rights covers, and what it leaves open, stands in [chapter 3](03-context-and-scope.md#bag-sources).

## Sources

- [ADR-021](../adr/021-al-manifest-import.md): the manifest, and the note of 23 December 2026 on the absent handbook
- [ADR-030](../adr/030-change-analyst-api.md): the native installation
- [ADR-033](../adr/033-local-models.md): the local models and the two model routes
- [ADR-035](../adr/035-edition-import-section-reading.md): the import and its store
- [ADR-037](../adr/037-evidence-answer.md): where a model works in the running application
- [The notebook of the pipeline](../../notebooks/ai-pipeline/README.md), with the systems it was seen on
- [Change Analyst: commands](../agents/change-analyst.md) and [environment variables](../agents/environment.md)
- [Run times and environment of 13 December 2026](../evidence/2026-12-13-demo-claude-runs.md)
- [The switch of the local model, 24 December 2026](../evidence/2026-12-24-local-model-switch.md)
- [Traces and the loading of the search model, 26 December 2026](../evidence/2026-12-26-model-traces/README.md)

<!-- page-navigation-end:start -->

Previous: [6. Runtime view](06-runtime-view.md) · [Contents](../index.md) · Next: [8. Crosscutting concepts](08-crosscutting-concepts.md)

<!-- page-navigation-end:end -->
