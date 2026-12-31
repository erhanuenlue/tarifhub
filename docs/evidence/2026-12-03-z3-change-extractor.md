# Z3 change extractor: matched base-versus-LoRA comparison on the dev families (exploratory)

**Added 23 December 2026:** This page describes version 1 of the data set (V1); its text and numbers stay as they are. Erhan has since checked all 132 labels. In V1 five labels, the reasons of rows 83 and 93 and the sentence cuts of three rows (17, 18 and 22) were found to be wrong. The corrected version V2 and its comparison with V1, «nicht entscheidbar», are on [a page of their own](2026-12-23-z3-dataset-v2.md).

Run of 2 December 2026 on the M1 Pro (32 GB), local models only, USD 0: no provider, API or cloud GPU was called. Everything below was computed from the frozen split (`tools/commentary_rag/split/`, `split.json` SHA-256 `01c8f767473fe89994a57cd65c19ab1fe2d69d378b11b4cf52d17f3fc8fa1e7c`, verified before every step) and the probe records of 1 December 2026 (`finetune-probe/derived/records.json`, SHA-256 `f7055d0197e08eb13509485bdc8f35d875baa55cde996da927e4f64dadd794df`, rebuilt byte for byte from the public BAG documents by `tools/commentary_rag/probe_records/`). No model saw a sentence of a test family or anything of the sealed 2027 material; the test evaluation is written and frozen, not run. Decisions are in [ADR-033](../adr/033-local-models.md) and [ADR-034](../adr/034-change-extractor.md) (both Proposed). *Note of 27 December 2026: both are accepted with limits, ADR-033 since 19 December and ADR-034 since 21 December 2026.*

**Result: H2 is not decidable on this material, and the dev comparison says why.** The three LoRA seeds answer in the contract's format every time (11 of 11) but return almost nothing: 2, 0 and 1 of the 17 dev gold entries. The base finds none under the frozen contract, because it writes `art` as a string, and 4 of 17 when that one format slip is forgiven. The dev families carry one kind of change only (text, 17 of 17), fewer than 20 gold entries, so rule H2 reports "nicht entscheidbar" even before the test; the five test families hold enumeration sentences only, so H2 is not decidable on the pre-2026 holdout either. The adapters do not even reproduce their own training data: seed 0 answers non-empty on 7 of its 66 training sentences, whose targets are non-empty in 55 cases, although the training loss fell to about 0.14. Measured with the reloaded adapter, teacher-forced, at the one token where the answer either opens a record or closes the list: the gold token is the most probable in 8 of the 55 positive training sentences (base model: 27 of 55) and in 1 of the 10 positive dev sentences (base: 5 of 10); the negatives are right in 11 of 11. A plausible reading, not tested as a cause: fine-tuning taught the format (mean loss over the gold answers 0.82 for the base, 0.13 for the adapter) and moved that one decision towards abstention. The exported adapter (GGUF f16 and Q8_0, served by Ollama) answers byte for byte like the native MLX adapter on all 13 dev sentences and on 63 of 66 train sentences.

## What was built

