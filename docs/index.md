# TarifHub: documentation of the project work

<!-- page-navigation-top:start -->

Next: [Decision register](adr/README.md)

<!-- page-navigation-top:end -->

The Change Analyst answers one question about the Analysenliste, the official Swiss list of laboratory analyses and their tax points: what changed at a position between two dated editions, why, and on which page of the official document it stands. On the product page `/change-analyst`, code builds the answer from the official values and from sentences of the official commentary that Erhan Ünlü, the author, approved; no model writes, checks or releases anything in it ([ADR-037](adr/037-evidence-answer.md)). The comparison page `/change-analyst/vergleichsarm` keeps the earlier path: a model writes the answer, and a release gate shows only what its checks confirm ([ADR-026](adr/026-commentary-evidence-search.md), [ADR-030](adr/030-change-analyst-api.md)).

The Change Analyst is the project work in the CAS AI Engineering at FFHS and stands on an inherited base (commit 530f850); [ABGRENZUNG.md](../ABGRENZUNG.md) shows, in German, what belongs to which. The working repository is github.com/erhanuenlue/tarifhub.

## Where to start

- **To understand it:** [ADR-037](adr/037-evidence-answer.md) explains how the answer is built, where a model works and why none writes the answer. The [decision register](adr/README.md) leads to every other decision.
- **To check a result:** the [evidence records](evidence/README.md) hold the measurements with their limits, and the [human ratings](evidence/human-ratings.md) hold the author's judgements, in German.
- **To run it:** the [README of the repository](../README.md) describes the start, and [the commands of the Change Analyst](agents/change-analyst.md) hold the steps, the settings and the tests.

## Contents

<!-- chapters:start -->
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

<!-- contents:end -->

<!-- page-navigation-end:start -->

Next: [Decision register](adr/README.md)

<!-- page-navigation-end:end -->
