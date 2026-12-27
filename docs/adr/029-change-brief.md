# ADR-029: A change brief joins the deterministic edition comparison with verified BAG sources, without a model

<!-- page-navigation-top:start -->

Previous: [ADR-028: Phase 4 books: a separate cap, the repetition in the identity, admission by case](028-phase4-books.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [ADR-030: A read-only Change Analyst API serves the change brief to the console and to a standalone installation](030-change-analyst-api.md)

<!-- page-navigation-top:end -->

*Status: Accepted (by Erhan's explicit decision on 2026-12-01; proposed on 2026-11-30) · Date: 2026-11-30 · Decider: Erhan (+ draft by a coding agent)*

## Context
Zwischenbericht 1 describes use case UC1 as one change brief for selected positions and two editions: the deterministic values before and after, the documented reason, the date from which the change applies, the open questions and a link to the BAG document, edition and page. The parts stood apart: the edition comparison ([ADR-023](023-al-edition-comparison.md), [ADR-024](024-al-workbook-text.md)) gives the values from the frozen records, and the commentary pilot ([ADR-025](025-commentary-retrieval.md), [ADR-026](026-commentary-evidence-search.md)) ranks passages and generates cited answers in a paid call. arc42 §5 listed the brief as planned and not decided.

## Decision
`tools/commentary_rag/change_brief.py` takes positions (the BAG notation `NNNN.NN` or the stored code) and two manifest editions and prints one brief, as Markdown or as JSON. Without any model call it reports, per position:
- the values of `compare_editions` on a read-only connection to `TARIFHUB_DB_URL` (frozen records only) and the published text changes of ADR-024, verbatim;
- the sources by role: the official full lists of every edition from FROM to TO (the workbook holds the values; the PDF holds the position's sheet), the official amendment of each edition after FROM up to TO that the manifest lists, and the BAG commentary as explanation; each with the manifest's BAG URL, a `#page=` fragment where a page is known and the SHA-256 the local bytes were checked against;
- the dates: the edition's effective date and, for a commentary, the decision, publication (AS) and effective dates of its title, checked against the edition;
- every heading and sentence of the commentaries of the editions after FROM up to TO that names the position by number or by its German designation (at least six characters), verbatim and checked to stand on its page of the hash-verified PDF; the in-force sentences of those sections and of every section of the position's own; time limits and evaluations. A sentence is read from its section's whole text on the page, so one that the corpus divided between passages is quoted and checked whole, and a number followed by TP or inside a "von X auf Y" range (with or without units) is an amount, not a position. A mention is not a reason: page-checked quotes from a section of the position's own (its title names the number) in every edition of the span into which the position changed (in a compared field, its published text or its listing, by the comparison of each consecutive pair of editions) are reported as found, and such page-checked in-force sentences that state their edition's date as supported; otherwise both are left to check;
- checks of the official documents against the frozen values of the step each describes (an amendment of an edition between the two against the change from the edition before it): the amendment sheets in either printed order and the list sheet of every edition in the span; a disagreement is a conflict (a list sheet for a position its edition lacks included), more than two numbers after TP (a signed number counts) are unreadable, every edition in the span is compared with its own verified full list, and nothing is resolved. The commentary's own "von X TP auf Y TP" is quoted beside the frozen step and always left to check: which position a pair in prose belongs to is the reader's judgement, so a commentary figure never confirms or contradicts a value (decided 2026-12-01, after six independent review rounds each found new edges of the attribution heuristics);
- the coverage of each part with the unresolved parts and the editions they concern named, also beside a conflict; an expected list PDF or amendment that the manifest does not list is named as missing;
- a fresh offline ranking of a question built from the selection (the Zwischenbericht 1 form; for 4700.00 and 1368.00 it is dev case D1's question verbatim) as `run_question.py prepare` ranks it under its default, hybrid top 10, with no answer generated;
- an earlier one-question run of exactly that question and those editions: its public record's metadata, a warning when it was recorded against another manifest, and its text only from the local `answer.json` whose SHA-256 the record names, labelled as recorded.

**An exception to [ADR-025](025-commentary-retrieval.md) for this one CLI.** `change_brief.py` may read the frozen tariff comparison through a read-only connection (`compare_editions` on `Database.connect(read_only=True)`); it computes, updates and writes no tariff value. Retrieval, generation and the evidence-seeking agent keep ADR-025's boundary: no access to the tariff database. At run time the brief ranks locally with the cached e5 model and makes no generative provider call.

It writes nothing to the repository (no bytecode cache either), the database or the books, calls no generative model or provider (the e5 model ranks locally) and builds no model client. It reads the database named by `TARIFHUB_DB_URL` (a SQLite file in the documented use; a Postgres URL connects to that server), and the e5 loader uses the temporary folder.

## Consequences
- (+) UC1 has one documented command. Every value, document check, quote, ranking and recorded answer in the brief carries its kind: computed, officially checked, verbatim source text, offline ranking or recorded model output; the dates of a commentary title, the open points and the coverage table summarise them.
- (+) No model call and no spending; the same inputs give the same brief (recorded byte for byte on 2026-11-30).
- (-) It is the first module of `tools/commentary_rag/` that opens the tariff database, read-only and through the ingestion comparison, which ADR-025 rules out for the pilot ("no access to the tariff database"). This ADR narrows that rule for this one CLI, and ADR-025 carries a dated pointer here; the retrieval, generation and agent modules still have no database access. The brief imports them for the corpus, the ranking and the lookup of recorded runs and builds no client. The alternative, a folder of its own with its own CI run, was not taken.
- (-) A sentence is linked to a position only by its literal number or designation: a sentence that names neither is missed, and a mention is not a reason (each quote says how it was linked and whether its section is the position's own). The brief quotes; it does not interpret, so a position without a section of its own keeps its reason and in-force date open to check.
- (-) Sentence boundaries and section titles come from the corpus heuristics (ADR-025): a footnote the corpus attaches to a page's last passage can appear in a quote, and a long title is cut to its first line.
- (-) `corpus.build_corpus` gains an optional `editions` filter (default: every edition, as before), so that the brief reads only the commentaries of its span.
- (-) A page link depends on the PDF viewer honouring `#page=`. The brief checks the local bytes against the manifest, not the BAG server.
- (-) A fresh answer under fixed top 10 or the agent still needs a paid `run_question.py run`; the brief only shows a recorded one.

*2026-12-03: by Erhan's decision of that day, a sentence that carries a position's text change by the words of its edit (two words and three in ten of a long edit's, or one inserted word with a digit such as "811.11") is linked although it names no position. Such sentences stand in a list of their own (`content`), never among the sentences naming the position; the reason of such a position is "to check", with the section and the words. July 2026: section 4.1 carries the MedBG correction of 6107.35 and its 24 sister positions. The brief still quotes and does not decide (ADR-035 records the roles the section reading gives).*

*2026-12-04: each position's brief also lists every edition's own tax-point step within the span, from the frozen records of consecutive editions (`tax_point_steps`, an edition in between included), so the answer check dates a step by the edition that applies it, however that edition's amendment prints the values; `edition_import.BRIEF_VERSION` is 3. The builder's holdout check binds the lock to the manifest's entries (`holdout.Lock.within`). Offline regressions only.*

*2026-12-04, later: a recorded answer is shown only when the documents its run read, as its run record names them (SHA-256, edition, stated effective date), are permitted by the frozen holdout (`holdout.Lock.provenance`); otherwise it is withheld unread, with the reason, and a run record that names no documents is withheld as well. Offline regressions only.*

*2026-12-15 (issue #186): the brief still reads the evaluation corpus, so a footnote can stand in a quote and the 132 genetic positions of July's footnote 1 are anchored to section 2.4; the agent's evidence moves such an anchor to the footnote's own passage (`passage_links.resolved`), the brief itself is unchanged.*

<!-- page-navigation-end:start -->

Previous: [ADR-028: Phase 4 books: a separate cap, the repetition in the identity, admission by case](028-phase4-books.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [ADR-030: A read-only Change Analyst API serves the change brief to the console and to a standalone installation](030-change-analyst-api.md)

<!-- page-navigation-end:end -->