| Path | Role |
|---|---|
| `tools/commentary_rag/change_extractor.py` | Contract, the one rendering function (`render`) for training and generation, strict answer parsing, token-exact "stated number" test, the regex arm, the sentence splitter of the training data. |
| `tools/commentary_rag/templates/qwen3-4b-instruct-2507-4bit-50d42775.jinja` | The chat template of `mlx-community/Qwen3-4B-Instruct-2507-4bit` at revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b`, SHA-256 `40c21f34cf67d8c760ef72f8ad3ae5afad514299d4b06e91dd9a8d705af7b541`. |
| `tools/commentary_rag/probe_records/` | The build of the probe records from the 53 public BAG documents (the probe's four scripts, vendored, and the pinned inputs); added on 12 December 2026. |
| `tools/commentary_rag/extractor_dataset.py` | Gold rules, role guard, train and dev JSONL, counts, hand-check sheet. |
| `tools/commentary_rag/extractor_metrics.py` | Metric definitions and decision rule H2, frozen. |
| `tools/commentary_rag/extractor_test_eval.py` | The one-time test evaluation, frozen, not run. |
| `tools/commentary_rag/extractor_h2_freeze.json` | SHA-256 of the two frozen files, the system prompt, the template and the split, written at 2026-12-02T16:35:46Z, before the first model run (16:47:54Z). |
| `tools/commentary_rag/extractor_mlx.py` | MLX training and greedy generation (scratch environment with mlx-lm 0.32.2; not imported by the tests). |
| `tools/commentary_rag/extractor_dev_report.py` | The dev comparison report from the recorded answers. |
| `tools/commentary_rag/extractor_export.py` | Export parity: requests to llama-server or Ollama with the rendered prompt in raw mode, comparison with the native answers. |
| `tools/commentary_rag/extractor_context.py` | Variant C: records of retrieved passages as an escaped data block, offsets into the passage text. |

Offline tests: 86 new tests in seven files (`test_change_extractor.py` 22, `test_extractor_dataset.py` 25, `test_extractor_metrics.py` 18, `test_extractor_test_eval.py` 7, `test_extractor_context.py` 6, `test_extractor_export.py` 4, `test_extractor_dev_report.py` 4), no model, tokenizer or network.

## Data

Labels come from the workbook diff (spec of 1 December 2026, rules 1 to 8); the sentence decides only which numbers count as stated. Evidence and reason spans come from two deterministic rules: **E**, the clause around the code's mention (clauses end at a comma, semicolon or colon outside quotes and parentheses; a heading clause ending in a colon runs on; with several mentions the first clause with a change word wins), and **R**, the clause of the first reason cue (a causal connective such as da, weil, um ... zu, aufgrund, or a predicate such as veraltet; consequence words such as daher are no cue). Both are silver labels until checked by hand.

| Set | Sentences | Negative sentences | Gold entries (sentence, position) | Records (edition pair, position) | Families | Independent groups (family x year) with gold, of all | Support: tarif · neu · gestrichen · text | TP values: stated · diff only | Gold with a reason span | Longest target, bytes |
|---|---|---|---|---|---|---|---|---|---|---|
| train, at most 3 codes (trained on) | 66 | 11 | 80 | 39 | 15 | 14 of 20 | 8 · 16 · 3 · 61 | 2 · 30 | 19 | 407 |
| train, enumerations (not used) | 10 | 0 | 89 | 81 | 5 | 6 of 6 | 0 · 8 · 1 · 80 | 6 · 2 | 13 | 4335 |
| dev, at most 3 codes (primary) | 11 | 1 | 17 | 10 | 4 | 4 of 4 | 0 · 0 · 0 · 17 | 0 · 0 | 4 | 399 |
| dev, enumerations (reported apart) | 2 | 0 | 14 | 9 | 1 | 1 of 1 | 0 · 0 · 0 · 14 | 0 · 0 | 5 | 1176 |

Training uses the 66 train sentences with at most 3 codes; the train enumerations are not used. "Independent groups" are family x year with at least one gold entry, the unit of the matched comparison. The dataset script wrote byte-identical files in three separate processes (different working directories and hash seeds): `train.jsonl` `74d949b3…89d1`, `dev.jsonl` `ec19f0fd…456c`, `counts.json` `cb616ca9…40fc`.

## Calibration: M3 and M8 (train sentences, not a test)

Both sentences belong to train families of the frozen split (P13's dev set moved to train). Under the rules:

| Field | M3, 1734.01, edition 2023-11-01 | M8, 1562.00, edition 2022-07-01 |
|---|---|---|
| What the passage says | 1734.01 stays billable until 31 December 2024 "zu 29.1 Taxpunkten", only under conditions (symptoms over 6 hours, normal ECG, weak suspicion) | 1562.00 "ist veraltet" (obsolete) |
| What the diff supplies | TP 43.7 to 29.1; a limitation and another text column changed | the position is removed |
| `art` (from the diff) | tarif, text. The sentence states a price but no change; "text" has no cue word, the conditions are the changed limitation in substance | gestrichen. The sentence does not say "gestrichen" (the next sentence does); no cue word |
| `tp_alt`, `tp_neu` (stated only) | null (43.7 is not in the sentence, "nur im Diff"), 29.1 (stated) | null, null |
| `gueltig_ab` (input) | 2023-11-01, not the 31 December 2024 of the sentence | 2022-07-01 |
| `beleg` (rule E) | "Die Position 1734.01 bleibt noch bis zum 31. Dezember 2024 ... zu 29.1 Taxpunkten verrechenbar" | the whole sentence |
| `begruendung` (rule R) | null: the sentence documents conditions, not a reason | the whole sentence: "ist veraltet" is the documented reason |
| What stays unknown from the passage alone | the old value, and that 29.1 is new | that the position was removed in this edition |

M7 (3186.00, 2021-07-01) shows two rule details: "auf 0 Taxpunkte" states 0 as a token (the zeros inside 3186.00 do not count), and rule E anchors on the clause that names the code, "Um eine unangemessene Verrechnung der Position 3186.00 zu verhindern", which is the reason clause, while the change clause ("den entsprechenden Tarif auf 0 Taxpunkte zu setzen") names no code. Consequence for the design: `art` is supplied by the diff for every record, so a sentence-only extractor is scored on information the sentence often does not carry; `art_im_satz` in each record's provenance marks whether a cue word is present (heuristic), and the report splits art accuracy by it.

## Rendering, decoding and training

- One function renders prompt, template and decoding: the generation prompt is the template's generation prompt plus the empty think block, the training string is that prompt plus target plus `<|im_end|>\n`. A test checks both byte for byte against a jinja2 rendering of the pinned template. Training tokens are the prompt's tokens followed by the completion's; 0 of 77 encoded examples differed from the tokens of the whole string. Longest training example: 680 tokens.
- Decoding: greedy (mlx-lm's argmax sampler), token cap 2374 = twice the longest train or dev target in UTF-8 bytes (1187 bytes with the end marker), so at least twice the longest gold answer in tokens. No dev answer reached the cap (one GGUF answer on a train sentence did, see the export section).
- Hyperparameters, fixed before the first run (those of P13): LoRA rank 8, scale 20, dropout 0, 8 layers, Adam, learning rate 1e-4, batch 1, 3 epochs = 198 iterations, maximum sequence length 2048; seeds 0, 1 and 2; the exported seed (0) was fixed before any adapter existed (the first finished at 16:57:48Z). Validation loss on the 11 dev sentences was reported, not used to select anything.
- Environment: mlx-lm 0.32.2, mlx 0.32.5, transformers 5.25.1, numpy 2.5.5, Python 3.12.13 (`uv run --no-project --python 3.12 --with mlx-lm==0.32.2`), `HF_HUB_OFFLINE=1`. The GGUF converter ran in a separate environment: torch 2.12.0, transformers 5.11.0, numpy 2.4.6, sentencepiece 0.2.3, Python 3.12.

| Seed | Training | Peak MLX memory | Train loss, first and last report | Dev validation loss, before and after | Adapter SHA-256 |
|---|---|---|---|---|---|
| 0 | 490.1 s | 4.83 GB | 0.608, 0.144 | 0.932, 0.149 | `15911c5d…3483` |
| 1 | 486.2 s | 4.83 GB | 0.618, 0.128 | 0.932, 0.169 | `1938c3be…bbcc` |
| 2 | 484.9 s | 4.73 GB | 0.594, 0.141 | 0.932, 0.125 | `99106b71…ff3d` |

## Results on the dev families

Primary: the 11 dev sentences with at most 3 codes, 17 gold entries, all of kind text, 4 with a reason span, one negative sentence. Under the frozen contract an answer that is not the contract's object (here mostly `art` written as a string) has no records. Counts are given with every figure.

| Arm | Contract-valid (JSON-valid) | Positions found, of gold · of predicted | Fields right: art · gueltig_ab · tp_alt · tp_neu (of 17) | FA overall | FA without the input field | Macro-F1 (text only, support 17) | Evidence-span F1 | Mean offset error, characters | Reason: presence right · span F1 · invented | Abstained on the negative | Seconds per sentence |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 5/11 (11/11) | 0/17 · 0/0 | 0 · 0 · 0 · 0 | 0.00 | 0.00 | 0.00 | 0.00 | n/a | 0/17 · 0.00 · 0 | 0/1 | 2.0 |
| LoRA seed 0 | 11/11 (11/11) | 2/17 · 2/2 | 1 · 2 · 2 · 2 | 0.10 | 0.10 | 0.11 | 0.08 | 98.0 (n=2) | 2/17 · 0.00 · 0 | 1/1 | 1.5 |
| LoRA seed 1 | 11/11 (11/11) | 0/17 · 0/0 | 0 · 0 · 0 · 0 | 0.00 | 0.00 | 0.00 | 0.00 | n/a | 0/17 · 0.00 · 0 | 1/1 | 1.3 |
| LoRA seed 2 | 11/11 (11/11) | 1/17 · 1/1 | 1 · 1 · 1 · 1 | 0.06 | 0.06 | 0.11 | 0.00 | n/a | 1/17 · 0.00 · 0 | 1/1 | 1.4 |
| regex | 11/11 (11/11) | 17/17 · 17/18 | 0 · 17 · 17 · 17 | 0.75 | 0.67 | 0.00 | 0.15 | 127.6 (n=17) | 13/17 · 0.00 · 0 | 0/1 | 0 |

No arm invented a position or a number. The regex arm's recall is 1 by construction (the gold positions are the written codes); its field accuracy comes from the input date and from null TP values, which are right for every dev gold entry; it never names a kind. *Correction, 31 December 2026. This holds for these 17 entries. In general the rule names `tarif` when a sentence contains exactly one position code and one pair of values ("von X auf Y").*

**Diagnostic, not the frozen contract:** read with `art` as a one-element list where the model wrote a string, the base is contract-valid on 9 of 11 and finds 4 of 17 positions (fields right 1 · 4 · 4 · 4, FA 0.19, macro-F1 0.11, evidence-span F1 0.01, one invented reason); the adapters are unchanged. Under that reading the base is ahead of every seed in positions found and field accuracy; its macro-F1 (0.11) is level with seeds 0 and 2.

**Enumerations** (2 dev sentences, 14 gold entries): no model arm found a position (base contract-valid 0 of 2, every seed answered an empty list); regex 14/14 positions, FA 0.75, evidence-span F1 0.26.

**Predicted kinds** (all 13 dev sentences): base none under the contract; seed 0 neu 1, text 1; seed 1 none; seed 2 text 1. The adapters did not collapse to a majority kind as P13's did; they abstain. Their validation loss fell from 0.93 to about 0.15 while greedy decoding still chose the empty list. A plausible explanation, not tested: the loss is spread over the whole target, the abstention is one token (median margin at that token, gold minus closing the list, on the positive training sentences: -0.375 nats for seed 0; the reloaded adapter's mean loss on the dev answers, 0.1495, equals the trainer's last validation loss, so the reload is faithful).

**Per independent group** (family x year, primary): F-8504b30e3477|2022 (2 gold), F-b30ad653c34f|2022 (1), F-ef8e42c180d9|2025 (3), F-f5a014432ede|2022 (11). The base scores 0 everywhere; seed 2 gets the one entry of F-b30ad653c34f, seed 0 two of three in F-ef8e42c180d9, nothing else is found.

**Rule H2 applied to dev, for illustration only:** "nicht entscheidbar" (17 gold entries, below 20; three kinds without gold). The mean difference adapter minus base is +0.074 in macro-F1 and +0.054 in field accuracy, but seed 1 shows no difference at all, so even a decidable set would not have read "gestuetzt".

**Resources:** base generation 38.6 s for 13 sentences (peak MLX 3.02 GB); each adapter about 21 s (peak 3.64 GB); process RSS about 2.6 GB throughout.

## Export: the portable adapter path

`mlx_lm.fuse --dequantize` (11 s) merged seed 0 into the dequantized base; llama.cpp's converter, taken from `ghcr.io/ggml-org/llama.cpp:full` (digest `sha256:b91c3f6cdb840d2ade0f000ed27ad2db459b008b1c1e1065c0bea8c36e61900d`, `convert_hf_to_gguf.py` SHA-256 `e816a9d7…4133`), wrote GGUF f16 (8.05 GB, `b7a1c824…31b5`, 36 s) and Q8_0 (4.28 GB, `26f3b9db…0a26`). Both were served by a separate Ollama 0.40.10 instance on 127.0.0.1:11436 with its own model folder, prompts sent in raw mode as rendered by `change_extractor.render`, greedy.

| Compared with the native MLX adapter (seed 0), 13 dev sentences | Same text | Same records | Prompt tokens equal |
|---|---|---|---|
| MLX, fused and dequantized | 13 | 13 | yes |
| GGUF f16, Ollama (Metal) | 13 | 13 | 13 of 13 |
| GGUF Q8_0, Ollama (Metal) | 13 | 13 | 13 of 13 |

11 of the 13 dev answers are the empty list, so this parity rests on two non-empty answers. An extra check ran the same three models on the 66 train sentences (a parity check only, no evaluation claim): both GGUF files agree with the native adapter on 63 of 66 answers, text and records, and with each other on all 66. Of the three differences, two are sentences where MLX answered the empty list and the GGUF models one record, and one is a GGUF answer that ran to the token cap (truncated, a failure) where MLX stopped after 178 tokens. A plausible cause, not tested: the abstention decision is a near tie that small numeric differences flip. The native adapter answered non-empty on only 7 of its 66 training sentences (55 of their targets are non-empty): it does not reproduce its own training data. Wall time for the 66 sentences: MLX 101.8 s, GGUF Q8_0 111.1 s, GGUF f16 185.7 s (the f16 time includes the 2374-token runaway). Not run: the GGUF in the Linux container (the containers' virtual machine has 7.7 GiB, shared with the running demo stack; a 4.3 GB model beside it risked the demo).

## Variant C

`extractor_context.extract_context(passages, extractor)` cuts each retrieved passage into sentences with the training data's splitter, sends each sentence that writes a position code to the extractor and maps the offsets into the passage text (`passage.text[start:end]` is the evidence). `render_context` writes the records as an escaped `<extraktion>` block that calls them model output and not official values; only the evidence span of the passage is quoted. An answer that is invalid under the contract, or a failing call, drops that sentence's records and counts one extractor error; a record for a position the sentence does not write is dropped and counted. Six offline tests use a scripted extractor; no generator was run. In the protected Z4 run of 9 and 10 December 2026 variant C used the regex arm (`z3-regex`), not a LoRA adapter ([Z4 primary run](2026-12-11-z4-primary-run.md), Limits).

## Hand check

`extractor_dataset.py check-sheet` writes one row per used label (train sentences with at most 3 codes and every dev sentence: 132 rows, 111 changes and 21 named-unchanged positions, with both spans as offsets and as text) and marks a deterministic 20 percent sample per label kind, rounded up, by SHA-256 of seed, sentence and position: 28 rows, 23 of the 111 changes and 5 of the 21 named-unchanged positions. This page said 27 rows until 2026-12-19; the script marks 28. The 28 rows, each with its sentence, its label and both spans, and the points to check stand in the [hand-check sheet](2026-12-20-z3-label-hand-check.md); all are train (20) or dev (8) material of the frozen split.

**The hand check is done: Erhan checked the 28 rows on 2026-12-20.** 15 `richtig`, 13 `korrigieren`, 0 `verwerfen`.

| Field | Rows corrected, of 28 |
|---|---|
| Label (change or named-unchanged) | 0 |
| `art` | 0 |
| TP values | 0 |
| Evidence span (rule E) | 13, all of them changes (13 of the 23 sampled changes; none of the 5 named-unchanged positions) |
| Reason span (rule R) | 1 (sheet row 35, also among the 13) |

In 12 of the 13 corrections the checker's evidence span holds rule E's clause and extends it, to the whole sentence, the heading or the start of an enumeration; in one it is a different, overlapping range. Each correction stands with its offsets and its reason in the [hand-check sheet](2026-12-20-z3-label-hand-check.md).

What follows for this page:

- **Dataset v1 and its results stay valid as pinned.** The probe records (`f7055d01…94df`), `train.jsonl` (`74d949b3…89d1`) and `dev.jsonl` (`ec19f0fd…456c`) are unchanged, no adapter was trained again, and every figure on this page is a result on that dataset as pinned. A corrected dataset is a new version under a new hash, with its own run; that is a later ticket.
- In the sample the label, `art` and the TP values agree with the checker in all 28 rows, so the figures on those fields (positions found, field accuracy, macro-F1) rest on labels the check found no fault in.
- Evidence-span F1 measures agreement with rule E, which differed from the checker in 13 of the 23 sampled changes; it is no measure of agreement with a person. The reason spans differed in 1 of 28.
- The check is one person's, on a sample of 28: it says how often rule E and rule R differ from his reading in that sample, not how often they are wrong in all 132 rows.

Every test gold span is to be checked by hand before the test run (ZB1); no test gold has been built.

**Added 23 December 2026:** Erhan checked the other 104 rows on 22 and 23 December: 96 confirmed, 5 corrected, 3 discarded. So V1 has five wrong labels (rows 98, 101, 130, 131 and 132, called unchanged), two reasons that explain an earlier decision (rows 83 and 93) and three rows with a wrong sentence cut (17, 18 and 22). The corrected data set is [V2](2026-12-23-z3-dataset-v2.md), with its own hashes and runs.

## Limits

- Dev measures one kind: a constant "text" answer would be perfect on `art`, and a three-kind adapter is not tested at all. The dev comparison is development evidence on 4 families and 17 entries, not an H2 result.
- Labels say what changed in the list, often not what the sentence says (calibration above). A plausible cause of the abstention, not tested: the adapters learned to abstain where the sentence gives no cue.
- Evidence and reason spans are rule-based silver spans; evidence-span F1 measures agreement with rule E, not with hand spans. Character offsets are hard for the models: every evidence span the adapters gave was [0, 100], whatever the sentence, and the mean offset error of the few matched predictions is about 100 characters.
- The frozen contract counts a string `art` as invalid; the diagnostic shows that this decides the base-versus-adapter ordering on dev.
- The P13 dev-set families are train now, so the P13 dev comparison is no clean dev check (split worker, finding 2).
- What changed against the plan of interim report 1 (record counts, test records, hand check, usage rights) is set out with its reason in [Changes since the interim reports](../method/changes-since-interim-reports.md).
- The protocol was fixed before the first run and not tuned. A configuration that reproduces the training targets (chosen by a train-only criterion, for example the decision-token accuracy above) is untested; changing it now needs a recorded decision before any further dev comparison.

## Measurement logs

The run folder of 2 December 2026 was not kept: the per-seed training output of `mlx_lm` (loss per report, learning rate, iterations), the adapters with their configuration, the dev answers and the dev report JSON. On 12 December 2026 it was neither on the machine that ran it nor in the repository. What remains of the original run is what this document recorded at the time: the per-seed table under "Rendering, decoding and training" (training time, peak memory, first and last training loss, dev validation loss before and after, adapter SHA-256 prefixes) and the results tables.

The measurement logs now published come from the repeat run of 12 December 2026 (next section), not from the original run: `tools/commentary_rag/results/2026-12-12-z3-repeat/` holds per seed `train-log.json` (every loss report) and `adapter_config.json`, the `.meta.json` of all four generations, the dev report JSON, a `SHA256SUMS` over the whole runs folder (adapter weights and dev answers included, which are not committed) and a README with machine, package versions, commands and the load before each step.

## Repeat run of 12 December 2026

A repeat run of 2026-12-12 of the run above, decided in #151: same records, same dataset files, same settings, same seeds and the same commands (Reproduce), on an Apple M1 Pro with 32 GB, local only, USD 0. Nothing was tuned or changed. Train and dev only; the test evaluation stays not run. Before any training, `train.jsonl` hashed to `74d949b3…89d1` and `dev.jsonl` to `ec19f0fd…456c`. Environment: mlx-lm 0.32.2, mlx 0.32.5, transformers 5.25.1, numpy 2.5.5, Python 3.12.13, as recorded for the original run. The base model (revision `50d42775…`) was downloaded again on 12 December 2026, because the local cache no longer held it; its `model.safetensors` hashes to `2a73c6c2…173f`. The original run did not record that hash. The run started after the fresh-start review of #152 had finished, at a one-minute load average of 1.2 to 1.9 before each step; two idle analyst container stacks stayed up (details in the folder's README). Logs: `tools/commentary_rag/results/2026-12-12-z3-repeat/`.

| Seed | Training: reported · repeat | Peak MLX memory: reported · repeat | Train loss, first and last report: reported · repeat | Dev validation loss, before and after: reported · repeat | Adapter SHA-256: reported · repeat |
|---|---|---|---|---|---|
| 0 | 490.1 s · 466.4 s | 4.83 GB · 4.83 GB | 0.608, 0.144 · 0.608, 0.144 | 0.932, 0.149 · 0.932, 0.149 | `15911c5d…3483` · `15911c5d…3483` |
| 1 | 486.2 s · 463.2 s | 4.83 GB · 4.83 GB | 0.618, 0.128 · 0.618, 0.128 | 0.932, 0.169 · 0.932, 0.169 | `1938c3be…bbcc` · `1938c3be…bbcc` |
| 2 | 484.9 s · 463.4 s | 4.73 GB · 4.83 GB | 0.594, 0.141 · 0.594, 0.141 | 0.932, 0.125 · 0.932, 0.125 | `99106b71…ff3d` · `99106b71…ff3d` |

| Dev arm (11 primary sentences, 17 gold entries) | Contract-valid: reported · repeat | Gold entries found: reported · repeat | Fields right art · gueltig_ab · tp_alt · tp_neu: reported · repeat |
|---|---|---|---|
| base, frozen contract | 5/11 · 5/11 | 0/17 · 0/17 | 0 · 0 · 0 · 0 both |
| base, string `art` forgiven (diagnostic) | 9/11 · 9/11 | 4/17 · 4/17 | 1 · 4 · 4 · 4 both |
| LoRA seed 0 | 11/11 · 11/11 | 2/17 · 2/17 | 1 · 2 · 2 · 2 both |
| LoRA seed 1 | 11/11 · 11/11 | 0/17 · 0/17 | 0 · 0 · 0 · 0 both |
| LoRA seed 2 | 11/11 · 11/11 | 1/17 · 1/17 | 1 · 1 · 1 · 1 both |

Differences, as found:

- **Training time:** 21.5 to 23.7 s shorter per seed (about 5 percent). Plausible, not established: a different state of the machine (other processes, the containers' virtual machine, temperature); the original run's load was not recorded.
- **Peak MLX memory, seed 2:** 4.83 GB in the repeat against the reported 4.73 GB; seeds 0 and 1 are equal. Plausible, not established: MLX's peak counts the buffers alive at one moment, which can depend on when freed memory is returned; a recording slip in the original table is not ruled out either.
- **Generation:** base 38.8 s for 13 sentences (reported 38.6 s), adapters 21.7, 19.6 and 20.7 s (reported about 21 s); peak MLX 3.02 GB and 3.64 GB as reported. Mean seconds per primary sentence: base 1.8 (median 2.1) against the reported 2.0, the seeds 1.5, 1.3 and 1.4 as reported. Process RSS was about 2.6 GB in training and in the adapter generations, as reported, but 1.44 GB in the base generation, where the original recorded about 2.6 GB "throughout"; cause not established.
- **No difference** in anything the model computed: the first and last train loss and the validation loss before and after agree to the three decimals reported, and each adapter's SHA-256 agrees in the 12 hex digits the original recorded (its full hashes were not kept, so byte identity is likely but not established). Every dev figure of "Results on the dev families" is reproduced: the table above, field accuracy, macro-F1, evidence-span F1, offset errors, reason and abstention counts, the per-group results, the enumerations, the predicted kinds and rule H2 on dev ("nicht entscheidbar", mean difference +0.074 in macro-F1 and +0.054 in field accuracy). MLX training is not guaranteed to be bit-identical across runs; on this machine and with these pins it gave the same recorded values.

## Plausible causes (not tested)

Each of these fits the measurements above; none was tested as a cause.

- The adapters answer in the contract's format but abstain: fine-tuning may have taught the format (mean loss over the gold answers 0.82 for the base, 0.13 for the adapter) while moving the one decision token, open a record or close the list, towards closing (gold token most probable in 8 of 55 positive training sentences with the reloaded adapter, 27 of 55 for the base).
- The training and validation loss fell while greedy decoding still chose the empty list: the loss is spread over the whole target, while the abstention is decided at one token (median margin -0.375 nats for seed 0).
- The adapters may have learned to abstain where the sentence gives no cue: labels come from the list diff, and the sentence often does not say what changed (calibration above).
- The three train answers where the GGUF exports differ from the native adapter: small numeric differences may flip a near tie at the abstention token.
- The training set may be too small to move that decision: 66 sentences with 80 gold entries, where the literature names a few hundred to a few thousand examples for fine-tuning (Huyen, 2025, pp. 309, 335, 340; ZB4, 5.4).
- The dev families carry one kind of change only (text, 17 of 17), so the dev comparison cannot show how the adapters treat the other three kinds.

What would test the causes of the abstention is named under Limits: a configuration chosen by a train-only criterion, which needs a recorded decision before any further dev comparison.

## What this page does not yet record

Added 12 December 2026.

- **Adapted modules:** the adapter configuration of the repeat run (`tools/commentary_rag/results/2026-12-12-z3-repeat/adapter-seed-0/adapter_config.json`) sets rank 8, scale 20, dropout 0, 8 layers and 66 training items and names no target modules; `extractor_mlx.py` calls `linear_to_lora_layers` without a `keys` entry, so the library default applies. The adapted module names are not recorded in the repository. Read from the source of mlx-lm 0.32.2, not from the adapter weights (which are not committed): without `keys`, `mlx_lm/tuner/utils.py` converts every linear and embedding module of the last `num_layers` decoder blocks, and a decoder block of `mlx_lm/models/qwen3.py` holds the linear modules `self_attn.q_proj`, `self_attn.k_proj`, `self_attn.v_proj`, `self_attn.o_proj`, `mlp.gate_proj`, `mlp.up_proj` and `mlp.down_proj` (no embedding). By that reading these seven projections in the last 8 blocks were adapted; the weights file of a run would confirm it. Checked again on 2026-12-20: the repeat run's `adapter_config.json` and `train-log.json` name no module and no count of trainable parameters, and a search of this Apple M1 Pro (32 GB) on 2026-12-20 found the adapter weights of neither run, so the reading from the library source is all there is.
- **Adapted modules, read from the weights on 23 December 2026:** the three V1 adapters were trained again that day as the control for [V2](2026-12-23-z3-dataset-v2.md) and came out with the SHA-256 of 12 December. Each `adapters.safetensors` holds 112 tensors, `lora_a` and `lora_b` for seven modules in the last 8 of the 36 decoder blocks (`model.layers.28` to `model.layers.35`): `self_attn.q_proj`, `self_attn.k_proj`, `self_attn.v_proj`, `self_attn.o_proj`, `mlp.gate_proj`, `mlp.up_proj` and `mlp.down_proj`, together 3,670,016 parameters. This confirms the reading from the library source.

## Labelling criteria

Added 2026-12-19. Interim report 1 planned annotation guidelines (ZB1, 4.3, phase 1). No stand-alone guideline was written, and no reason was recorded at the time. The criteria the labels follow are written where they are applied:

- the gold rules of the change records: the module docstring of `tools/commentary_rag/extractor_dataset.py` (rules 1 to 8 of the specification of 1 December 2026, the "stated number" test of `change_extractor.is_stated`, rules E and R for the spans), summarised under "Data" above;
- the answer rubric of the commentary pilot: `tools/commentary_rag/rubric.json`, AI-drafted and still marked provisional;
- the rating guide of the Z4 reference: `tools/commentary_rag/z4/BEWERTUNGSANLEITUNG.md`.

The [hand-check sheet](2026-12-20-z3-label-hand-check.md) repeats, for the extractor labels, the points a checker decides on.

## Usage rights of the BAG texts

Added 2026-12-19, assessment of 2026-12-20. Interim report 1 planned to clarify the usage rights of the source texts before training and to document them (ZB1, 4.1, Table 3, and 6). That was not done before the training of 2 December 2026, and no reason was recorded at the time.

**The author's assessment (Erhan, 2026-12-20), not legal advice: the texts used are not protected by copyright.** The training data come from two kinds of BAG text: the Analysenliste (its workbooks give the labels) and the BAG's commentaries on its editions (they give the sentences).

- **The Analysenliste is an official enactment.** Art. 28 para. 1 of the Krankenpflege-Leistungsverordnung (KLV, SR 832.112.31): "Die in Artikel 52 Absatz 1 Buchstabe a Ziffer 1 KVG vorgesehene Liste gehört unter dem Titel Analysenliste (abgekürzt «AL») als Anhang 3 zu dieser Verordnung." Para. 2: "Die Analysenliste wird in der AS und in der SR nicht veröffentlicht. Die Änderungen und konsolidierte Fassungen der Liste werden auf der Website des BAG publiziert." ([fedlex](https://www.fedlex.admin.ch/eli/cc/1995/4964_4964_4964/de#art_28), version of 1 August 2026, read on 2026-12-20.)
- **The commentaries are official reports of an authority.** They are the BAG's published explanations of each edition of that annex.
- **Neither is protected.** Art. 5 para. 1 of the Copyright Act (URG, SR 231.1), "Nicht geschützte Werke": "Durch das Urheberrecht nicht geschützt sind: a. Gesetze, Verordnungen, völkerrechtliche Verträge und andere amtliche Erlasse; […] c. Entscheidungen, Protokolle und Berichte von Behörden und öffentlichen Verwaltungen; […]" ([fedlex](https://www.fedlex.admin.ch/eli/cc/1993/1798_1798_1798/de#art_5), version of 1 July 2025, read on 2026-12-20). The Analysenliste falls under letter a, the commentaries under letter c.

The BAG's website links its legal notice in the footer ("Rechtliches") to the notice of the federal authorities, https://www.admin.ch/gov/de/start/rechtliches.html, retrieved on 2026-12-20. Its section on copyright says "Für die Reproduktion jeglicher Elemente ist die schriftliche Zustimmung der Urheberrechtsträger im Voraus einzuholen." and gives the rights to "Inhalten … auf den Websites der Bundesbehörden" to the authorities "oder den speziell genannten Rechtsinhabern". By the same assessment that notice concerns the website's own protected elements; it does not make an enactment or an official report protected that Art. 5 URG leaves unprotected. The BAG's own page behind its footer link "Impressum", "Ergänzende Informationen zur Datennutzung" (https://www.bag.admin.ch/de/ergaenzende-informationen-zur-datennutzung, published 24 March 2022, retrieved on 2026-12-20), states no terms for reuse.

What this leaves open: the assessment is the author's and was not checked by a lawyer. Whether a single commentary qualifies as a report under letter c was not checked document by document. The adapters and the dataset files stay unpublished as before (the weights and the JSONL files are not committed; the records are rebuilt from the public documents by `tools/commentary_rag/probe_records/`).

Added 2026-12-27: On 23 December 2026 Erhan decided to hand in unchanged copies of the seven BAG files the product reads on the university's GitLab only, not on GitHub; there is no written consent of the BAG.

## Where each part is

**Added 23 December 2026:** The corrected data set, named below as a later ticket, exists as [V2](2026-12-23-z3-dataset-v2.md). It corrects five labels, the reasons of rows 83 and 93 and the sentence cuts of three rows (17, 18 and 22) that were found to be wrong in V1. The adapted modules are now read from the weights (section "What this page does not yet record").

| Item asked for | Where | What is missing |
|---|---|---|
| Code | `tools/commentary_rag/probe_records/` (records build), `extractor_dataset.py`, `change_extractor.py`, `extractor_mlx.py`, `extractor_dev_report.py`, `extractor_metrics.py`, `extractor_test_eval.py`, `extractor_export.py` (all under `tools/commentary_rag/`) | nothing |
| Data provision | `tools/commentary_rag/probe_records/README.md` and `inputs.json` (the 53 public BAG documents with URL and SHA-256), `tools/commentary_rag/split/` (frozen split), section "Data" | the dataset files themselves (rebuilt byte for byte by the commands under Reproduce, not committed); a legal check of the usage rights (section "Usage rights of the BAG texts" gives the author's assessment, not legal advice) |
| Labelling criteria | Section "Labelling criteria" | a stand-alone annotation guideline |
| Settings | Section "Rendering, decoding and training", `tools/commentary_rag/extractor_h2_freeze.json`, `tools/commentary_rag/templates/qwen3-4b-instruct-2507-4bit-50d42775.jinja` | the names of the adapted modules, read from the library source and not from a weights file (section "What this page does not yet record") |
| Measurement logs | `tools/commentary_rag/results/2026-12-12-z3-repeat/` (repeat run of 12 December 2026, section "Repeat run of 12 December 2026") | the run folder of 2 December 2026, not kept (section "Measurement logs"); the adapter weights and dev answers of either run, hashed in `SHA256SUMS` but not committed |
| Evaluation | Sections "Results on the dev families" and "Export", `extractor_metrics.py`, `extractor_dev_report.py`; the hand check of the silver labels, done on 2026-12-20, 15 `richtig`, 13 `korrigieren`, 0 `verwerfen` of 28 (section "Hand check") | the test gold, not built; the one-time test evaluation (`extractor_test_eval.py`), frozen and not run; a dataset version with the 13 corrected evidence spans and the 1 corrected reason span, a later ticket |
| Interpretation | Sections "Plausible causes (not tested)" and "Limits" | a test of any cause: each is a hypothesis |

## Reproduce

The report reads `<runs>/base/dev-answers.jsonl` and `<runs>/adapter-seed-<n>/dev-answers.jsonl` for seeds 0, 1 and 2. Running the training again is a new run with new logs (Limits, Measurement logs); the repeat run of 12 December 2026 ran these commands with all four package pins (`--with mlx==0.32.5 --with transformers==5.25.1 --with numpy==2.5.5` added) and from the runs folder (its README). The first two commands rebuild the probe records outside the repository (`records.json` `f7055d01…94df`); the dataset step then writes `train.jsonl` `74d949b3…89d1` and `dev.jsonl` `ec19f0fd…456c`. Details and the inputs: `tools/commentary_rag/probe_records/README.md`.

```bash
uv run --project services/ingestion --no-sync python tools/commentary_rag/probe_records/build_records.py fetch --raw <raw>
uv run --project services/ingestion --no-sync python tools/commentary_rag/probe_records/build_records.py build --raw <raw> --out <build>
python3 -I tools/commentary_rag/split/freeze_split.py verify
python3 -I tools/commentary_rag/extractor_dataset.py build --records <build>/records.json --out <data>
HF_HUB_OFFLINE=1 uv run --no-project --python 3.12 --with mlx-lm==0.32.2 python tools/commentary_rag/extractor_mlx.py \
  generate --model <mlx-community/Qwen3-4B-Instruct-2507-4bit@50d42775> --items <data>/dev.jsonl --max-tokens 2374 --out <runs>/base/dev-answers.jsonl
for seed in 0 1 2; do
  HF_HUB_OFFLINE=1 uv run --no-project --python 3.12 --with mlx-lm==0.32.2 python tools/commentary_rag/extractor_mlx.py \
    train --model <same> --data <data> --seed "$seed" --max-tokens 2374 --out <runs>/adapter-seed-"$seed"
  HF_HUB_OFFLINE=1 uv run --no-project --python 3.12 --with mlx-lm==0.32.2 python tools/commentary_rag/extractor_mlx.py \
    generate --model <same> --adapter <runs>/adapter-seed-"$seed" --items <data>/dev.jsonl --max-tokens 2374 \
    --out <runs>/adapter-seed-"$seed"/dev-answers.jsonl
done
python3 -I tools/commentary_rag/extractor_dev_report.py --data <data> --runs <runs> --out <report.json>
```

Added on 27 December 2026: words naming the tooling of an installation removed on 13 December 2026 were replaced in 2 lines of this page. Nothing measured changed. Commit `49531197` holds the page before the edit.
