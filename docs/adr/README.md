# Decision register

<!-- page-navigation-top:start -->

Previous: [TarifHub: documentation of the project work](../index.md) · [Contents](../index.md) · Next: [ADR-020: Codex seat model lifecycle (gpt-5.5, then gpt-5.6-sol from 15 Jul 2026)](020-codex-seat-model-lifecycle.md)

<!-- page-navigation-top:end -->

A decision record says in which situation a decision was taken, what was decided, which alternatives were weighed and what follows from it. When a decision changes later, a dated note in the record or a newer record says so. The status below is the wording of the record's own status line up to its first bracket; dates and conditions stand in the record.

<!-- adr-register:start -->

| ADR | Title | Status |
| --- | --- | --- |
| [ADR-020](020-codex-seat-model-lifecycle.md) | Codex seat model lifecycle (gpt-5.5, then gpt-5.6-sol from 15 Jul 2026) | accepted, switch executed |
| [ADR-021](021-al-manifest-import.md) | Import dated BAG AL editions from a hash-checked manifest, one transaction per batch | Accepted |
| [ADR-023](023-al-edition-comparison.md) | Compare AL editions in ingestion, against their hash-verified full lists | Accepted |
| [ADR-024](024-al-workbook-text.md) | Compare selected uncarried AL columns as published text, read from the verified workbooks | Accepted |
| [ADR-025](025-commentary-retrieval.md) | Retrieve BAG commentary passages and generate cited explanations in `tools/`, outside the tariff services | Accepted |
| [ADR-026](026-commentary-evidence-search.md) | Bound the planned evidence-seeking agent's commentary search in code: one read-only tool | Accepted, with the limits below |
| [ADR-027](027-coverage-decision.md) | Make the evidence-seeking agent's coverage decision explicit (Phase 4, condition D) | Closed as exploratory, kept as record |
| [ADR-028](028-phase4-books.md) | Phase 4 books: a separate cap, the repetition in the identity, admission by case | Accepted |
| [ADR-029](029-change-brief.md) | A change brief joins the deterministic edition comparison with verified BAG sources, without a model | Accepted |
| [ADR-030](030-change-analyst-api.md) | A read-only Change Analyst API serves the change brief to the console and to a standalone installation | Accepted |
| [ADR-031](031-passage-index.md) | A passage index in PostgreSQL/pgvector, published by revision, beside the tariff records | Accepted |
| [ADR-032](032-intake-parser-routing.md) | Intake parser routing: text layer and geometry rule for native pages, Docling with RapidOCR for raster pages, every reading checked against the workbook | Not implemented, kept as record |
| [ADR-033](033-local-models.md) | Local models for the Change Analyst: Qwen3-4B-Instruct-2507, pinned rendering, a capped cloud reference | Accepted, with the limits below |
| [ADR-034](034-change-extractor.md) | The change extractor is an experiment outside the value path, trained and served locally | Accepted, with the limits below |
| [ADR-035](035-edition-import-section-reading.md) | The Change Analyst imports an approved edition from the browser and reads the commentary by section | Accepted |
| [ADR-036](036-evaluation-data-and-judges.md) | Z4 answers are scored by four model judges and measured against one human reference sample | Accepted, with the limits below |
| [ADR-037](037-evidence-answer.md) | The answer on the product page is built by code from checked evidence and approved sentences | Accepted |

<!-- adr-register:end -->

ADR-022 concerned build checks of an installation that was removed on 13 Dec 2026; it is not part of this documentation.

ADR-001 to ADR-019 belong to the inherited base (commit 530f850) and are not part of this documentation.

<!-- page-navigation-end:start -->

Previous: [TarifHub: documentation of the project work](../index.md) · [Contents](../index.md) · Next: [ADR-020: Codex seat model lifecycle (gpt-5.5, then gpt-5.6-sol from 15 Jul 2026)](020-codex-seat-model-lifecycle.md)

<!-- page-navigation-end:end -->
