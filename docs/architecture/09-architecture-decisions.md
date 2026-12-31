# Architecture decisions

<!-- page-navigation-top:start -->

Previous: [8. Crosscutting concepts](08-crosscutting-concepts.md) · [Contents](../index.md) · Next: [10. Quality requirements and evaluation](10-quality-and-evaluation.md)

<!-- page-navigation-top:end -->

This chapter is the map of the decision records (ADRs) of the project work: what was decided at each step, why, and which record holds it. The detailed reasoning stands in [chapter 4](04-solution-strategy.md); the results stand in [chapter 10](10-quality-and-evaluation.md). Where a later note in a record changed the decision, the text below gives the newer state and its date.

## Decisions by step

| Step | Records | Argued in [chapter 4](04-solution-strategy.md) |
|---|---|---|
| Data | ADR-021, ADR-023, ADR-024 | [Comparison and change brief](04-solution-strategy.md#comparison-and-change-brief) |
| Retrieval | ADR-025, ADR-031, ADR-032 | [Retrieval](04-solution-strategy.md#retrieval) |
| Agent | ADR-026, ADR-027, ADR-028 | [Agent](04-solution-strategy.md#agent) |
| Change brief, API and import | ADR-029, ADR-030, ADR-035 | [Comparison and change brief](04-solution-strategy.md#comparison-and-change-brief), [Comparison arm](04-solution-strategy.md#comparison-arm) |
| Local models and the LoRA experiment | ADR-033, ADR-034 | [Model routes](04-solution-strategy.md#model-routes), [LoRA beside the product](04-solution-strategy.md#lora-beside-the-product) |
| Evaluation | ADR-036 | [Evaluation design](04-solution-strategy.md#evaluation-design) |
| Answer of the product page | ADR-037 | [Answer of the product page](04-solution-strategy.md#answer-of-the-product-page) |

### Data: dated editions, compared by code

A reader who asks what changed needs two editions of the Analysenliste, the Swiss list of laboratory analyses, that are complete and carry the right date. The file names of the Federal Office of Public Health (BAG) carry no date a program can read, and a frozen record cannot be rewritten.

[ADR-021](../adr/021-al-manifest-import.md) therefore imports an edition only through a manifest that dates it and pins every document by path, SHA-256 and BAG address. The whole import is one transaction, so a failure leaves no half edition behind. Since 23 December 2026 one listed document may be absent: the handbook, because the product does not read it. Every other listed document stays necessary, and a file with other bytes is refused.

[ADR-023](../adr/023-al-edition-comparison.md) compares two editions by code and refuses unless both stored editions equal their full lists, checked by SHA-256. An endpoint over the stored rows alone was rejected, because it cannot tell an unfinished import from a position that is really gone.

[ADR-024](../adr/024-al-workbook-text.md) adds the published texts of the workbook that the frozen record does not carry, for example «Limitationen». Each literal change is listed with its cells. Code does not say whether a change is editorial or substantive, because the workbook does not say it either.

The argument: [Comparison and change brief](04-solution-strategy.md#comparison-and-change-brief). The parts: [Edition comparison and import](05-building-block-view.md#edition-comparison-and-import).

### Retrieval: passages with their source

[ADR-025](../adr/025-commentary-retrieval.md) cuts the BAG commentaries into passages that keep edition, document hash, page and section, and ranks them by keywords (BM25) and by meaning (multilingual-e5), fused by rank. Everything lives in [`tools/commentary_rag/`](../../tools/commentary_rag/), outside the services, so that no client of a language model comes near the value path. Ranking by meaning alone was rejected, because BM25 keeps a position number such as 1368.00 as one term.

[ADR-031](../adr/031-passage-index.md) replaces the passages in memory by an index with revisions, so that a citation still opens the text it cited after a document was corrected. The database selects the candidates by edition, role and date, and the application ranks them exactly. The same code runs on PostgreSQL and on one SQLite file; a native start keeps its store in SQLite ([ADR-035](../adr/035-edition-import-section-reading.md), note of 13 December 2026).

Later notes in ADR-031 matter for the state on this branch:

- Since 15 December 2026 the product cuts its own passages, with each footnote apart. The passages of the evaluation stay unchanged.
- Since 20 December 2026 the development index can hold the handbook. The product index still takes the commentaries only.
- On 26 December 2026 the reranker was decided: it stays out, because the gain that a rule of 2 December asked for was not reached. This does not call the rankings equal. The search in use had left only three of 76 search questions open on the first five passages, so no ranking could have become clearly better. The figures: [chapter 10, "Retrieval and cited answers"](10-quality-and-evaluation.md#retrieval-and-cited-answers).
- On 29 December 2026 a note in ADR-031 recorded the experiment with a context line: both advantages were shown by its rule, the one over a heading set by code does not hold in a recount made afterwards, and the index stays unchanged.
- Since 29 December 2026 every effective date once stated for a document is kept, and the seal for sources from 2027 on judges by all of them.

[ADR-032](../adr/032-intake-parser-routing.md) describes how pages could be routed to different parsers, with character recognition for scanned pages. It was measured on four pages and not implemented. It is kept as a record, and its rule for choosing the route is untested.

The argument: [Retrieval](04-solution-strategy.md#retrieval).

### Agent: one tool, bounds in code

[ADR-026](../adr/026-commentary-evidence-search.md) lets a model search the commentary again when evidence is missing. The model writes the search words; code fixes everything else. The agent has one read-only tool and, per attempt, at most two search rounds, at most three generation calls and at most ten different passages, the first five included. On the comparison arm the Claude route may ask a question a second time, so one question can take up to four searches and six calls (note of 23 December 2026). A framework (LangGraph, LlamaIndex) or several agents were rejected as "new dependencies and orchestration for one tool and two rounds". Two agents in a LangGraph graph were tried later, beside the product and for another task ([experiment](../evidence/2026-12-28-reason-review.md)).

Two later notes change how this record is to be read:

- It describes the loop of the comparison arm, where a model writes; since 28 December 2026 the main page runs this loop too. The product page has a loop of its own ([`tools/commentary_rag/agent_search.py`](../../tools/commentary_rag/agent_search.py)), in which a model only decides whether to search again, at most twice, and with which words.
- The two searches hold per attempt, and since 29 December 2026 one time of 870 seconds holds for the whole question. On the Claude route the comparison arm asks once more when the first answer was lost to thinking; that attempt has its own searches and gets the time that is left. The local route asks once. The author decided this on 28 December; until then each attempt had a deadline of its own.

On 21 December 2026 the simple search and the agent were compared on the product page. By a rule registered before the first counted run the simple search stays the default, because both showed the same answer and the agent took longer. The figures: [chapter 10, "Simple search and agent on the product page"](10-quality-and-evaluation.md#simple-search-and-agent-on-the-product-page).

[ADR-027](../adr/027-coverage-decision.md) explored an extension, condition D: the model has to list which parts of the question its passages cover before it searches or answers. It ran live once, on 29 November 2026, with 19 cases. The primary outcome was not established, so the record is closed as exploratory and the product does not use the extension. [ADR-028](../adr/028-phase4-books.md) gave that run books of its own with a limit of USD 40, because its worst case did not fit the earlier books. The result: [chapter 10, "Phase 4 extension"](10-quality-and-evaluation.md#phase-4-extension).

The argument: [Agent](04-solution-strategy.md#agent). The limits side by side: [Search loops and their limits](06-runtime-view.md#search-loops-and-their-limits).

### Change brief, API and import

[ADR-029](../adr/029-change-brief.md) joins the values of both editions with the BAG's documents in one change brief, without a generative model. A figure in the commentary is quoted beside the frozen value and never confirms it, because which position a pair of numbers in prose belongs to is the reader's judgement. Since 3 December 2026 the brief also links a sentence that names no position but carries the words of the position's text change.

[ADR-030](../adr/030-change-analyst-api.md) serves the brief to the console through an API. An original is served only after its SHA-256 matched the manifest. The provider of a model is set on the server and never chosen by the browser. Its later notes hold most of the product's history:

- **Comparison arm.** Since 15 December 2026 an answer written by a model leaves the API only through the release gate, which fails closed. Since 17 December a second check stands on top of it. It is enforced on both routes, on the local route by the author's decision and not because a measurement passed ([What each check stops](08-crosscutting-concepts.md#what-each-check-stops)).
- **Main page.** The notes of 28 December 2026 say how a page follows a run while it goes on: from a closed list of steps, without a statement, a citation or a verdict before the release gate is through.
- **Product page.** The notes of 24 and 25 December widen the evidence answer to every changed position, bind an approval to the content of its change and add the approved statement forms at the top. Three things stand beside the answer and never in it: notices where the two files of the list differ, the look-up of any position number, and reading notes.
- **Gap that stays.** Whether a cited passage gives the reason a model asserts was measured on 25 December and not built into the code. It is a documented limit of the comparison arm ([chapter 11, "Residual risks for a user"](11-risks-and-limits.md#residual-risks-for-a-user)).

[ADR-035](../adr/035-edition-import-section-reading.md) lets a reader start the import of an approved edition from the browser. Tariff values still change only through the manifest import of ADR-021. Then a local model, the section reader, links sentences of the commentary to the changes. It answers with sentence numbers only, so every quote comes from the original. Measured against the author's judgement of ten changes on 24 December 2026 the result was poor: of the 8 sentences the reader shows as a reason he confirmed 3, and of the 10 reasons he found it shows 3 (one pair of editions, judged by the author alone, not blinded). Since then the comparison page calls the role «Grund laut Modell»; the reader itself is unchanged, because there is no second pair of editions to check a change on. The answers of the product page do not use it. The figures: [chapter 10, "Section reader of the import"](10-quality-and-evaluation.md#section-reader-of-the-import). On 29 December 2026 an experiment beside the product compared two models for a narrower task of this kind: of 30 other changes a larger model read 23 error-free and the small one 7. It changed nothing in the product ([experiment](../evidence/2026-12-28-reason-review.md)).

The arguments: [Comparison and change brief](04-solution-strategy.md#comparison-and-change-brief) and [Comparison arm](04-solution-strategy.md#comparison-arm).

### Local models and the LoRA experiment

[ADR-033](../adr/033-local-models.md) chose a small local model for runs without a key and without cost. Its title still names Qwen3-4B, and since 24 December 2026 the local route has two models:

- `qwen3.5:9b-q4_K_M` for the agent, for «Modell ordnet» and for the comparison arm. The change rests on four limits that were fixed before the first counted run, and the model held all four. It does not rest on the older rule of 13 December: on the code of 24 December the new model misses one of its six conditions, and the old one meets all six. Nobody showed that the larger model writes better supported statements.
- `qwen3:4b-instruct-2507-q4_K_M` for the section reader, because its name is part of the key under which the approvals of the product page hold. The LoRA experiment stays on Qwen3-4B as well.

A note of 27 December keeps two things apart. The live demo uses the Claude API with `claude-opus-5-5` as its main path, by the author's decision of 12 December. The software starts on the local route when nothing is set, because that route needs no key. The record does not claim that one route answers better than the other. The measurements: [chapter 10, "Local models"](10-quality-and-evaluation.md#local-models).

[ADR-034](../adr/034-change-extractor.md) keeps the change extractor, a model fine-tuned with LoRA, as an experiment outside the value path. Whether the adapter improves the extraction (hypothesis H2) is not decidable on the material so far, and the test evaluation has not run. Training data written by a teacher model were rejected, because they add no independent evidence beyond the families of the split and need a paid budget. The result: [chapter 10, "LoRA experiment"](10-quality-and-evaluation.md#lora-experiment).

The arguments: [Model routes](04-solution-strategy.md#model-routes) and [LoRA beside the product](04-solution-strategy.md#lora-beside-the-product).

### Evaluation

[ADR-036](../adr/036-evaluation-data-and-judges.md) fixes how the answers of the evaluation Z4 are scored: four model judges of other families than the generator, code that computes every score, and one human reference against which each judge is measured. One judge alone was rejected, because its blind spots would be the result.

The set has 20 questions over five test families. Claude drafted them; the author checked them himself, by hand, and released them. It was frozen on 8 December 2026, before any run on it. The documents of the edition of 1 January 2027 are reserved as test material, and the product stays locked from them.

The record names its own limit. The judges are measured against the author's ratings. A specialist with tariff experience rated the same 20 answers blind: 14 of 20 verdicts are the same, Cohen's kappa 0.45. A note of 29 December 2026 records that `gpt-6.3-astra`, with the instruction of December, clearly missed both thresholds on 100 new answers and 60 of a reserve; the instruction, the judges and the thresholds stay ([the judges against 100 more answers](../evidence/2026-12-29-judge-more-answers/README.md)). Another note of that day records a third check that is told the position asked about: built, frozen and switched off on both routes; its measurement on new statements had too few cases to decide ([the check on the asked position](../evidence/2026-12-29-position-check/README.md)). The results: [chapter 10, "Frozen questions and model judges"](10-quality-and-evaluation.md#frozen-questions-and-model-judges) and [chapter 10, "Human ratings"](10-quality-and-evaluation.md#human-ratings).

The argument: [Evaluation design](04-solution-strategy.md#evaluation-design).

### Answer of the product page

[ADR-037](../adr/037-evidence-answer.md) changes who writes the answer. Until 20 December 2026 a model wrote it and the release gate filtered it. Since then code builds the answer on the product page from frozen values, official texts and commentary sentences that the author approved. No model writes, checks or releases anything in it.

The reason is a count of 19 December: of 71 statements that had passed every check, 35 were not fully supported in the author's reading. The limits of that reading belong beside it: development material, one reader who builds the system, and no pass rate, because withheld statements were not judged. The price of the decision is one prepared comparison and a human approval for each sentence.

The answer a model writes was not deleted. It stays as the comparison arm on a page of its own, labelled «Modell schreibt (Vergleichsweg)». A note of 28 December 2026 records that the main page shows released statements of the same arm as a labelled draft, beside an excerpt of the answer that code builds. The results of the product page: [chapter 10, "Answers of the product page"](10-quality-and-evaluation.md#answers-of-the-product-page).

The argument: [Answer of the product page](04-solution-strategy.md#answer-of-the-product-page).

### Development tooling

[ADR-020](../adr/020-codex-seat-model-lifecycle.md) stands apart: it records which model holds the seat of the independent reviewer from 15 July 2026 on. That is a choice of the development process, not of the product.

## Register

The status is copied from each record, up to its first bracket. The bracket itself, with the dates and limits, stands in the record.

<!-- adr-register:start -->

| ADR | Title | Status |
| --- | --- | --- |
| [ADR-020](../adr/020-codex-seat-model-lifecycle.md) | Codex seat model lifecycle (gpt-5.5, then gpt-5.6-sol from 15 Jul 2026) | accepted, switch executed |
| [ADR-021](../adr/021-al-manifest-import.md) | Import dated BAG AL editions from a hash-checked manifest, one transaction per batch | Accepted |
| [ADR-023](../adr/023-al-edition-comparison.md) | Compare AL editions in ingestion, against their hash-verified full lists | Accepted |
| [ADR-024](../adr/024-al-workbook-text.md) | Compare selected uncarried AL columns as published text, read from the verified workbooks | Accepted |
| [ADR-025](../adr/025-commentary-retrieval.md) | Retrieve BAG commentary passages and generate cited explanations in `tools/`, outside the tariff services | Accepted |
| [ADR-026](../adr/026-commentary-evidence-search.md) | Bound the planned evidence-seeking agent's commentary search in code: one read-only tool | Accepted, with the limits below |
| [ADR-027](../adr/027-coverage-decision.md) | Make the evidence-seeking agent's coverage decision explicit (Phase 4, condition D) | Closed as exploratory, kept as record |
| [ADR-028](../adr/028-phase4-books.md) | Phase 4 books: a separate cap, the repetition in the identity, admission by case | Accepted |
| [ADR-029](../adr/029-change-brief.md) | A change brief joins the deterministic edition comparison with verified BAG sources, without a model | Accepted |
| [ADR-030](../adr/030-change-analyst-api.md) | A read-only Change Analyst API serves the change brief to the console and to a standalone installation | Accepted |
| [ADR-031](../adr/031-passage-index.md) | A passage index in PostgreSQL/pgvector, published by revision, beside the tariff records | Accepted |
| [ADR-032](../adr/032-intake-parser-routing.md) | Intake parser routing: text layer and geometry rule for native pages, Docling with RapidOCR for raster pages, every reading checked against the workbook | Not implemented, kept as record |
| [ADR-033](../adr/033-local-models.md) | Local models for the Change Analyst: Qwen3-4B-Instruct-2507, pinned rendering, a capped cloud reference | Accepted, with the limits below |
| [ADR-034](../adr/034-change-extractor.md) | The change extractor is an experiment outside the value path, trained and served locally | Accepted, with the limits below |
| [ADR-035](../adr/035-edition-import-section-reading.md) | The Change Analyst imports an approved edition from the browser and reads the commentary by section | Accepted |
| [ADR-036](../adr/036-evaluation-data-and-judges.md) | Z4 answers are scored by four model judges and measured against one human reference sample | Accepted, with the limits below |
| [ADR-037](../adr/037-evidence-answer.md) | The answer on the product page is built by code from checked evidence and approved sentences | Accepted |

<!-- adr-register:end -->

ADR-022 concerned build checks of an installation that was removed on 13 Dec 2026; it is not part of this documentation.

## Sources

- The decision records ADR-020 to ADR-037, each one linked in the register above.
- [The 71 released statements, entry 14 of the ratings page](../evidence/human-ratings.md#14--71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026), in German
- [The evidence answer of 20 December 2026](../evidence/2026-12-20-evidence-answer.md), in German
- [Simple search and agent on the product page](../evidence/2026-12-21-search-ways/README.md), in German
- [The change of the local model](../evidence/2026-12-24-local-model-switch.md)
- [The section reader against the author's judgement](../evidence/2026-12-24-section-reader.md)
- [False reasons and the judges](../evidence/2026-12-25-causal-judges.md)
- [The search questions and the reranker](../evidence/2026-12-25-search-questions/README.md), in German
- [The protected run of Z4](../evidence/2026-12-11-z4-primary-run.md)
- [The second rating of the same 20 answers](../evidence/2026-12-26-second-rating/README.md), in German
- [The two model routes, record of 13 December 2026](../evidence/2026-12-13-demo-claude-runs.md)

<!-- page-navigation-end:start -->

Previous: [8. Crosscutting concepts](08-crosscutting-concepts.md) · [Contents](../index.md) · Next: [10. Quality requirements and evaluation](10-quality-and-evaluation.md)

<!-- page-navigation-end:end -->
