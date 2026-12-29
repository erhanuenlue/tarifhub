# TarifHub: documentation of the project work

<!-- page-navigation-top:start -->

Next: [1. Introduction and goals](architecture/01-introduction-and-goals.md)

<!-- page-navigation-top:end -->

The Change Analyst answers one question about the Analysenliste, the official Swiss list of laboratory analyses and their tax points: what changed at a position between two dated editions, why, and on which page of the official document it stands. On the product page `/change-analyst`, code builds the answer from the official values and from sentences of the official commentary that Erhan Ünlü, the author, approved; no model writes, checks or releases anything in it ([ADR-037](adr/037-evidence-answer.md)). The comparison page `/change-analyst/vergleichsarm` keeps the earlier path: a model writes the answer, and a release gate shows only what its checks confirm ([ADR-026](adr/026-commentary-evidence-search.md), [ADR-030](adr/030-change-analyst-api.md)).

The Change Analyst is the project work in the CAS AI Engineering at FFHS and stands on an inherited base (commit 530f850); [ABGRENZUNG.md](../ABGRENZUNG.md) shows, in German, what belongs to which. The working repository is github.com/erhanuenlue/tarifhub.

## Where to start

- **To understand it:** [chapter 1](architecture/01-introduction-and-goals.md) says what the Change Analyst is for and what was to be reached, and [chapter 4](architecture/04-solution-strategy.md) how it is built and why. After them [ADR-037](adr/037-evidence-answer.md) records why code builds the answer of the product page and no model writes it; the [decision register](adr/README.md) leads to every other decision.
- **To check a result:** [chapter 10, "Results at a glance"](architecture/10-quality-and-evaluation.md#results-at-a-glance) lists every measurement with its count and its date, and [chapter 11](architecture/11-risks-and-limits.md) says what these results do not show. Behind them the [evidence records](evidence/README.md) hold each measurement with its limits, and the [human ratings](evidence/human-ratings.md) hold the author's judgements, in German.
- **To run it:** the [README of the repository](../README.md) describes the start, [chapter 7](architecture/07-deployment-view.md) the processes, the three routes and the ports, and [the commands of the Change Analyst](agents/change-analyst.md) hold the steps, the settings and the tests.

## Contents

<!-- chapters:start -->

### Architecture

- [1. Introduction and goals](architecture/01-introduction-and-goals.md)
    - [The user's task](architecture/01-introduction-and-goals.md#the-users-task)
    - [Quality goals](architecture/01-introduction-and-goals.md#quality-goals)
    - [Project goals and use cases](architecture/01-introduction-and-goals.md#project-goals-and-use-cases)
    - [Stakeholders](architecture/01-introduction-and-goals.md#stakeholders)
    - [Phases of the work](architecture/01-introduction-and-goals.md#phases-of-the-work)
    - [Concepts of the module in this project](architecture/01-introduction-and-goals.md#concepts-of-the-module-in-this-project)
    - [Sources](architecture/01-introduction-and-goals.md#sources)
- [2. Constraints and inherited base](architecture/02-constraints-and-boundary.md)
    - [Frame](architecture/02-constraints-and-boundary.md#frame)
    - [Constraints](architecture/02-constraints-and-boundary.md#constraints)
    - [Inherited base](architecture/02-constraints-and-boundary.md#inherited-base)
    - [How to check the boundary](architecture/02-constraints-and-boundary.md#how-to-check-the-boundary)
    - [Sources](architecture/02-constraints-and-boundary.md#sources)
- [3. Context and scope](architecture/03-context-and-scope.md)
    - [Users and neighbours](architecture/03-context-and-scope.md#users-and-neighbours)
    - [BAG sources](architecture/03-context-and-scope.md#bag-sources)
    - [Model providers](architecture/03-context-and-scope.md#model-providers)
    - [Interfaces](architecture/03-context-and-scope.md#interfaces)
    - [Out of scope](architecture/03-context-and-scope.md#out-of-scope)
    - [Sources](architecture/03-context-and-scope.md#sources)
- [4. Solution strategy](architecture/04-solution-strategy.md)
    - [Decisions at a glance](architecture/04-solution-strategy.md#decisions-at-a-glance)
    - [Comparison and change brief](architecture/04-solution-strategy.md#comparison-and-change-brief)
    - [Retrieval](architecture/04-solution-strategy.md#retrieval)
    - [Agent](architecture/04-solution-strategy.md#agent)
    - [Answer of the product page](architecture/04-solution-strategy.md#answer-of-the-product-page)
    - [Comparison arm](architecture/04-solution-strategy.md#comparison-arm)
    - [Model routes](architecture/04-solution-strategy.md#model-routes)
    - [LoRA beside the product](architecture/04-solution-strategy.md#lora-beside-the-product)
    - [Evaluation design](architecture/04-solution-strategy.md#evaluation-design)
    - [Sources](architecture/04-solution-strategy.md#sources)
- [5. Building block view](architecture/05-building-block-view.md)
    - [Overview](architecture/05-building-block-view.md#overview)
    - [Product page](architecture/05-building-block-view.md#product-page)
    - [Comparison arm](architecture/05-building-block-view.md#comparison-arm)
    - [Edition comparison and import](architecture/05-building-block-view.md#edition-comparison-and-import)
    - [API and console](architecture/05-building-block-view.md#api-and-console)
    - [Stores and manifests](architecture/05-building-block-view.md#stores-and-manifests)
    - [Experiment outside the answer path](architecture/05-building-block-view.md#experiment-outside-the-answer-path)
    - [Map of the commentary tool](architecture/05-building-block-view.md#map-of-the-commentary-tool)
    - [Sources](architecture/05-building-block-view.md#sources)
- [6. Runtime view](architecture/06-runtime-view.md)
    - [Change brief for two editions](architecture/06-runtime-view.md#change-brief-for-two-editions)
    - [A question on the product page](architecture/06-runtime-view.md#a-question-on-the-product-page)
    - [A question on the comparison arm](architecture/06-runtime-view.md#a-question-on-the-comparison-arm)
    - [Search loops and their limits](architecture/06-runtime-view.md#search-loops-and-their-limits)
    - [Edition import from the browser](architecture/06-runtime-view.md#edition-import-from-the-browser)
    - [Evaluation run](architecture/06-runtime-view.md#evaluation-run)
    - [Sources](architecture/06-runtime-view.md#sources)
- [7. Deployment view](architecture/07-deployment-view.md)
    - [Processes on one Mac](architecture/07-deployment-view.md#processes-on-one-mac)
    - [Three routes](architecture/07-deployment-view.md#three-routes)
    - [Stores](architecture/07-deployment-view.md#stores)
    - [What runs offline](architecture/07-deployment-view.md#what-runs-offline)
    - [Ports and keys](architecture/07-deployment-view.md#ports-and-keys)
    - [First start and BAG originals](architecture/07-deployment-view.md#first-start-and-bag-originals)
    - [Sources](architecture/07-deployment-view.md#sources)
- [8. Crosscutting concepts](architecture/08-crosscutting-concepts.md)
    - [Evidence model](architecture/08-crosscutting-concepts.md#evidence-model)
    - [Validation of form and proof of content](architecture/08-crosscutting-concepts.md#validation-of-form-and-proof-of-content)
    - [What an approval binds](architecture/08-crosscutting-concepts.md#what-an-approval-binds)
    - [What each check stops](architecture/08-crosscutting-concepts.md#what-each-check-stops)
    - [Development, frozen and protected data](architecture/08-crosscutting-concepts.md#development-frozen-and-protected-data)
    - [Books and spending protection](architecture/08-crosscutting-concepts.md#books-and-spending-protection)
    - [Mock, replay and live](architecture/08-crosscutting-concepts.md#mock-replay-and-live)
    - [Tracing](architecture/08-crosscutting-concepts.md#tracing)
    - [Fail closed](architecture/08-crosscutting-concepts.md#fail-closed)
    - [Keys and loopback](architecture/08-crosscutting-concepts.md#keys-and-loopback)
    - [No model on the value path](architecture/08-crosscutting-concepts.md#no-model-on-the-value-path)
    - [Sources](architecture/08-crosscutting-concepts.md#sources)
- [9. Architecture decisions](architecture/09-architecture-decisions.md)
    - [Decisions by step](architecture/09-architecture-decisions.md#decisions-by-step)
    - [Register](architecture/09-architecture-decisions.md#register)
    - [Sources](architecture/09-architecture-decisions.md#sources)
- [10. Quality requirements and evaluation](architecture/10-quality-and-evaluation.md)
    - [Quality goals and measures](architecture/10-quality-and-evaluation.md#quality-goals-and-measures)
    - [Results at a glance](architecture/10-quality-and-evaluation.md#results-at-a-glance)
    - [Retrieval and cited answers](architecture/10-quality-and-evaluation.md#retrieval-and-cited-answers)
    - [Agent and fixed retrieval](architecture/10-quality-and-evaluation.md#agent-and-fixed-retrieval)
    - [Phase 4 extension](architecture/10-quality-and-evaluation.md#phase-4-extension)
    - [Passage index](architecture/10-quality-and-evaluation.md#passage-index)
    - [LoRA experiment](architecture/10-quality-and-evaluation.md#lora-experiment)
    - [Frozen questions and model judges](architecture/10-quality-and-evaluation.md#frozen-questions-and-model-judges)
    - [Answers of the product page](architecture/10-quality-and-evaluation.md#answers-of-the-product-page)
    - [Looking up a change by hand and with TarifHub](architecture/10-quality-and-evaluation.md#looking-up-a-change-by-hand-and-with-tarifhub)
    - [Simple search and agent on the product page](architecture/10-quality-and-evaluation.md#simple-search-and-agent-on-the-product-page)
    - [Release gate of the comparison arm](architecture/10-quality-and-evaluation.md#release-gate-of-the-comparison-arm)
    - [Section reader of the import](architecture/10-quality-and-evaluation.md#section-reader-of-the-import)
    - [Reader, critic and a rewritten instruction](architecture/10-quality-and-evaluation.md#reader-critic-and-a-rewritten-instruction)
    - [Search with a context line](architecture/10-quality-and-evaluation.md#search-with-a-context-line)
    - [Local models](architecture/10-quality-and-evaluation.md#local-models)
    - [Cost, tokens and latency](architecture/10-quality-and-evaluation.md#cost-tokens-and-latency)
    - [Human ratings](architecture/10-quality-and-evaluation.md#human-ratings)
    - [How the AI parts are tested](architecture/10-quality-and-evaluation.md#how-the-ai-parts-are-tested)
    - [Changes since the interim reports](architecture/10-quality-and-evaluation.md#changes-since-the-interim-reports)
    - [Sources](architecture/10-quality-and-evaluation.md#sources)
- [11. Risks, limits and technical debt](architecture/11-risks-and-limits.md)
    - [Limits of the evidence](architecture/11-risks-and-limits.md#limits-of-the-evidence)
    - [Open hypotheses](architecture/11-risks-and-limits.md#open-hypotheses)
    - [Residual risks for a user](architecture/11-risks-and-limits.md#residual-risks-for-a-user)
    - [Technical debt](architecture/11-risks-and-limits.md#technical-debt)
    - [Outlook](architecture/11-risks-and-limits.md#outlook)
    - [Sources](architecture/11-risks-and-limits.md#sources)
- [12. Glossary](architecture/12-glossary.md)
    - [Words of the project](architecture/12-glossary.md#words-of-the-project)
    - [Words of the tariff](architecture/12-glossary.md#words-of-the-tariff)
    - [Sources](architecture/12-glossary.md#sources)

<!-- chapters:end -->

<!-- contents:start -->

### Decisions

- [Decision register](adr/README.md)
- [ADR-020: Codex seat model lifecycle (gpt-5.5, then gpt-5.6-sol from 15 Jul 2026)](adr/020-codex-seat-model-lifecycle.md)
- [ADR-021: Import dated BAG AL editions from a hash-checked manifest, one transaction per batch](adr/021-al-manifest-import.md)
- [ADR-023: Compare AL editions in ingestion, against their hash-verified full lists](adr/023-al-edition-comparison.md)
- [ADR-024: Compare selected uncarried AL columns as published text, read from the verified workbooks](adr/024-al-workbook-text.md)
- [ADR-025: Retrieve BAG commentary passages and generate cited explanations in `tools/`, outside the tariff services](adr/025-commentary-retrieval.md)
- [ADR-026: Bound the planned evidence-seeking agent's commentary search in code: one read-only tool](adr/026-commentary-evidence-search.md)
- [ADR-027: Make the evidence-seeking agent's coverage decision explicit (Phase 4, condition D)](adr/027-coverage-decision.md)
- [ADR-028: Phase 4 books: a separate cap, the repetition in the identity, admission by case](adr/028-phase4-books.md)
- [ADR-029: A change brief joins the deterministic edition comparison with verified BAG sources, without a model](adr/029-change-brief.md)
- [ADR-030: A read-only Change Analyst API serves the change brief to the console and to a standalone installation](adr/030-change-analyst-api.md)
- [ADR-031: A passage index in PostgreSQL/pgvector, published by revision, beside the tariff records](adr/031-passage-index.md)
- [ADR-032: Intake parser routing: text layer and geometry rule for native pages, Docling with RapidOCR for raster pages, every reading checked against the workbook](adr/032-intake-parser-routing.md)
- [ADR-033: Local models for the Change Analyst: Qwen3-4B-Instruct-2507, pinned rendering, a capped cloud reference](adr/033-local-models.md)
- [ADR-034: The change extractor is an experiment outside the value path, trained and served locally](adr/034-change-extractor.md)
- [ADR-035: The Change Analyst imports an approved edition from the browser and reads the commentary by section](adr/035-edition-import-section-reading.md)
- [ADR-036: Z4 answers are scored by four model judges and measured against one human reference sample](adr/036-evaluation-data-and-judges.md)
- [ADR-037: The answer on the product page is built by code from checked evidence and approved sentences](adr/037-evidence-answer.md)

### Evidence

- [Evidence records](evidence/README.md)

### About the project work

- [Changes since the interim reports](method/changes-since-interim-reports.md)
- [Research on the open problems](method/research-on-open-problems.md)
- [Way of the project and lessons](journey.md)

<!-- contents:end -->

<!-- page-navigation-end:start -->

Next: [1. Introduction and goals](architecture/01-introduction-and-goals.md)

<!-- page-navigation-end:end -->
