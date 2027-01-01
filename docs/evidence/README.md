# Evidence records

<!-- page-navigation-top:start -->

Previous: [ADR-037: The answer on the product page is built by code from checked evidence and approved sentences](../adr/037-evidence-answer.md) · [Contents](../index.md) · Next: [Changes since the interim reports](../method/changes-since-interim-reports.md)

<!-- page-navigation-top:end -->

A record holds what was measured, checked or judged: the question, the way to the result, the result and its limits. Raw data and scripts, where a record has them, lie in its folder. A record describes its day and is not rewritten; what became known later stands in a dated note or in a later record.

The table lists every record that a page of this documentation refers to: first the running collection of the author's judgements, then the others by date. Some records are written in German.

<!-- evidence-records:start -->

| Date | Record |
| --- | --- |
| running | [Erhans Bewertungen, Prüfungen und Freigaben](human-ratings.md) |
| 2026-10-30 | [BAG AL edition comparison: local verification](2026-10-30-al-edition-comparison.md) |
| 2026-10-30 | [BAG AL workbook texts in the edition comparison: local verification](2026-10-30-al-workbook-text.md) |
| 2026-11-14 | [BAG commentary retrieval: local measurement on eight dev cases](2026-11-14-commentary-retrieval.md) |
| 2026-11-15 | [BAG commentary RAG: first generation run on eight dev cases](2026-11-15-commentary-generation.md) |
| 2026-11-20 | [Evidence-seeking agent: first live run, development case D1](2026-11-20-phase3-d1-agent-run.md) |
| 2026-11-21 | [Phase 3 comparison: fixed top 5, fixed top 10 and the evidence-seeking agent on E1 to E6](2026-11-21-phase3-E-comparison.md) |
| 2026-11-22 | [Phase 4 feasibility: fine-tuning the multilingual-e5 embedder for the commentary retrieval](2026-11-22-phase4-finetuning-feasibility.md) |
| 2026-11-23 | [Phase 4 data feasibility: the ten 2021 to 2023 BAG commentaries and the fourteen-document inventory](2026-11-23-phase4-older-commentaries-inventory.md) |
| 2026-11-23 | [Phase 4 data feasibility: training material in the 2024 and 2025 BAG commentaries](2026-11-23-phase4-training-data-inventory.md) |
| 2026-11-25 | [Phase 4, variant 1: the coverage decision, frozen and built offline (2026-11-25)](2026-11-25-phase4-coverage-decision-offline.md) |
| 2026-11-26 | [Phase 4, variant 1: amendment A1 and the books of a first repetition, offline (2026-11-26)](2026-11-26-phase4-repetition-books-offline.md) |
| 2026-11-30 | [Change brief (UC1): offline demonstration on the January and July 2026 editions](2026-11-30-change-brief.md) |
| 2026-12-03 | [Z1 passage index: PostgreSQL/pgvector, incremental and revision-aware, measured on the dev cases](2026-12-03-z1-passage-index.md) |
| 2026-12-03 | [Z3 change extractor: matched base-versus-LoRA comparison on the dev families (exploratory)](2026-12-03-z3-change-extractor.md) |
| 2026-12-11 | [Z4 primary run: four judges against the human reference and against a control of planted errors](2026-12-11-z4-primary-run.md) |
| 2026-12-12 | [Commentary RAG pilot: run narratives moved from the README](2026-12-12-commentary-pilot-run-narratives.md) |
| 2026-12-13 | [Change Analyst, the demo question on Claude Opus 5.5: run times, the search decision and the check on 4700.00](2026-12-13-demo-claude-runs.md) |
| 2026-12-13 | [Change Analyst, larger local models against Qwen3-4B: three development questions, natively under Ollama](2026-12-13-local-model-comparison.md) |
| 2026-12-14 | [Change Analyst source check: calibration of three judges on the development set](2026-12-14-claim-verifier-calibration.md) |
| 2026-12-14 | [Change Analyst, local model: the documented link stated in the facts, and a one-token count request](2026-12-14-local-answer-input.md) |
| 2026-12-15 | [Change Analyst: passages that match the original](2026-12-15-passages.md) |
| 2026-12-15 | [Change Analyst: only confirmed statements reach the user](2026-12-15-verify-display.md) |
| 2026-12-16 | [Change Analyst: facts the code confirms, sections checked against the record](2026-12-16-facts-guard.md) |
| 2026-12-16 | [Change Analyst: a second, semantic judge, measured only](2026-12-16-judge-v2.md) |
| 2026-12-16 | [Change Analyst: every shown statement has a checked source place](2026-12-16-source-place.md) |
| 2026-12-17 | [Change Analyst: the code confirms only what the brief shows, and no entry into force](2026-12-17-confirm-strict.md) |
| 2026-12-17 | [2026-12-17: an explanation stands only beside the position its section is about (#192)](2026-12-17-foreign-reason.md) |
| 2026-12-17 | [Change Analyst: the second judge on Erhan's two sheets](2026-12-17-judge-v2-evaluation.md) |
| 2026-12-17 | [Change Analyst: the official line names the edition's date for a text-only change](2026-12-17-official-date.md) |
| 2026-12-18 | [2026-12-18: the demo core: briefs read as printed, deadlines named as deadlines, each citation at its own place (review of `352d7ce`: F05, F07, F08, F09, F17, Z2)](2026-12-18-demo-core.md) |
| 2026-12-18 | [2026-12-18: pair B shown honestly: the question's evidence in the console, a strict check, an instruction tried and reverted](2026-12-18-pair-b.md) |
| 2026-12-18 | [2026-12-18: every reason for a withheld statement is true, and an explanation is read by its clauses (#207, #211)](2026-12-18-true-reason.md) |
| 2026-12-18 | [2026-12-18: the decision regression measures what a reader sees (review of `352d7ce`: F12, F13, F18)](2026-12-18-visible-measure.md) |
| 2026-12-20 | [2026-12-20: Agent live, gemessener Modellweg und Reihenfolge des Modells (PR #224)](2026-12-20-agent-live/README.md) |
| 2026-12-20 | [2026-12-20: Belegantwort ohne Modell für den vorbereiteten Vergleich (PR #220)](2026-12-20-evidence-answer.md) |
| 2026-12-20 | [Publication dates from the BAG page: every indexed document dated, and the date filter measured](2026-12-20-index-dates.md) |
| 2026-12-20 | [The handbook in the passage index: publication dates, date filters, and what the handbook changes on the dev cases](2026-12-20-index-handbook.md) |
| 2026-12-20 | [Z3 hand check of the silver labels: the 28 sampled rows](2026-12-20-z3-label-hand-check.md) |
| 2026-12-21 | [Was bringt die Nachsuche auf der Produktseite?](2026-12-21-search-ways/README.md) |
| 2026-12-22 | [Audit der Agent-Schleifen des Change Analyst nach Anthropics Leitfäden](2026-12-22-harness-audit.md) |
| 2026-12-22 | [22. Dezember 2026 · Drei vermisste Sätze stehen in den Antworten](2026-12-22-missing-sentences.md) |
| 2026-12-23 | [23. Dezember 2026 · Das Ergebnis zuerst, die Vorgeschichte eingeklappt](2026-12-23-reader-first.md) |
| 2026-12-23 | [The search library: transformers 5.11.0 against 5.25.1](2026-12-23-search-library.md) |
| 2026-12-23 | [23. Dezember 2026 · Die elf fehlenden Sätze von Abschnitt 2.5 und der Stand des Freigabebogens](2026-12-23-section-2-5.md) |
| 2026-12-23 | [23. Dezember 2026 · Die sechs fehlenden Sätze von Abschnitt 2.4](2026-12-23-section-sentences.md) |
| 2026-12-23 | [23. Dezember 2026 · Zwei Sätze zu 1368.00, der Bindestrich und die Wiederholung](2026-12-23-two-sentences.md) |
| 2026-12-23 | [Z3 data set V2: do adapters trained on Erhan's corrections extract better?](2026-12-23-z3-dataset-v2.md) |
| 2026-12-24 | [24 December 2026 · An answer to every changed position](2026-12-24-all-changed-positions.md) |
| 2026-12-24 | [The local route asks a larger model, and what its second check lets through](2026-12-24-local-model-switch.md) |
| 2026-12-24 | [Section reader: does it find the reason of a change?](2026-12-24-section-reader.md) |
| 2026-12-25 | [Do the product's checks accept a false reason?](2026-12-25-causal-judges.md) |
| 2026-12-25 | [25 December 2026 · Where the BAG's Excel file and its PDF of the July list do not say the same](2026-12-25-list-notices.md) |
| 2026-12-25 | [25 December 2026 · Any position number typed into the search field gets a proven answer, and 14 answers have a reading note](2026-12-25-position-lookup.md) |
| 2026-12-25 | [Findet eine andere Rangfolge die Belege häufiger?](2026-12-25-search-questions/README.md) |
| 2026-12-25 | [25 December 2026 · Every sentence of a quoted section is shown, or decided](2026-12-25-second-round-fixes.md) |
| 2026-12-25 | [25 December 2026 · Each answer says first what changed](2026-12-25-short-answers.md) |
| 2026-12-26 | [40 Sätze, davon 32 zum zweiten Mal](2026-12-26-forty-sentences/README.md) |
| 2026-12-26 | [Wie lange dauert es von Hand, wie lange mit TarifHub?](2026-12-26-lookup-time.md) |
| 2026-12-26 | [Liest sich die Reihenfolge des Modells besser als die feste?](2026-12-26-model-order/README.md) |
| 2026-12-26 | [Was geschieht in einem Lauf des Modells, und wie lange dauert er mit beiden Prüfungen?](2026-12-26-model-traces/README.md) |
| 2026-12-26 | [Where does the cited section name the position that was asked about?](2026-12-26-position-link.md) |
| 2026-12-26 | [Was Erhan an den Antworten des Produkts fand](2026-12-26-product-answers/README.md) |
| 2026-12-26 | [Do the product's checks accept a sentence whose meaning is reversed?](2026-12-26-reversed-meaning.md) |
| 2026-12-26 | [Zweite Beurteilung: eine Fachperson und der Autor im Vergleich](2026-12-26-second-rating/README.md) |
| 2026-12-27 | [27. Dezember 2026 · Nach «Fragen» steht das Ergebnis im Fenster](2026-12-27-plain-console.md) |
| 2026-12-27 | [Does an instruction inside a BAG passage steer the product's models?](2026-12-27-planted-instructions.md) |
| 2026-12-28 | [28. Dezember 2026 · Eine Seite zeigt, wie das KI-System arbeitet](2026-12-28-ai-engineering-console.md) |
| 2026-12-28 | [gpt-6.3-astra judges the answers of December again](2026-12-28-judge-remeasure/README.md) |
| 2026-12-28 | [Reader, critic and a rewritten instruction: which sentences give the reason?](2026-12-28-reason-review.md) |
| 2026-12-29 | [Search with a context line: does it find the right passage earlier?](2026-12-29-context-search.md) |
| 2026-12-29 | [The judges against 100 more answers the author rated](2026-12-29-judge-more-answers/README.md) |
| 2026-12-29 | [29 December 2026 · Known faults repaired before the documentation is finished](2026-12-29-known-faults-repaired.md) |
| 2026-12-29 | [A logic check of the whole project, and results recounted afterwards](2026-12-29-logic-check.md) |
| 2026-12-29 | [Does the statement apply to the asked position? A third check, built and switched off](2026-12-29-position-check/README.md) |
| 2026-12-29 | [Each judged reason says what the author found](2026-12-29-reason-marks.md) |
| 2026-12-29 | [A larger reader with a critic in the import: measured before it may read](2026-12-29-reviewed-reader.md) |
| 2026-12-29 | [29 December 2026 · The check of the text](2026-12-29-text-and-amounts.md) |
| 2026-12-30 | [The reviewed reader with two added rules, tried once and still switched off](2026-12-30-reader-history.md) |
| 2026-12-30 | [The short answer on the main page says why](2026-12-30-short-answer-reasons.md) |
| 2026-12-30 | [The six short answers of the main page, judged by the author](2026-12-30-short-answers-judged.md) |
| 2026-12-31 | [Starting from the position's own section: measured and not taken over](2026-12-31-own-section-first.md) |
| 2026-12-31 | [What the recorded model calls cost](2026-12-31-recorded-model-cost.md) |

<!-- evidence-records:end -->

<!-- page-navigation-end:start -->

Previous: [ADR-037: The answer on the product page is built by code from checked evidence and approved sentences](../adr/037-evidence-answer.md) · [Contents](../index.md) · Next: [Changes since the interim reports](../method/changes-since-interim-reports.md)

<!-- page-navigation-end:end -->
