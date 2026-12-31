# Building block view

<!-- page-navigation-top:start -->

Previous: [4. Solution strategy](04-solution-strategy.md) · [Contents](../index.md) · Next: [6. Runtime view](06-runtime-view.md)

<!-- page-navigation-top:end -->

This chapter names the parts of the Change Analyst and says where the code of each one stands. Its AI steps form one pipeline: code cuts the official commentary into passages, a search model turns them into vectors, a language model decides whether to search further and writes a draft, and code and other models check each statement of it.

What these steps were measured to do is modest, and each figure has its own path. The hybrid search of the product had all the evidence for 73 of 76 easy test questions among its first five passages; code picks the first passages of a draft, on the main page too, and with each of the 174 changed positions asked alone they hold 188 of 212 approved reasons ([31 December 2026](../evidence/2026-12-31-own-section-first.md#the-start-without-asking-a-language-model)). The agent of the pilot, an earlier program on the command line, solved 18 of 19 test cases, as many as one fixed search with ten passages. On the comparison arm, the path on which a model writes and which the main page runs too, 36 of 71 statements that had passed every check were fully supported in the author's reading. One of four judge models, `gpt-6.2-astra`, agreed closely enough with him on 20 whole answers (kappa, the agreement beyond chance, 0.69, where 0.6 was required; 0.36 against a specialist). He had rated five other answers wrong, and neither this judge nor `gpt-6.3-astra`, the version in use today, recognised one of them as wrong. Measured on new answers on 29 December 2026, `gpt-6.3-astra` fell clearly short: kappa 0.26, 0.39 and 0.33 over 100 answers in three passes, and of the 20 answers he rated wrong, among these and 60 more, it did not recognise 14, 12 and 12 as wrong. [The steps at a glance](06-runtime-view.md#the-steps-at-a-glance) has the table.

The valid answer is therefore built by other parts, which hold no language model: code takes the official values and sentences of the commentary that the author approved ([ADR-037](../adr/037-evidence-answer.md)). The chapter starts with the whole, then opens the pages that show an answer, the import, the API, the stores and the experiments that stand apart, and ends with a map of every module of the commentary tool. How an answer comes about step by step stands in [chapter 6](06-runtime-view.md), the reasons for the decisions in [chapter 4](04-solution-strategy.md).

## Overview

![A question on positions 4700.00 and 1368.00 in five steps: a stored run of a model and, apart from it, the answer by code. Code picks 5 of the 31 passages of the commentary. The model finds them not enough, searches by word and meaning in its own words and gets 5 more. It writes 15 statements, each tied to passages. Code and two judge models let 12 pass and hold 3 back. Apart from this draft, code builds the answer from the official values and from sentences a person approved.](../diagrams/ai-pipeline.svg)

*A model searches and writes, code builds the answer. Left of the vertical line one run with Claude Opus 5.5 on the comparison arm, the loop that the main page runs too; source: [stored run V02](../evidence/2026-12-20-agent-live/README.md), 20 December 2026. Right of it the answer as code builds it; source: step 9 of the [notebook of the pipeline](../../notebooks/ai-pipeline/README.md), 28 December 2026.*

The example is the Swiss list of laboratory analyses, the Analysenliste, which the Federal Office of Public Health (BAG) publishes in dated editions. The Change Analyst answers what changed between two of them, and what the BAG's own commentary says about it. Its parts stand in five places of the repository, beside or inside parts of the inherited base (commit 530f850). The picture leaves out the inherited base; the last column of the table says which part of it each part uses. The LoRA experiment stands outside every path to an answer ([below](#experiment-outside-the-answer-path)).

| Part of the project work | Where | What it does | Which part of the inherited base it uses |
|---|---|---|---|
| Commentary tool | [`tools/commentary_rag/`](../../tools/commentary_rag/) | the whole Change Analyst outside the services: search, change brief, both ways to an answer, edition import, API, evaluation | the tariff store with its frozen records, and the embedding step |
| Dated import and edition comparison | [`services/ingestion/src/tarifhub_ingest/ingestion/manifest.py`](../../services/ingestion/src/tarifhub_ingest/ingestion/manifest.py) and `edition_comparison.py` | brings dated editions into the tariff store and compares two of them by code | they are project work inside a service of the inherited base |
| Main page | [`apps/tarifguard/components/ai/`](../../apps/tarifguard/components/ai/) | shows the AI steps on a prepared question, how the index is made, and what each step was measured to do | none; it has a header of its own |
| Other console pages | [`apps/tarifguard/app/change-analyst/`](../../apps/tarifguard/app/change-analyst/) | the product page, the comparison page and the stored runs | the console TarifGuard around them |
| Manifests | [`data/manifests/`](../../data/manifests/) | date each edition and pin each original by SHA-256 | none |
| Notebook of the pipeline | [`notebooks/ai-pipeline/`](../../notebooks/ai-pipeline/) | runs the pipeline in one process on the project's own code, in ten steps, and shows stored outputs of a real run where a step cannot run | none |
| Notebook on cost and time | [`notebooks/z6-change-analyst/`](../../notebooks/z6-change-analyst/) | the executed notebook on cost, tokens, latency and traces, which reads recorded files and calls no model | none |

Two directions matter when you read the code:

- **The tool uses the ingestion service.** It imports the manifest loader, the edition comparison and the read access to the tariff store. No module of a service imports the tool.
- **The console talks to the tool only over HTTP.** One proxy route of the console, `apps/tarifguard/app/api/analyst/[...path]/route.ts`, passes on a fixed list of paths and computes nothing.

The tool has its own folder because the boundary tests of the services keep the commentary and the agent away from the path that serves tariff values ([ADR-030](../adr/030-change-analyst-api.md), [ADR-025](../adr/025-commentary-retrieval.md)). What was taken over, and how to check the boundary, stands in [chapter 2](02-constraints-and-boundary.md#inherited-base).

The Change Analyst has three pages that show an answer:

| | Main page | Product page | Comparison page |
|---|---|---|---|
| Address | `/change-analyst` | `/change-analyst/alle-aenderungen` | `/change-analyst/vergleichsarm` |
| Its title in the console | «Change Analyst», with the views «Vorbereitung», «Frage» and «Messung» | «Alle 174 Änderungen» | «Modell schreibt (Vergleichsweg)» |
| Who builds what | code builds the answer; a model writes a draft beside it, of which only the released statements are shown | code, from official values and approved sentences | a model, and a release gate shows only its confirmed statements |
| What it is for | to see the AI system at work, step by step, on one of six prepared questions | the whole answer for every changed position | the comparison arm: the way in which a model writes, for any position of an imported comparison |

**The three names.** Until 28 December 2026 the product page stood at `/change-analyst`; since that day the main page stands there, and the product page moved to `/change-analyst/alle-aenderungen`. Every chapter uses the names as in this table, and whatever was measured or judged "on the product page" before that day was measured and judged on the page that moved. One decision record uses the old name: the note of 28 December 2026 in [ADR-037](../adr/037-evidence-answer.md) says that "No sentence a model wrote reaches the reader on the product page" no longer holds. There "the product page" means the page at `/change-analyst`. With the names of this documentation the sentence stays true of the product page, and it does not hold for the main page.

**Two agents.** The agent of the comparison arm, which also runs on the main page, starts with at most five passages chosen by code, may search and then writes. The agent of the product page, the choice «Agent», starts with the ten passages of the simple search and only searches. They are two modules, `evidence_agent.py` and `agent_search.py`.

## Main page

The main page runs both ways to an answer beside each other: the evidence answer of the product page, as an excerpt, and one run of the [comparison arm](#comparison-arm). It adds no search, no prompt and no check. New are only its display and what the server says about a run while it goes on ([28 December 2026, in German](../evidence/2026-12-28-ai-engineering-console.md)).

| Module | What it does |
|---|---|
| `run_progress.py` | Records the steps of a run in memory, for the page that waits for it. It only listens: the requests to the models and the answer of the run are the same with and without it. What it can say is a closed list, `STEPS`, without the wording of a statement, a citation or a verdict. |
| `console_preparation.py` | Writes what «Vorbereitung» shows, the real index of the edition of 1 July 2026, into [`preparation.json`](../../apps/tarifguard/lib/preparation.json). |
| `console_rules.py` | Writes the lines of the prompts that the panel «Was das Modell bekommt» shows into [`model-rules.json`](../../apps/tarifguard/lib/model-rules.json). |

In the console the components in [`apps/tarifguard/components/ai/`](../../apps/tarifguard/components/ai/) draw the page and the files `lib/ai-*.ts` decide what stands there. The view «Messung» reads its figures from [`measurements.json`](../../apps/tarifguard/lib/measurements.json), and a test finds each of them again in the evidence pages and in [chapter 10](10-quality-and-evaluation.md).

## Product page

The product page `/change-analyst/alle-aenderungen` shows the evidence answer (in German «Belegantwort»). Code builds it from stored, checked evidence. No model writes, checks or releases anything in it ([ADR-037](../adr/037-evidence-answer.md)).

**Scope.** The page answers for each of the 174 positions that changed between the edition of 1 January 2026 and the edition of 1 July 2026, and for two pairs of positions ([all changed positions](../evidence/2026-12-24-all-changed-positions.md)). That is one prepared comparison. Six prepared questions stand first: 4700.00, 1368.00, 1012.00, 1745.00, and the pairs 4700.00 with 1368.00 and 1012.00 with 1745.00. Below them the reader picks any other changed position.

### The modules of the answer

| Module | What it does | What it serves |
|---|---|---|
| `evidence_cut.py` | Cuts the commentary into sentences and keeps each one as data: document, edition, section, page, place in the passage and SHA-256. Where a cut is not certain, it says why, and the sentence is not offered for approval. | the approval sheet and the answer |
| `approval_sheet.py` | Writes the approval sheet («Freigabebogen») from stored data, without a model, and reads the author's ticks back into the first approvals file. | [the first approvals file](../evidence/2026-12-20-evidence-answer/approvals.json) |
| `evidence_answer.py` | Builds the answer: tax points, official texts before and after, approved sentences under their roles, fixed notices, and the statements in a fixed form at the top. It joins the two approvals files and checks for every answer that each approval and each link between a sentence and a position still holds. | `POST /api/v1/evidence-answers` |
| `evidence_forms.py` | Decides which short form a change has and holds the wording the author approved for it. A form fits the change exactly or not at all. | the list «Auf einen Blick» at the top of the answer |
| `evidence_questions.py` | Lists the changed positions of the stored comparison, grouped by what changed. | `GET /api/v1/comparisons/{key}/questions` |
| `evidence_coverage.py` | Walks through the commentary on its own and reports each place that an answer leaves out without a decision or a written reason. It shares no list with the answers and runs in the tests, not when a user asks. | the test suite |

The statements at the top come from a closed list of sixteen forms, `STATEMENT_FORMS` in `evidence_answer.py`: seven are defined there, nine come from `evidence_forms.py`. The server and the console hold the same list and refuse any other text. What an approval binds stands in [chapter 8](08-crosscutting-concepts.md#what-an-approval-binds).

In the console, `QuestionPicker.tsx` offers the questions, `WhoWrites.tsx` says above the answer who built it, and `EvidenceAnswerView.tsx` draws the answer and computes nothing. `EvidenceSourceViewer.tsx` opens an original at the marked place.

### Search and order beside the answer

These modules report or reorder. None of them decides which sentence is shown.

| Module | What it does | Route |
|---|---|---|
| `evidence_queries.py` | Holds the question vectors of the simple search («Einfache Suche», the default). They were recorded once, so the search ranks ten passages without running a model. The search then notes whether it found the approved sentences. | `POST /api/v1/evidence-answers/{answer_id}/search` |
| `agent_search.py` | The choice «Agent»: a model sees the question and the passages of the simple search and decides whether to search again, and with which words, at most twice. Code runs each search and reports identifiers, counts, time and cost. The model's words are kept nowhere. | `POST /api/v1/evidence-answers/{answer_id}/agent` |
| `evidence_order.py` | The choice «Modell ordnet»: a model may reorder approved sentences under the same position, or the same pair, and the same role. Code binds a sentence that points back to the one before it, so the model orders pieces and not single sentences, and accepts only a complete reordering. Otherwise the fixed order («Feste Reihenfolge», the default) stays. | `POST /api/v1/evidence-answers/{answer_id}/order` |

The agent of the product page has its own loop and its own definition of the search tool in `agent_search.py`. It does not use `evidence_search.py`, which belongs to the comparison arm, although both tools carry the name `search_commentary`. `AgentSearchView.tsx` and `OrderView.tsx` show what the two model steps did.

### Beside the answer, and no part of it

Three things stand next to an evidence answer since 25 December 2026. Code makes all three, no model takes part, and the page asks for each in a request of its own. No answer changed when they were added ([list notices](../evidence/2026-12-25-list-notices.md), [position look-up](../evidence/2026-12-25-position-lookup.md)).

| What the reader sees | Module | Route | Console component |
|---|---|---|---|
| **A notice where the two files of the list differ.** The BAG publishes the list as a workbook and as a PDF. Where they word a position differently, both texts stand there with their places. The page does not decide which file is right. One general change of the list stands below the list of positions. | `list_check.py` | `GET /api/v1/comparisons/{key}/list-check` | `ListNotices.tsx`, `GeneralChangeView.tsx` |
| **The look-up of any position number.** For a number that is not among the changed ones, the page says what the four files of both editions prove, for example that the position is unchanged, or that no file holds it. | `list_check.py`, the same module | the same route | `NumberLookup.tsx` |
| **Reading notes.** At 14 positions and in one pair a short note says what a quoted sentence refers to where the answer does not show it. The author approved the texts. They live in `reading_notes.json`. | `reading_notes.py` | `GET /api/v1/comparisons/{key}/reading-notes` | `ReadingNotesView.tsx` |

## Comparison arm

On the comparison arm a model writes the answer. Two pages show it: the comparison page, and the main page with its six prepared questions. Until 20 December 2026 this was the way the product answered. It stays as the comparison arm, so that the two ways can be compared ([ADR-037](../adr/037-evidence-answer.md)). On the comparison page the question is not limited to the prepared comparison: a reader selects a position or a pair of an imported comparison, or enters positions for a brief of their own.

### The loop and its evidence

- **`product_evidence.py`** prepares what the model gets. It puts the passages that the change brief ties to each position first, lets code search for a position that no passage names, and writes the checked official changes beside the question. It also holds the code checks of the finished answer. A passage of the chapter «Abgelehnte Anträge» (refused applications) carries that heading (`passage_links.py`).
- **`evidence_agent.py`** is the loop: it sends the question and the passages to the model, lets it search again and accepts an answer only in the fixed schema and with citations of passages the model received ([ADR-026](../adr/026-commentary-evidence-search.md)).
- **`evidence_search.py`** is the one tool of that loop. The model gives search words, what it is looking for and, if it likes, a narrower choice of editions. Code fixes the ranking and every limit. The tool only reads.
- **`local_provider.py`** lets the same loop run on a local model: it translates the loop's calls for Ollama.

Searches, passages and calls of the model are limited per attempt; one time of 870 seconds holds for the whole question. [Chapter 6](06-runtime-view.md#search-loops-and-their-limits) gives the limits.

### The release gate

A statement of the model reaches the reader only through one function, `gate` in `answer_gate.py`. It shows what is confirmed («bestätigt») and withholds the rest («Nicht übernommen») with a plain reason and without its wording. This is the order in which the code decides:

| Step | Module | What it decides |
|---|---|---|
| 1. Confirmation by code | `brief_confirmation.py` | Whether each sentence of the statement has one of a few fixed forms and repeats only facts of the change brief that were checked at the amendment. Such a statement counts as confirmed by code, unless a later step objects. |
| 2. Code checks | `verify` in `product_evidence.py` | Withholds a statement that conflicts with the brief, for example a wrong tax-point step or the denial of a checked change. It also withholds, without any conflict, a statement whose tax-point step or date it cannot assign to one position and edition (kind `uncheckable`). |
| 3. Source check | `claim_verifier.py` | Model judges read each remaining statement beside the passages it cites; a statement that cites nothing is read with all passages the model was given. Every judge has to support it, unless code has confirmed it. A judge that contradicts withholds it in both cases. |
| 4. Place | `_placed` in `answer_gate.py` | A statement needs a place the reader can open: passages the model received, or the rows of the amendment. |
| 5. Number guard | `number_guard.py` | Every number, date and position number has to be printed where the reader is sent. What the header of a passage says (edition, title, page, section) does not count, with one narrow exception for a section number. |
| 6. Second check | `second_check.py`, with the judge of `judge_v2.py` | One stronger model reads each statement that would be shown on the judges' word (variant V1b). It can only withhold. |
| 7. Attribution | `attribution.py` | Code reads the remaining statements in their order and withholds an explanation that stands beside the wrong position. It can only withhold. |
| 8. The check of the text | `statement_text.py` | Withhold unfinished text, marks of the prompt and references to a statement removed by this check. |

A statement confirmed by code is not put to the second check, and steps 7 and 8 leave it alone. Only after these steps does the gate choose the reason that a reader sees for each withheld statement. That choice releases nothing. A third check has its place behind these steps. It would be told the position asked about, and it is switched off on both routes; its setting stands in `position_check.json` ([the check on the asked position](../evidence/2026-12-29-position-check/README.md)).

The gate fails closed: without a key for the judges, or when every judge fails, only statements confirmed by code are shown. Which judges run stands in `claim_verifier.json` (by default `openai/gpt-6-luna` and `openai/gpt-6.3-astra`), the setting of the second check in `second_check.json`. Passing the gate is no proof: the judges can agree on a wrong statement ([release gate](../agents/change-analyst.md)). What each check stops, with an example, stands in [chapter 8](08-crosscutting-concepts.md#what-each-check-stops).

### A line about the source

`position_link.py` runs after the gate and decides nothing. Below each shown statement of a new run that cites a passage it writes one line, on the comparison page and on the main page, which begins with «Zur Quelle, nicht zur Aussage: ». The line says where the cited section names the position asked about, or that the code does not find it there. The module never reads the statement, so a false statement gets the same line as a true one that cites the same passage ([position link](../evidence/2026-12-26-position-link.md)). The judges are not told the position either.

`AgentPanel.tsx` draws the answer on the comparison page, `WhyPanel.tsx` the fixed panel «Warum die Belegantwort», which says why the product page works in another way.

## Edition comparison and import

### In the ingestion service

Two modules of [`services/ingestion/`](../../services/ingestion/) bring dated editions in and compare them. The comparison calls no model. When the Change Analyst starts an import, it runs without `ANTHROPIC_API_KEY` and with the stub embedder, so the AI step of the import pipeline (part of the inherited base) cannot run.

- **`import_manifest` in `manifest.py`** reads a manifest, checks each listed file by its SHA-256 (only the handbook may be absent) and imports the editions, the oldest first, in one transaction: all of them or none. Only the workbook of an edition enters the tariff store ([ADR-021](../adr/021-al-manifest-import.md)).
- **`compare_editions` in `edition_comparison.py`** compares two stored editions and only reads. It refuses when a stored edition does not equal its checked workbook, so a half-finished import cannot look like removed positions ([ADR-023](../adr/023-al-edition-comparison.md)).
- **The workbook texts** are part of the same comparison. Limitations, remarks, rules on cumulation and the laboratory columns are not in the frozen records. The comparison reads them from the checked workbooks and lists each change word for word, without judging it ([ADR-024](../adr/024-al-workbook-text.md)).

### In the commentary tool

- **`change_brief.py`** turns the comparison into one brief for chosen positions: values before and after, the pages of the list and the amendment that state them, the sentences of the commentary that name the position, the dates, and what stays open. No language model takes part; the search model only ranks passages for it ([ADR-029](../adr/029-change-brief.md)).
- **`change_evidence.py`** holds the rules that say which words tie a sentence to a change. The brief, the section reader and the code checks share them, so the three agree.
- **`edition_import.py`** runs the whole import from one click on the comparison page ([ADR-035](../adr/035-edition-import-section-reading.md)). Its six steps: import the tariff records («Tarife importieren»), compare the editions («Fassungen vergleichen»), update the product index («Suchindex aktualisieren»), build a brief for every affected position («Briefs erstellen»), read the commentary by section («Kommentar abschnittsweise lesen»), and link and store the reasons («Begründungen zuordnen und speichern»).
- **`section_reader.py`** is the section reader, the one model step of the import. A local model reads one section of the commentary at a time and answers with sentence numbers only: which sentences state a change and which give its reason. Code takes the wording from the original and checks each link.
- **`analyst_provision.py`** sets up a fresh installation: it fetches each original that is not there yet and the search model, checks them and imports the first edition.
- **`holdout.py`** is the holdout lock. It keeps the test material of the evaluation out of the product and is asked before a document is opened ([chapter 8](08-crosscutting-concepts.md#development-frozen-and-protected-data)).

Without a setting of your own, the section reader asks `qwen3:4b-instruct-2507-q4_K_M`, on the local route and on the Claude route. The other model steps of the local route changed to `qwen3.5:9b-q4_K_M` on 24 December 2026. The section reader kept its model, because the model's name is part of the key of the stored comparison to which the approvals are bound ([ADR-035](../adr/035-edition-import-section-reading.md), last note).

What the section reader links is shown on the comparison page only, and there every sentence the author judged says what he found. The same sentences stand first among the passages a model gets on the comparison arm, on the main page too. The evidence answer does not use them. Measured against the author's judgement its result is poor ([section reader](../evidence/2026-12-24-section-reader.md)). The figures stand in [chapter 10, "Section reader of the import"](10-quality-and-evaluation.md#section-reader-of-the-import).

## API and console

### The API

`analyst_api.py` is one HTTP service for all pages. It calls the modules above and adds no tariff value of its own. It writes a tariff record only through the import, which runs the ingestion service in a process of its own.

| Routes under `/api/v1` | What they give |
|---|---|
| `/health`, `/editions` | the state of the service with the route, the model and whether one is configured, and the editions of the manifest with what is stored |
| `/brief` | the change brief for chosen positions and two editions |
| `/sources/{sha256}`, with `/pages/{page}`, `/pages/{page}/image` and `/cells` | an original after its hash was checked, one page with the marked place, or a row of the workbook |
| `/imports`, `/imports/latest` | start the edition import and follow it |
| `/comparisons`, `/comparisons/{key}`, `/comparisons/{key}/positions/{code}` | the stored comparisons and the brief of each position |
| `/comparisons/{key}/questions`, `/list-check`, `/reading-notes` | the list of questions, and what stands beside an evidence answer |
| `/evidence-answers`, then `/{answer_id}/search`, `/agent` and `/order` | the evidence answer of the product page and its later steps |
| `/agent-runs` | an answer of the comparison arm, for the comparison page and for the main page |
| `/agent-runs/progress/{token}` | the steps of a run that is going on |
| `/stored-runs`, `/stored-runs/{cell}` | the stored runs of 20 December 2026 |

`analyst_trace.py` records a trace of a run when an endpoint for traces is set. Without one it does nothing ([chapter 8](08-crosscutting-concepts.md#tracing)).

### The console pages

| Page | What it shows | Main components, in [`apps/tarifguard/components/analyst/`](../../apps/tarifguard/components/analyst/) unless a folder is named |
|---|---|---|
| `/change-analyst` | the main page with the views «Vorbereitung», «Frage» and «Messung» | the components in `apps/tarifguard/components/ai/`: `QuestionView.tsx`, `PreparationView.tsx`, `MeasurementView.tsx` |
| `/change-analyst/alle-aenderungen` | the product page with the evidence answer | `QuestionPicker.tsx`, `WhoWrites.tsx`, `EvidenceAnswerView.tsx`, `AgentSearchView.tsx`, `OrderView.tsx`, `ReadingNotesView.tsx`, `ListNotices.tsx`, `NumberLookup.tsx` |
| `/change-analyst/vergleichsarm` | the comparison page: import, stored comparison, brief, reasons and the answer a model writes | `ImportPanel.tsx`, `ComparisonOverview.tsx`, `PositionCard.tsx`, `ReasonPanel.tsx`, `AskWith.tsx`, `QuestionEvidence.tsx`, `AgentPanel.tsx`, `WhyPanel.tsx`, `SourceViewer.tsx` |
| `/change-analyst/gespeichert` | the list of the stored runs | the page itself, [`apps/tarifguard/app/change-analyst/gespeichert/page.tsx`](../../apps/tarifguard/app/change-analyst/gespeichert/page.tsx) |
| `/change-analyst/gespeichert/{cell}` and `/change-analyst/vergleichsarm/gespeichert/{cell}` | one stored run of the product page or of the comparison arm | `StoredRunView.tsx` |

What a model decided or wrote stands on a marked surface of its own, apart from official values and quoted sentences.

### Stored runs of 20 December 2026

Twelve live runs of that day can be opened again: eight of the product page and four of the comparison arm. They come from files in the repository, each pinned by its SHA-256. Opening one asks no model, no judge and no store, and each run is labelled «GESPEICHERT» with its route, model and date. The main page opens one of them, V02, for the pair 4700.00 and 1368.00. There the run comes from its file as everywhere; when a comparison is stored, code builds the answer beside it anew ([the runs and their record, in German](../evidence/2026-12-20-agent-live/README.md)).

- `stored_runs.py` serves the runs and says when one is not shown, for example because a sentence in it is no longer approved as on that day.
- `stored_shape.py` holds the form that the answers had on that day, so a later change of the product cannot alter them.

### Mock

Route C starts the console with recorded or hand-written answers instead of the API, labelled as a mock. For the six prepared questions it plays answers recorded with the author's approvals in force; nothing is approved, found or written while it runs, and of the main page's steps only the answer by code appears. [Chapter 7](07-deployment-view.md#three-routes) describes it beside the other two routes.

## Stores and manifests

### What the Change Analyst keeps

| Store | Module | What it holds |
|---|---|---|
| Tariff store | part of the inherited base | the frozen records of the imported editions; the Change Analyst reads them, and only the import adds some |
| Analyst store | `analyst_store.py` | import jobs, section readings, model calls of the import, stored comparisons and a brief for each affected position. Readings, model calls, comparisons and briefs are written once under their key, so after a complete import a second import of unchanged files adds none of them; each import adds its own job. A section whose reading failed is not kept and is read again, and a comparison whose reading failed is replaced by a later successful one. |
| Product index | `product_index.py`, on the code of `passage_index.py` | the passages of the commentaries on the imported editions, with their vectors. Both ways to an answer search here when a stored comparison is asked about. |
| Development index of goal Z1 | `passage_index.py` | the passages of the BAG commentaries from 2021 on and of the handbook, for measuring the search. The product does not read it. |

![Code reads two PDFs with 13 pages and cuts them into 43 passages, each with its page and section. A search model turns each passage into 1,024 numbers. The index is searched by word and by meaning. Below, one real row of each table: document, passage, embedding and revision in store.db, and in al.db the tariff values, which are looked up by position number and never by similarity.](../diagrams/pdf-to-vector.svg)

*From the PDF to the vector, with one passage followed through the tables. Source: the stored outputs of steps 2 to 5 of the [notebook of the pipeline](../../notebooks/ai-pipeline/README.md), 28 December 2026.*

The picture keeps its date and shows seven of the tables. An installation has two files today and sixteen tables in them. The picture and the notebook call the files `al.db` and `store.db`; where they lie in an installation stands in [chapter 7](07-deployment-view.md#stores).

| File | Table | What it is for |
|---|---|---|
| `al.db`, the tariff store of the inherited base | `tariff` | the frozen records: one row per position and version, with its tax points |
| `al.db` | `audit_log` | what happened to each record, with its `record_hash` |
| `store.db`, the analyst store | `import_job` | each start of an import, with its steps and its result |
| `store.db` | `section_reading` | what the section reader answered for one section of the commentary |
| `store.db` | `model_call` | the calls of a model during an import, with tokens and time |
| `store.db` | `comparison` | one stored comparison of two editions, under its key |
| `store.db` | `position_brief` | the change brief of each affected position of a comparison |
| `store.db`, the product index, each name with the prefix `analyst_index_v3_` | `document` | each commentary, by the SHA-256 of its bytes, with its edition and address |
| `store.db`, the same prefix | `page` | the pages of a document and whether each could be read |
| `store.db`, the same prefix | `passage` | the text of each passage with its page, section and length in tokens |
| `store.db`, the same prefix | `embedding` | the vector of each passage text, for one search model |
| `store.db`, the same prefix | `revision` | each published state of the index, with its settings |
| `store.db`, the same prefix | `revision_document` | which documents belong to a revision, and which of their parts were left out |
| `store.db`, the same prefix | `revision_passage` | which passages belong to a revision |
| `store.db`, the same prefix | `pointer` | which revision is in force |
| `store.db`, the same prefix | `stated_date` | every effective date once stated for a document; the seal for sources from 1 January 2027 on judges by all of them |

A tariff value is looked up by its position number and never by similarity. The index can also live in PostgreSQL with pgvector, with the same code ([ADR-031](../adr/031-passage-index.md)).

The two indexes are kept in schemas of their own ([ADR-031](../adr/031-passage-index.md)). Two modules shape the product's passages:

- `product_passages.py` makes a passage match the printed page: a footnote becomes a passage of its own, and a heading over several lines stays one title.
- `passage_links.py` says which passages belong together, for example the two sides of a page break that cuts a sentence.

Where the files lie and which variables name them stands in [chapter 7](07-deployment-view.md#stores).

### Manifests

A manifest is a tracked JSON file. The originals it pins are not committed to the repository on GitHub.

| File or folder in [`data/manifests/`](../../data/manifests/) | What it pins |
|---|---|
| `bag-al.json` | the manifest of the product: the editions of 1 January 2026 and 1 July 2026 with their documents, and the handbook |
| `bag-al-start.json` | the start of an installation: the edition of 1 January 2026 and the handbook, so that the second edition can be imported from the browser |
| `bag-al-commentaries-2026.json` | the checked records that admit the two commentaries of 2026 to the product |
| `bag-al-2024-2025.json` | four earlier editions, each with its workbook and commentary |
| `bag-al-commentaries-2021-2023.json` | ten earlier commentaries |
| [`data/manifests/index-dates/`](../../data/manifests/index-dates/) | the publication dates for the development index, with the record of the BAG page they come from |
| `bag-al-2027.json` | pinned test material of the evaluation, not imported ([ADR-036](../adr/036-evaluation-data-and-judges.md)) |

### Approvals files

Two files hold what the author approved, and the API reads both together:

- [The first approvals file](../evidence/2026-12-20-evidence-answer/approvals.json) for the four positions and two pairs of the prepared questions ([evidence answer, in German](../evidence/2026-12-20-evidence-answer.md)).
- [The second approvals file](../evidence/2026-12-25-second-round-fixes/approvals.json) for the other changed positions, two rows that replace earlier ones, and the forms at the top of the answers. The API accepts this file only with the SHA-256 written in its code ([second round](../evidence/2026-12-25-second-round-fixes.md)).

### Books and run records

- **Books.** Each route has its own ledger, `analyst-claude-ledger.jsonl` or `analyst-local-ledger.jsonl`, and beside it one for each model step of the product page. The research runs have ledgers of their own in [`tools/commentary_rag/results/`](../../tools/commentary_rag/results/), which the product never touches. The rules, and what no ledger holds, stand in [chapter 8](08-crosscutting-concepts.md#books-and-spending-protection).
- **Run records.** Each brief and each answer of the comparison arm writes one JSON file under its run ID. For an answer it also keeps the statements that were withheld.

## Experiment outside the answer path

### The change extractor of goal Z3

The change extractor asked whether a small local model, trained further with LoRA, takes structured change records out of a commentary sentence better than the same model without that training. It is an experiment and no part of the product: no page calls it, it computes no tariff value and it writes to no store ([ADR-034](../adr/034-change-extractor.md)).

- `change_extractor.py` holds the contract: how a sentence is put to the model, how its answer is read, and a variant with fixed patterns and no model.
- The modules `extractor_*.py` build the data, train the adapters, measure them and compare the two versions of the data.
- `extractor_context.py` hands the records to variant C of the evaluation Z4, marked as model output.

The results stand in [chapter 10, "LoRA experiment"](10-quality-and-evaluation.md#lora-experiment).

### The evaluation code of goals Z4 and Z5

[`tools/commentary_rag/z4/`](../../tools/commentary_rag/z4/) answers a frozen set of questions in three variants (fixed retrieval, the agent, and the agent with records of the change extractor) and scores the answers ([ADR-036](../adr/036-evaluation-data-and-judges.md)). It is no part of an answer. One module has a second use: the source check of the comparison arm sends its requests with the transport classes of `z5_typed.py`.

It has run three times with models: a smoke run on an invented development set on 8 December 2026, the protected run on 9 and 10 December 2026, and a control with planted errors on 11 December 2026 ([`tools/commentary_rag/z4/README.md`](../../tools/commentary_rag/z4/README.md); [record of the last two](../evidence/2026-12-11-z4-primary-run.md)). How such a run goes stands in [chapter 6](06-runtime-view.md#evaluation-run), its results in [chapter 10, "Frozen questions and model judges"](10-quality-and-evaluation.md#frozen-questions-and-model-judges).

## Map of the commentary tool

[`tools/commentary_rag/`](../../tools/commentary_rag/) holds 101 Python modules directly in the folder, counted on 30 December 2026 without the tests (`test_*.py`) and their set-up file `conftest.py`. Start with these five:

- `change_brief.py`: what changed for a position, from official files and without a language model.
- `evidence_answer.py`: the answer of the product page, built by code.
- `retrieval.py`: the hybrid search, keywords and meaning in one ranking.
- `evidence_agent.py`: the loop in which a model searches again and writes, on the comparison arm and the main page.
- `analyst_api.py`: the HTTP service that brings these to the console.

Each module stands once in the table. The third column shortens the first sentence of the module's own description. The groups are an ordering for the reader; the files lie side by side.

| Group | Module | What it does |
|---|---|---|
| Corpus and search | `corpus.py` | reads the pinned commentary PDFs and cuts them into passages that never cross a page |
| Corpus and search | `retrieval.py` | ranks passages by BM25, by multilingual-e5 and by both fused (hybrid search) |
| Corpus and search | `passage_index.py` | the passage index of goal Z1, which grows by revisions |
| Corpus and search | `product_index.py` | the product index: the import fills it, the agent searches it |
| Corpus and search | `product_passages.py` | makes the product's passages match the printed page |
| Corpus and search | `passage_links.py` | says which passages belong together |
| Corpus and search | `handbook_passages.py` | cuts the handbook into passages that can be cited |
| Corpus and search | `layout_probe.py` | diagnostic: page geometry beside the text the tool reads |
| Corpus and search | `liteparse_ocr.py` | diagnostic: an optional local text recognition, beside the tool |
| Change brief | `change_brief.py` | one readable brief for selected positions between two editions |
| Change brief | `change_evidence.py` | what one commentary sentence says about one official change |
| Agent | `evidence_agent.py` | the loop for one question on the comparison arm, and the conditions it was compared under |
| Agent | `evidence_search.py` | the one tool of that loop, a search that only reads |
| Agent | `product_evidence.py` | the evidence for a new answer of the comparison arm: the brief's checked sources come first |
| Agent | `agent_search.py` | the agent's search decision on the product page |
| Agent | `generation.py` | cited answers from passages: the request, the answer schema and the ledger |
| Agent | `local_provider.py` | Ollama behind the interface that the loop speaks |
| Agent | `run_question.py` | runs one question with ten fixed passages or with the agent |
| Evidence answer | `evidence_answer.py` | the answer that code builds from stored, checked evidence |
| Evidence answer | `evidence_cut.py` | one sentence of the commentary as data |
| Evidence answer | `approval_sheet.py` | the approval sheet: which sentences the answer may show |
| Evidence answer | `evidence_forms.py` | the short statements about one change, in approved wording |
| Evidence answer | `evidence_coverage.py` | checks whether a place that names a changed position is left out |
| Evidence answer | `evidence_questions.py` | the questions the page offers beside its six prepared ones |
| Evidence answer | `evidence_queries.py` | the question vectors of the simple search, recorded once |
| Evidence answer | `evidence_order.py` | the model's order of the sentences: a reordering, nothing else |
| Evidence answer | `evidence_fixtures.py` | writes the recorded test data of the evidence answer |
| Evidence answer | `list_check.py` | beside the answer: do the two files of the list say the same, and what is proven of a number |
| Evidence answer | `reading_notes.py` | beside the answer: what a quoted sentence refers to |
| Release gate and judges | `answer_gate.py` | the release gate: the one place that decides what a user may see |
| Release gate and judges | `brief_confirmation.py` | the code's own confirmation of a statement that repeats checked facts |
| Release gate and judges | `claim_verifier.py` | the source check: each statement judged against its passages |
| Release gate and judges | `number_guard.py` | every number of a statement has to be printed at its source |
| Release gate and judges | `second_check.py` | the second check on top of the gate |
| Release gate and judges | `judge_v2.py` | the judge behind the second check: a verdict with quoted evidence |
| Release gate and judges | `attribution.py` | whether a statement stands beside the position its passages are about |
| Release gate and judges | `statement_text.py` | the check of the text, including references to a removed statement |
| Release gate and judges | `position_link.py` | where the commentary names the asked position; decides nothing |
| Release gate and judges | `position_check.py` | the third check: whether a statement applies to the position asked about; off on both routes |
| Release gate and judges | `position_tie.py` | where the commentary ties the cited passages to that position, for the third check; off on both routes |
| Release gate and judges | `claim_calibration.py` | measurement: chooses the thresholds of the source check on development data |
| Release gate and judges | `judge_questions.py` | measurement of the second judge: its five new development questions |
| Release gate and judges | `judge_runs.py` | measurement of the second judge: every statement through every variant |
| Release gate and judges | `judge_v0.py` | measurement of the second judge: the source check on the same statements |
| Release gate and judges | `judge_eval.py` | measurement of the second judge: computes its tables offline |
| Release gate and judges | `judge_decision.py` | measurement of the second judge: what the five rules say about each variant |
| Release gate and judges | `judge_effort.py` | measurement of the second judge: tokens, seconds and cut-off answers |
| Release gate and judges | `judge_tables.py` | measurement of the second judge: its tables as text |
| Edition import | `edition_import.py` | one action in the browser brings in an approved edition |
| Edition import | `section_reader.py` | reads the commentary section by section and links changes to sentences |
| Edition import | `analyst_store.py` | the store: import jobs, readings, model calls, comparisons and briefs |
| Edition import | `analyst_provision.py` | sets up an installation from public sources only |
| Edition import | `holdout.py` | the holdout lock as the product enforces it |
| Edition import | `judged_reading.py` | whether a stored comparison holds the reading the author judged on 24 December 2026 |
| Edition import | `import_reader.py` | decides which reader the import asks: the small local model, or the larger model with a critic |
| Edition import | `reviewed_reader.py` | the larger reader, which reads one official change at a time, and the critic, which can only strike its reasons |
| Edition import | `reviewed_change.py` | tells an official change word by word for that reader, by code |
| Edition import | `shown_sentence.py` | shows a commentary sentence without the heading lines and footnote digits the parser left in it |
| LoRA extractor | `change_extractor.py` | the contract of the extractor: request, strict reading, variant with fixed patterns |
| LoRA extractor | `extractor_dataset.py` | training and development data from the frozen split |
| LoRA extractor | `extractor_dataset_v2.py` | the second version of the data, with the author's corrections |
| LoRA extractor | `extractor_rules_v2.py` | two rules of the training data, corrected after his hand check |
| LoRA extractor | `extractor_sheet_check.py` | checks the unchanged positions of the data in three language sheets |
| LoRA extractor | `extractor_records.py` | builds the records of a next data version without the known causes of wrong labels; nothing is trained on them |
| LoRA extractor | `extractor_mlx.py` | training and generation on Apple silicon |
| LoRA extractor | `extractor_export.py` | exports the adapter to another format and checks it against the original |
| LoRA extractor | `extractor_metrics.py` | the frozen measures and the decision rule H2 |
| LoRA extractor | `extractor_dev_report.py` | the comparison on the development families |
| LoRA extractor | `extractor_test_eval.py` | the frozen evaluation on the test families, which has not run |
| LoRA extractor | `extractor_v2_decision.py` | the frozen rule that compares the adapters of both data versions |
| LoRA extractor | `extractor_v2_runs.py` | two further runs of the model that this comparison needs |
| LoRA extractor | `extractor_v2_recount.py` | compares the evidence page of the second version with its files |
| LoRA extractor | `extractor_context.py` | variant C of Z4: extractor records beside passages, marked as data |
| Evaluation and replays | `evaluation.py` | development cases and measures for the search |
| Evaluation and replays | `run_eval.py` | records the comparison of the rankings on the real commentaries |
| Evaluation and replays | `run_index_eval.py` | measures the passage index of goal Z1 on the development cases |
| Evaluation and replays | `run_generation.py` | the recorded first run of cited answers |
| Evaluation and replays | `answers.py` | checks by code on those answers |
| Evaluation and replays | `run_comparison.py` | compares two fixed searches and the agent on a set of questions |
| Evaluation and replays | `phase4_scoring.py` | scores the runs of the exploratory extension by code |
| Evaluation and replays | `training_inventory.py` | counts what earlier commentaries offer as training data |
| Evaluation and replays | `sign_test_power.py` | the exact power of a planned statistical test |
| Evaluation and replays | `gate_replay.py` | replays recorded answers through the release gate |
| Evaluation and replays | `guard_replay.py` | what a version of the number guard changes for recorded answers |
| Evaluation and replays | `passage_replay.py` | what the product's own passages change for recorded runs |
| Evaluation and replays | `place_replay.py` | where the statements of recorded runs have their place |
| Evaluation and replays | `second_check_replay.py` | replays recorded answers through the second check |
| Evaluation and replays | `second_check_runs.py` | the live runs for the acceptance of the second check |
| Evaluation and replays | `facts_runs.py` | the live runs for the facts beside the question, counted by fixed rules |
| Evaluation and replays | `decision_export.py` | every recorded decision of the release gate, one row per statement |
| Evaluation and replays | `product_side.py` | replays recorded runs over briefs and passages built again |
| Evaluation and replays | `originals_check.py` | compares the product's passages with the two commentaries |
| API and traces | `analyst_api.py` | the HTTP service of the Change Analyst |
| API and traces | `analyst_trace.py` | traces of the API: one per run, named by its run ID |
| API and traces | `run_progress.py` | what a run has done so far, for the page that waits for it |
| API and traces | `console_preparation.py` | writes what the view «Vorbereitung» of the main page shows |
| API and traces | `console_rules.py` | writes the rules of the model as the main page shows them |
| API and traces | `stored_runs.py` | the twelve stored runs of 20 December 2026, from files in the repository |
| API and traces | `stored_shape.py` | the frozen form of the product page's answers of that day |
| API and traces | `build_console_fixture.py` | builds the console's test data from the tool's own code |
| API and traces | `trace_demo.py` | an invented trace of the agent, offline |

The subfolders:

- [`tools/commentary_rag/z4/`](../../tools/commentary_rag/z4/): the evaluation of goals Z4 and Z5, described above.
- [`tools/commentary_rag/phase4/`](../../tools/commentary_rag/phase4/): the frozen conditions, rating rules and thresholds of the exploratory extension of the agent ([ADR-027](../adr/027-coverage-decision.md)).
- [`tools/commentary_rag/split/`](../../tools/commentary_rag/split/): the frozen split of the commentary material into training, development and test, with the script that builds it.
- [`tools/commentary_rag/ocr_compare/`](../../tools/commentary_rag/ocr_compare/): a comparison of three ways to read a page of an amendment, on development pages; no product code uses it ([ADR-032](../adr/032-intake-parser-routing.md)).
- [`tools/commentary_rag/probe_records/`](../../tools/commentary_rag/probe_records/): the scripts that rebuild the input for the training of the change extractor.
- [`tools/commentary_rag/templates/`](../../tools/commentary_rag/templates/): the pinned chat template of the base model of that experiment.
- [`tools/commentary_rag/results/`](../../tools/commentary_rag/results/): recorded results of measurements and the ledgers of the research runs.

## Sources

Decisions:

- [ADR-021](../adr/021-al-manifest-import.md), dated import from a manifest
- [ADR-023](../adr/023-al-edition-comparison.md) and [ADR-024](../adr/024-al-workbook-text.md), edition comparison and workbook texts
- [ADR-025](../adr/025-commentary-retrieval.md) and [ADR-026](../adr/026-commentary-evidence-search.md), search in the commentary and the agent of the comparison arm
- [ADR-027](../adr/027-coverage-decision.md), the extension of the agent that was explored and closed
- [ADR-029](../adr/029-change-brief.md), change brief
- [ADR-030](../adr/030-change-analyst-api.md) with its addenda, API, release gate and what stands beside the answer
- [ADR-031](../adr/031-passage-index.md) and [ADR-032](../adr/032-intake-parser-routing.md), passage index, and how pages of an amendment could be read
- [ADR-033](../adr/033-local-models.md), local models
- [ADR-034](../adr/034-change-extractor.md), change extractor
- [ADR-035](../adr/035-edition-import-section-reading.md), edition import and section reader
- [ADR-036](../adr/036-evaluation-data-and-judges.md), the evaluation Z4 and its data
- [ADR-037](../adr/037-evidence-answer.md), the evidence answer, with the note of 28 December 2026 on the main page

Evidence and working pages:

- [Evidence answer, 20 December 2026, in German](../evidence/2026-12-20-evidence-answer.md)
- [Live runs of 20 December 2026, in German](../evidence/2026-12-20-agent-live/README.md)
- [All changed positions, 24 December 2026](../evidence/2026-12-24-all-changed-positions.md)
- [Section reader, 24 December 2026](../evidence/2026-12-24-section-reader.md)
- [Short answers, 25 December 2026](../evidence/2026-12-25-short-answers.md)
- [Second round, 25 December 2026](../evidence/2026-12-25-second-round-fixes.md)
- [List notices, 25 December 2026](../evidence/2026-12-25-list-notices.md) and [position look-up, 25 December 2026](../evidence/2026-12-25-position-lookup.md)
- [Position link, 26 December 2026](../evidence/2026-12-26-position-link.md)
- [One page shows how the AI system works, 28 December 2026, in German](../evidence/2026-12-28-ai-engineering-console.md) and [known faults repaired, 29 December 2026](../evidence/2026-12-29-known-faults-repaired.md)
- [The check on the asked position, 29 December 2026](../evidence/2026-12-29-position-check/README.md)
- [Evaluation Z4, 11 December 2026](../evidence/2026-12-11-z4-primary-run.md)
- [Change Analyst: start, routes, checks](../agents/change-analyst.md)
- [CAS AI Engineering: the steps of the project work](../agents/cas-ai-engineering.md)

Code and data named here: [`tools/commentary_rag/`](../../tools/commentary_rag/) with its [`README.md`](../../tools/commentary_rag/README.md), [`services/ingestion/src/tarifhub_ingest/ingestion/`](../../services/ingestion/src/tarifhub_ingest/ingestion/), [`apps/tarifguard/`](../../apps/tarifguard/), [`data/manifests/`](../../data/manifests/), [`notebooks/ai-pipeline/README.md`](../../notebooks/ai-pipeline/README.md), [`notebooks/z6-change-analyst/README.md`](../../notebooks/z6-change-analyst/README.md) and [`ABGRENZUNG.md`](../../ABGRENZUNG.md).

<!-- page-navigation-end:start -->

Previous: [4. Solution strategy](04-solution-strategy.md) · [Contents](../index.md) · Next: [6. Runtime view](06-runtime-view.md)

<!-- page-navigation-end:end -->
