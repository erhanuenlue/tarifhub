# Context and scope

<!-- page-navigation-top:start -->

Previous: [2. Constraints and inherited base](02-constraints-and-boundary.md) · [Contents](../index.md) · Next: [4. Solution strategy](04-solution-strategy.md)

<!-- page-navigation-top:end -->

This chapter says who uses the Change Analyst, what it exchanges with whom, and where it stops. It names every neighbour outside the application and, for each step in which a model takes part, what leaves the machine. Where the parts run is told in the [deployment view](07-deployment-view.md).

## Users and neighbours

The Swiss Federal Office of Public Health (BAG) publishes the Analysenliste, the official list of laboratory analyses with a tariff for each. It appears in dated editions. Someone who works with the list has to find out what changed between two of them, why, and where that is written. The Change Analyst answers this question and opens the page of the BAG document behind each piece of evidence.

Two kinds of people use it:

- **A reader** has to understand a change of the Analysenliste between two dated editions. The reader picks one changed position or a prepared pair and reads the answer in the browser; on the main page the reader also sees, step by step, how the AI system works on a prepared question. The task itself is told in [chapter 1](01-introduction-and-goals.md#the-users-task).
- **The author, Erhan,** operates the installation: he provisions it, starts the import and sets the route. He also approves the commentary sentences the product page may show ([ADR-037](../adr/037-evidence-answer.md)) and rates answers as the human reference of the evaluation ([ADR-036](../adr/036-evaluation-data-and-judges.md)).

Two things stay outside: setting tariff values and legal advice ([out of scope](#out-of-scope)). The table names every neighbour.

| Neighbour | What the Change Analyst gets from it | What it gives to it |
|---|---|---|
| BAG, publisher of the originals | the files a manifest pins, over https from `bag.admin.ch`; a file that already lies at its path with the pinned hash is not fetched | nothing but the request for these files |
| Tariff store with the frozen records (part of the inherited base) | the official values of both editions, read on a read-only connection | records of an approved edition, only through the manifest import |
| Console TarifGuard (part of the inherited base) | the frame in which the pages of the Change Analyst stand | the pages below `/change-analyst` |
| Hugging Face | the search model e5 in one pinned revision, fetched once | nothing but the request for these files |
| Ollama on the same machine | readings of commentary sections during an import; on the local route also the work of the answering model | public commentary text and official changes, as [listed below](#model-providers) |
| Claude API, on the Claude route only | the work of the answering model | the same kind of text, as listed below |
| OpenAI API, on the main page and the comparison page only, and only with a key | verdicts of the judges | single statements with the passages they cite |

The boundary to the inherited base is drawn in [chapter 2](02-constraints-and-boundary.md#inherited-base). The rest of this chapter describes the other neighbours.

## BAG sources

For each edition the BAG publishes several documents. They do different work:

| Document | What it holds | Pinned for | What the product does with it |
|---|---|---|---|
| Workbook | the list as an Excel file, one row per position | 1 January 2026, 1 July 2026 | the only file from which tariff records are imported |
| List PDF | the list as a printed document | 1 January 2026, 1 July 2026 | checks the values against it and opens its pages |
| Amendment | the changes of one edition, with the values before and after | 1 July 2026 | confirms an official change and opens its page |
| Commentary | the BAG's explanation of the changes of an edition | 1 January 2026, 1 July 2026 | quotes its sentences, searches its passages |
| Handbook, version 2.0 | the BAG's handbook on the list | belongs to no edition | checks its SHA-256 only and reads no text of it |

**A manifest dates and pins these files.** The names of the BAG files carry no date a program could rely on. So the manifest [`data/manifests/bag-al.json`](../../data/manifests/bag-al.json) lists each document under the effective date of its edition, with its path, its SHA-256 and its BAG address ([ADR-021](../adr/021-al-manifest-import.md)). A file with other bytes is refused. An edition is therefore known by the manifest and never by a file name.

**Eight originals are pinned, and the product reads seven of them.** The eighth is the handbook 2.0. It may be absent, because nothing in the product reads it; if a file lies at its path, its hash is still checked. The originals are not committed to the repository on GitHub. How they reach the machine stands in the [deployment view](07-deployment-view.md#first-start-and-bag-originals).

**State of the data.** The product compares the editions of 1 January and 1 July 2026; its search index holds the commentaries on these two editions. The development index of goal Z1 holds the 16 commentaries in effect from 2021 to July 2026, without the locked sections of the five test families, and since 20 December 2026 the handbook in version 2.0. The edition of 1 January 2027, published in its final form on 23 December 2026, is not imported: it is reserved as test material ([ADR-036](../adr/036-evaluation-data-and-judges.md)).

**Workbook and list PDF are two sources, not one.** For the edition of 1 July 2026 the tax points are equal at all 1280 positions, but the wording differs at 76 ([list notices](../evidence/2026-12-25-list-notices.md)). The product page shows both texts where that concerns the position asked about. TarifHub does not decide which file is right.

**Rights to the texts.** The repository holds the author's assessment of 20 December 2026, which is not legal advice. It covers the Analysenliste and the commentaries, not the handbook, and it names what stays open: [Usage rights of the BAG texts](../evidence/2026-12-03-z3-change-extractor.md#usage-rights-of-the-bag-texts).

## Model providers

There are two routes for the answering model, and the server decides which one runs. The browser cannot choose it ([ADR-030](../adr/030-change-analyst-api.md)).

- **The Claude route is the main path of the live demo.** It calls the Claude API with `claude-opus-5-5`, by the author's decision of 12 December 2026 ([ADR-033](../adr/033-local-models.md), note of 27 December 2026).
- **The local route is the default of the software.** It asks a model in Ollama on the same machine. The software starts on it when nothing is set, because it needs no key.

This says which route is used where. It does not say that one of them answers better: the planned reference run with Claude is not recorded ([ADR-033](../adr/033-local-models.md)).

**On the product page no model writes the answer, on either route.** Code builds it ([ADR-037](../adr/037-evidence-answer.md)). With the defaults «Einfache Suche» and «Feste Reihenfolge» the page calls no model at all. A model works there only when the reader chooses «Agent» or «Modell ordnet».

**On the main page a click on «Fragen» asks a model,** when one is configured. It starts one run of the comparison arm's agent on the route the API is set to. The question, the checked facts and the passages then go to that model, and the statements with their passages to the judges, by default to the OpenAI API and only with a key. On the Claude route each click costs money; on the local route only the checks do. The answer that code builds stands there first and needs no model.

The table lists every step that asks a model, and what that step sends:

| Step | What is sent | Local route | Claude route |
|---|---|---|---|
| Product page, «Agent»: decide whether to search again | the question code built, the edition it searches, the passages of the first search, then the passages of each further search | Ollama, same machine | Claude API |
| Product page, «Modell ordnet»: propose an order | the question and the approved sentences with their position and role | Ollama, same machine | Claude API |
| Comparison arm, on the comparison page and on the main page: search further and write statements | the question, the editions it concerns, the official changes from the brief, the passages | Ollama, same machine | Claude API |
| Comparison arm, on both pages: source check | each statement the code checks left standing, with the passages it cites | the judges' provider, by default the OpenAI API, with a key | the same |
| Comparison arm, on both pages: second check | each statement the judges confirmed that is still to be shown after the place check and the number guard, with the passages it cites | OpenAI API, with a key | OpenAI API, with a key |
| Import: section reader | one section of the commentary and the official changes it may concern | Ollama, same machine | Ollama, same machine |

Three things follow from it:

- **The local route alone does not keep everything on the machine.** If the server holds a key for a judge, the checks of the comparison arm send statements and passages to that judge's provider on this route too, from the comparison page and from the main page: to `api.openai.com` with the default judges, to `api.typesafe.ai` when the setting names that judge. Without any such key no question, value or passage leaves the machine there, and both pages show only statements that code confirmed; a console that is online loads two fonts from Google Fonts. The setting `TARIFHUB_ANALYST_VERIFIER=off` makes this explicit ([source check](../agents/change-analyst.md#the-source-check-both-routes-off-without-a-key)).
- **The Claude route still needs Ollama.** The section reader of the import always asks the local model ([route B](../agents/change-analyst.md#route-b-claude-through-the-api-your-key-a-dollar-limit)).
- **The passages are public text of the BAG.** The judges get neither the question nor the brief nor the records.

The source check asks `gpt-6-luna` and `gpt-6.3-astra` by default. A third judge, `typesafe/jev-1.14.0`, runs only when the setting names it and its key is set; statements and passages then go to `api.typesafe.ai` as well. The second check asks `gpt-6.3-astra`. The judges are set in [`tools/commentary_rag/claim_verifier.json`](../../tools/commentary_rag/claim_verifier.json), the model of the second check in [`tools/commentary_rag/judge_v2.json`](../../tools/commentary_rag/judge_v2.json). A third check exists and is off on both routes; switched on, it would send the statement, the asked positions and the passages to the OpenAI API ([the check on the asked position](../evidence/2026-12-29-position-check/README.md)). What each check stops is told in [chapter 8](08-crosscutting-concepts.md#what-each-check-stops). Variable names are in [environment.md](../agents/environment.md#change-analyst-variables).

**The search model stays local.** The model e5, which turns text into vectors for the search, runs inside the API and sends nothing.

**The judges of the evaluation are not part of the application.** Four model judges scored the answers in the protected run of goal Z4: `openai/gpt-6.2-astra`, `gemini/gemini-4-carbon`, `openai/gpt-6-luna` and `typesafe/jev-1.14.0` ([ADR-036](../adr/036-evaluation-data-and-judges.md)). They belong to the evaluation runs, which no page of the console starts. What they were measured against, and with what result, stands in [chapter 10, "Frozen questions and model judges"](10-quality-and-evaluation.md#frozen-questions-and-model-judges).

## Interfaces

**Console pages.** The reader meets the Change Analyst in six kinds of page. Their texts are German.

| Page | What it shows |
|---|---|
| `/change-analyst` | the main page: the steps of the AI system in three views, with an excerpt of the evidence answer |
| `/change-analyst/alle-aenderungen` | the product page: the evidence answer to a changed position or a prepared pair |
| `/change-analyst/vergleichsarm` | the comparison page: import, comparison, brief per position, and the comparison arm «Modell schreibt (Vergleichsweg)» |
| `/change-analyst/gespeichert` | the list of the twelve stored runs of 20 December 2026 |
| `/change-analyst/gespeichert/<run>` | one stored run of the product page |
| `/change-analyst/vergleichsarm/gespeichert/<run>` | one stored run of the comparison page; the main page opens one of them, V02, in its own view |

No page takes a question in free text. The fields take position numbers or filter a list, and code builds the question ([ADR-037](../adr/037-evidence-answer.md)).

**The console's proxy route.** The browser never talks to the API of the Change Analyst directly. The console offers `/api/analyst/…`, which forwards a fixed set of paths to the address in `ANALYST_BASE_URL` and relays the answer. It computes nothing. A POST is accepted only from a page of this console itself (`apps/tarifguard/app/api/analyst/[...path]/route.ts`).

**The API.** All routes stand below `/api/v1` in [`tools/commentary_rag/analyst_api.py`](../../tools/commentary_rag/analyst_api.py). The last column says what a request leaves behind.

| Method | Path | What it gives | What it writes |
|---|---|---|---|
| GET | `/health` | whether the API is ready, and from its settings the route, the model and whether one is configured; it does not say that a call would succeed | nothing |
| GET | `/editions` | the editions of the manifest with their documents and hashes | nothing |
| GET | `/brief` | the change brief for chosen positions and two editions | one run record |
| GET | `/sources/{sha256}` | the original with this hash | nothing |
| GET | `/sources/{sha256}/pages/{page}` | the size of a page and the marked places | nothing |
| GET | `/sources/{sha256}/pages/{page}/image` | the page as an image | the image, in a cache folder |
| GET | `/sources/{sha256}/cells` | the row of a position in the workbook | nothing |
| GET | `/imports`, `/imports/latest` | the import jobs with their steps | nothing |
| GET | `/comparisons`, `/comparisons/{key}` | the stored edition comparisons, one with its positions | nothing |
| GET | `/comparisons/{key}/positions/{code}` | the stored brief of one position | nothing |
| GET | `/comparisons/{key}/questions` | every changed position as a question | nothing |
| GET | `/comparisons/{key}/list-check` | what the files of both editions prove about a position number, and where workbook and list PDF differ | nothing |
| GET | `/comparisons/{key}/reading-notes` | the reading notes that belong to an answer | nothing |
| GET | `/stored-runs`, `/stored-runs/{cell}` | the stored runs, from committed files | nothing |
| POST | `/evidence-answers` | the evidence answer, built by code | nothing on disk; the API remembers which question the answer belongs to |
| POST | `/evidence-answers/{answer_id}/search` | the same answer with the ranks of the simple search | nothing |
| POST | `/evidence-answers/{answer_id}/agent` | the same answer with the search decision of the agent | the books of the route |
| POST | `/evidence-answers/{answer_id}/order` | the same answer, its sentences possibly in the order of a model | the books of the route |
| POST | `/agent-runs` | an answer of the comparison arm after the release gate, for the comparison page and the main page; with the optional field `progress`, a random UUID of the page, the run can be followed | a run record and the books of the route |
| GET | `/agent-runs/progress/{token}` | the steps of the run with this UUID, without a statement, a citation or a verdict | nothing; the steps stay in memory, for 30 minutes after the run at most |
| POST | `/imports` | starts the import of an approved edition | the tariff records and the store, see below |

**The API is read-only towards the tariff, with one exception.** `POST /imports` starts the import of an edition the manifest pins ([ADR-035](../adr/035-edition-import-section-reading.md)). The tariff records are written by the manifest import alone, in a child process that gets no `ANTHROPIC_API_KEY` and the stub embedder. The job itself writes its steps, the comparison, the briefs, the section readings and the passage index into its own store. The request holds the date of an edition and nothing else. The steps are told in the [runtime view](06-runtime-view.md#edition-import-from-the-browser), the stores in the [deployment view](07-deployment-view.md#stores).

**Refusals.** Every refusal of the API is a problem in the form of RFC 7807, with a status, a title and a reason. Three examples: an original whose bytes no longer match its hash gives 409 «Quelle weicht ab»; an edition the holdout lock holds back gives 409 «Fassung gesperrt»; the Claude route without a key or with a limit of 0 gives 503 «Claude nicht freigegeben».

**Files as an interface.** The manifests in [`data/manifests/`](../../data/manifests/) are the contract with the BAG sources. The approvals files are the contract between the author and the product page: a commentary sentence without an approval there is not shown. Both are committed, so a change to them is visible in the history.

**Traces.** The API sends traces only when `OTEL_EXPORTER_OTLP_ENDPOINT` names an endpoint. What they hold is told in [chapter 8](08-crosscutting-concepts.md#tracing).

## Out of scope

- **No tariff value.** The Change Analyst sets and changes none, and no model computes one. It shows the official values. Where code computes a figure to explain a change, for example a difference or a total, the statement is marked «berechnet» ([evidence model](08-crosscutting-concepts.md#evidence-model)). This is the invariant of the whole system ([constraints](02-constraints-and-boundary.md#constraints), [no model on the value path](08-crosscutting-concepts.md#no-model-on-the-value-path)).
- **No legal advice.** The answer shows what the BAG published and where it stands.
- **One prepared comparison on the product page.** It covers the 174 positions that changed between the editions of 1 January and 1 July 2026, and two pairs. A new edition needs a new approval sheet by a person, and its own look at how sentences without a position number are linked ([ADR-037](../adr/037-evidence-answer.md)).
- **No edition of 2027.** The holdout lock refuses it on every product path ([ADR-030](../adr/030-change-analyst-api.md), note of 3 December 2026).
- **No decision between two official files.** Where workbook and list PDF differ, both are shown.
- **No other screens of the console.** They need a service of the inherited base that the installation of the Change Analyst does not run ([ADR-030](../adr/030-change-analyst-api.md)).

## Sources

- [ADR-021](../adr/021-al-manifest-import.md): dated editions from a manifest with hashes
- [ADR-030](../adr/030-change-analyst-api.md): the API, its routes and refusals
- [ADR-033](../adr/033-local-models.md): the two model routes
- [ADR-035](../adr/035-edition-import-section-reading.md): the import and the section reader
- [ADR-036](../adr/036-evaluation-data-and-judges.md): the data and the judges of the evaluation
- [ADR-037](../adr/037-evidence-answer.md): the evidence answer of the product page
- [One page shows how the AI system works, in German](../evidence/2026-12-28-ai-engineering-console.md): the main page
- [Change Analyst: commands](../agents/change-analyst.md) and [environment variables](../agents/environment.md)
- [Where the BAG's Excel file and its PDF differ](../evidence/2026-12-25-list-notices.md)
- [Usage rights of the BAG texts](../evidence/2026-12-03-z3-change-extractor.md#usage-rights-of-the-bag-texts)

<!-- page-navigation-end:start -->

Previous: [2. Constraints and inherited base](02-constraints-and-boundary.md) · [Contents](../index.md) · Next: [4. Solution strategy](04-solution-strategy.md)

<!-- page-navigation-end:end -->
