# ADR-034: The change extractor is an experiment outside the value path, trained and served locally

<!-- page-navigation-top:start -->

Previous: [ADR-033: Local models for the Change Analyst: Qwen3-4B-Instruct-2507, pinned rendering, a capped cloud reference](033-local-models.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [ADR-035: The Change Analyst imports an approved edition from the browser and reads the commentary by section](035-edition-import-section-reading.md)

<!-- page-navigation-top:end -->

*Status: Accepted, with the limits below (2026-12-21: the extractor is an experiment outside the value path under the rules of the Decision; H2 is not decidable on the material so far, and the test evaluation has not run; see Decision status. Written down on 2026-12-27; until then the status read Proposed, implemented and measured on development data, state on 2026-12-20) · Date: 2026-12-02, status 2026-12-21 · Decider: Erhan (+ analysis by a coding agent)*

Evidence: [Z3 change extractor, matched base-versus-LoRA comparison](../evidence/2026-12-03-z3-change-extractor.md)

## Context
H2 asks whether a LoRA adapter improves structured extraction over the same base model. The extractor turns a commentary sentence into change records (position, kind, validity, stated TP values, evidence and reason as offsets); variant C of Z4 hands them to the generator. The feasibility spike of 1 and 2 December 2026 trained an adapter that was worse than the base on eight development sentences (P13) and had no portable serving route (P12). The data are small: the frozen split (`tools/commentary_rag/split/`, SHA-256 `01c8f767…a1e7c`) leaves 15 train families, 4 dev families and 5 test families before 2026, and the test families hold enumeration sentences only.

## Decision
We keep the extractor in `tools/commentary_rag/`, never on the value path: it computes no tariff value, writes no database and changes no frozen record, and its records are compared only with the deterministic list diff. Its rules:
- **One rendering path:** `change_extractor.render` builds prompt, chat template and decoding for training and generation from the pinned template ([ADR-033](033-local-models.md)); a test proves the training string equals the generation prompt plus the target byte for byte.
- **Labels from the diff, numbers only as stated:** `extractor_dataset.py` derives the gold records from the probe records (spec of 1 December 2026, rules 1 to 8): kinds from the workbook diff, TP values only when the sentence writes the number as a token, the edition date as an input-supplied field, evidence and reason spans by two deterministic rules (E and R), recorded with each field's provenance.
- **Split and roles:** training reads train families only (sentences with at most 3 codes), development reads whole dev families, and one role guard refuses any other sentence in the dataset, training, inference and test scripts; nothing dated after 2026 is read.
- **Frozen evaluation:** the metric definitions and decision rule H2 (`extractor_metrics.py`) and the one-time test evaluation (`extractor_test_eval.py`) are pinned by SHA-256 in `extractor_h2_freeze.json`, written before the first model run; the test run refuses a changed definition, a changed split or a missing `--run-frozen-test`.
- **Matched comparison:** base Qwen3-4B-Instruct-2507 (MLX 4-bit) against three LoRA seeds on identical inputs, prompt, template, greedy decoding and runtime, with a deterministic regex arm; hyperparameters fixed before the first run.
- **Portable path:** the adapter is fused into the dequantized base and converted to GGUF with llama.cpp's converter; the exported model's answers are compared with the native MLX answers on the dev sentences.
- **Variant C:** `extractor_context.py` runs the extractor on the code-bearing sentences of retrieved passages and hands the records to the generator as an escaped data block marked as model output, offsets into the passage text; an invalid answer drops that sentence's records and counts one extractor error. The tariff core's values stay authoritative.

## Alternatives weighed
- **Inside a service:** widens the LLM allowlist of the boundary tests (ADR-005 of the inherited base).
- **Regex extraction only:** kept as the third arm; it finds every written code by construction but cannot tell a change from a mention, and it reads TP values only from "von X auf Y" in a one-code sentence.
- **Teacher-synthesised records:** planned in Zwischenbericht 1; they add no independent evidence beyond the families of the split and need a paid budget.
- **Copied evidence text instead of offsets:** P13 showed copied evidence dominating the training loss; offsets keep the target short (see Consequences for their cost).

## Consequences
- (+) H2 can be tested fairly or reported as not decidable; a worse adapter is a valid result.
- (+) A test-family sentence cannot reach training or development by construction, and the test definitions cannot drift unnoticed.
- (-) The dev families carry one kind (text) only, so the dev comparison cannot show a majority-kind collapse; under the frozen rule it is not decidable (fewer than 20 gold entries, three kinds without gold).
- (-) H2 is not decidable on the pre-2026 test families alone (enumerations only); it needs the curated sealed-2027 material under frozen rules.
- (-) Evidence and reason spans are deterministic silver labels until Erhan checks them by hand (at least 20 percent of the labels and every test gold span, ZB1); character offsets are hard for a small model to produce.

## Decision status
Accepted, with the limits below, set by Erhan on 21 December 2026 and written down on 27 December 2026. Accepted is that the extractor is an experiment outside the value path, under the rules of the Decision. That is a decision on how it is run and kept, not a result.

The limits stand: H2 is not decidable on the material so far, and the test evaluation has not run. The addendum of 23 December 2026 below (data set V2, result «nicht entscheidbar») does not change the decision.

Until then the status read: Proposed, implemented and measured on development data (state on 2026-12-20: the extractor, its frozen evaluation and the export are built; the dev comparison ran on 2 December 2026 and its repeat of 12 December 2026 gave the same recorded values; H2 is not decidable on the material so far; the test evaluation has not run; the hand check of the silver labels was done on 2026-12-20, 15 `richtig`, 13 `korrigieren`, 0 `verwerfen` of 28, every correction an evidence span, with the dataset kept as pinned; the usage rights of the BAG texts are assessed on the evidence page: by the author's assessment, not legal advice, Art. 5 para. 1 URG leaves the Analysenliste and the commentaries unprotected).

## Addendum of 23 December 2026: data set V2

Erhan has now checked all 132 labels in use, 28 on 20 December and 104 on 22 and 23 December. The corrected data set is a version of its own, V2; V1 keeps its files, hashes and results. V2 keeps 129 of these rows (three were discarded), and every evidence and reason span in them is his. Five labels and two wrongly joined sentences are corrected as well, and two reasons that explain an earlier decision are taken out.

Three adapters were trained on V2 and compared with three V1 adapters, trained again as the control, on the 17 development entries. The rule was frozen before the first training. The result is «nicht entscheidbar»: V2's seeds find 0, 7 and 10 entries, V1's 2, 0 and 1, and the rule asks for a gain in every seed. The adapters do not place the evidence better than the whole sentence would. Rule H2 stays as it is and stays not decidable on this material.

The decision above does not change: the extractor remains an experiment outside the value path. The causes of the wrong labels are corrected by hand in V2 and not in the code ([issue #257](https://github.com/erhanuenlue/tarifhub/issues/257)). Evidence: [data set V2](../evidence/2026-12-23-z3-dataset-v2.md).

## Addendum of 29 December 2026: the causes of the wrong labels

A second build of the training records no longer has the four causes of wrong labels that V2 corrects by hand ([`extractor_records.py`](../../tools/commentary_rag/extractor_records.py), [issue #257](https://github.com/erhanuenlue/tarifhub/issues/257)). It stands beside the first one. V1, V2, the frozen split, the adapters and every number above are unchanged and can still be rebuilt.

No adapter was trained on the new records, so the decision and the results above do not change. A training on them needs a split version and marks of its own first. Evidence: [the training records](../evidence/2026-12-29-known-faults-repaired.md#the-training-records).

<!-- page-navigation-end:start -->

Previous: [ADR-033: Local models for the Change Analyst: Qwen3-4B-Instruct-2507, pinned rendering, a capped cloud reference](033-local-models.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [ADR-035: The Change Analyst imports an approved edition from the browser and reads the commentary by section](035-edition-import-section-reading.md)

<!-- page-navigation-end:end -->
