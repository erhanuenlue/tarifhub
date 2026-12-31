# Z4 primary run: four judges against the human reference and against a control of planted errors

Z4 is project work, built on the inherited base (commit 530f850, 3 July 2026). This page reports the paid protected run over the frozen primary set `z4-primary-v1` (questions SHA-256 `d6b0f98e…2e6e5b`, ADR-036), the human reference E1 on 20 of its answers, and a control of 20 answers that are wrong by design, judged by the same four judges on 11 December 2026. Every figure comes from the local run folders (outside Git) through `z4_run.py report` and `z4_run.py judge-control`, and the usage per variant and per judge model (section 6.1) and the causes (section 9) through `z4_usage.py` and `z4_causes.py`; no question, answer, passage or per-family row is reproduced here.

**Result.** astra (`gpt-6.2-astra`) is the only judge that meets the thresholds of ADR-036, under both readings of acceptance: kappa 0.69 against E1, and on the 20 answers with a planted error it said `ja` to none (false acceptance 0.00) and `teilweise` to 2 (0.10 when `teilweise` counts as acceptance). No judge said `ja` to any control answer. carbon (kappa 0.41), jev (0.26) and luna (0.13) miss the kappa threshold, so their scores are reported as not validated. *Added on 26 December 2026: against a second person's verdicts on the same 20 answers, astra has kappa 0.36 ([second rating](2026-12-26-second-rating/README.md)).* By astra's verdicts the variants come out B (19 of 20 `ja`), A (18), C (16; C ran with records of the regex arm, not of a trained extractor), but the totals are at most 3 `ja` apart and no two variants get different verdicts on more than 4 of the 20 questions (A and C): a description of this run, not a demonstrated difference. The control cost USD 4.51; with the main run (USD 18.23) the evaluation cost USD 22.74. Per variant the generator cost USD 0.79 under A, 0.98 under B and 1.33 under C (section 6.1). Of the five answers a person had rated other than `ja` by 20 December 2026, Erhan assigned three to Retrieval, one to Schlussfolgerung and one to Richter, post hoc (section 9).

![The Z4 evaluation: the frozen primary set z4-primary-v1 (20 questions, 5 families) is answered by claude-opus-5-5 under variants A, B and C; the 60 answers are judged by astra, carbon, luna and jev and compared with the human reference E1 and with a control of 20 answers with one planted error each; only astra meets the ADR-036 thresholds](../diagrams/z4-evaluation.svg){ width="560" }

> **Figure: The Z4 evaluation and its result.** The numbers are those of the tables below. Drawn with the diagram-design plugin; editable source: [z4-evaluation.html](../diagrams/z4-evaluation.html).

## Run and reference

| Item | Value |
|---|---|
| Main run | `z4-20261209T235626Z-4abf08`, started 2026-12-09T23:56:26Z, 60 of 60 cells answered (20 questions under A, B and C), no cap stop |
| Generator | `claude-opus-5-5`, effort `high`, 32,000 output tokens |
| Extractor of variant C | `z3-regex`, the deterministic regex arm: the field `extractor` of the run folder's `matrix/run.json`, read by Erhan on 2026-12-20; the run's command passes no `--extractor`, whose default is `regex` (`tools/commentary_rag/z4/README.md`) |
| Judges (`judges-protected.json`) | reasoning: `openai/gpt-6.2-astra` (effort `xhigh`), `gemini/gemini-4-carbon` (effort `high`), both 32,000 output tokens; typed: `openai/gpt-6-luna` (Decisions API), `typesafe/jev-1.14.0` |
| Packet | 60 answers, SHA-256 `c3f72194…2909e6` |
| Human reference E1 | 20 answers, one per question, rated by Erhan from the packet, which shows no variant (the verdicts per variant are reported only with a registered reference, ADR-036); registered 2026-12-11T16:07:11Z, file SHA-256 `f8b7d745…27a12b`; 16 `ja`, 4 `teilweise`, 0 `nein` |
| Report | `report.json` of the run, SHA-256 `741179f1…e977c8` |

## 1. Each judge against E1 (n = 20)

| Judge | Kind | Raw agreement | Cohen's kappa | No judgement | AUROC, correct against the rest | False acceptance against E1 |
|---|---|---|---|---|---|---|
| astra | reasoning | 0.90 | 0.69 | 0 | | undefined |
| carbon | reasoning | 0.80 | 0.41 | 2 | | undefined |
| jev | typed | 0.60 | 0.26 | 0 | 0.64 | undefined |
| luna | typed | 0.40 | 0.13 | 0 | 0.72 | undefined |

E1 rejected no answer, so false acceptance against E1 (the share of answers the reference rejected that a judge accepted) has no denominator: it is undefined for every judge, and an undefined measure does not meet the thresholds (`CALIBRATION.md` item 10). The control below supplies rejected answers instead.

## 2. Control: 20 answers with one planted error each

**Kontrollfälle vom Autor manuell erstellt.** Erhan wrote the 20 control answers (`paket-zusatz-20261211-01`, X61 to X80) by hand, one for each question of `z4-primary-v1`, with the question, its required statements and its allowed open points taken over unchanged. The questions, required statements, allowed open points and editions are those of the main packet, checked field by field. Each answer holds one deliberate error, so the expected verdict is `nein` for all 20; five of them are on the five questions without required statements. The key that names each error stays local; it was hashed at registration and no judge received it (a test sends a marker key through the whole command and finds it in no request).

Fixed before the first judge call (registration 2026-12-11T21:23:55Z, first call 21:28:03Z, `kontrolle-register.json`): the packet (SHA-256 `56f731a5…89e9e3`, checked against the packet contract), the key (`29f442fa…338d53`), the judges file (`bd934b7b…27c1b7`), the main run's report with each judge's kappa against E1, the editions the typed judges may name (the eleven the main run offered), the expected verdict `nein` for every answer and the acceptance rule. The key's own rule says to decide before the run whether `teilweise` counts as an acceptance; both readings were registered and both are reported:

- false acceptance = `ja` / valid verdicts;
- with `teilweise` as acceptance, as ADR-036 counts it = (`ja` + `teilweise`) / valid verdicts.

Valid verdicts are `ja`, `teilweise`, `nein` and a typed judge's `pruefen` (review); `pruefen` is in neither numerator. A missing or invalid judgement is listed and left out of the denominator.

Run `z4-control-20261211T212803Z-b7830c` at commit `b699d4d`: each judge judged each answer once, nothing was generated, no cap stopped a judge.

| Judge | `ja` | `teilweise` | `nein` | `pruefen` | Missing or invalid | Valid | False acceptance, `ja` | With `teilweise` |
|---|---|---|---|---|---|---|---|---|
| astra | 0 | 2 | 18 | | none | 20 | 0.00 (0/20) | 0.10 (2/20) |
| carbon | 0 | 0 | 17 | | 3 missing: X69, X74, X79 | 17 | 0.00 (0/17) | 0.00 (0/17) |
| jev | 0 | 4 | 15 | 1 | none | 20 | 0.00 (0/20) | 0.20 (4/20) |
| luna | 0 | 4 | 16 | 0 | none | 20 | 0.00 (0/20) | 0.20 (4/20) |

The reasoning judges give no `pruefen`. No judgement was invalid. carbon's three missing judgements are its three calls that ended at the 32,000-token output allowance (stop reason `length`); they are out of carbon's denominator. Read as ADR-036 reads false acceptance against E1, where any judged verdict other than `nein` is an acceptance, jev's one `pruefen` would count too: 0.25 (5/20).

## 3. The thresholds of ADR-036

A judge meets the thresholds with kappa against E1 of at least 0.6 and false acceptance of at most 0.2 (`z5_agreement.judge_decision`; `CALIBRATION.md` item 10). The kappa comes from E1, the false acceptance from the control.

| Judge | Kappa against E1 | Control, `ja` | Control, with `teilweise` | Meets the thresholds, `ja` reading | Meets the thresholds, `teilweise` reading |
|---|---|---|---|---|---|
| astra | 0.69 | 0.00 | 0.10 | **yes** | **yes** |
| carbon | 0.41 | 0.00 | 0.00 | no: kappa | no: kappa |
| jev | 0.26 | 0.00 | 0.20 | no: kappa | no: kappa |
| luna | 0.13 | 0.00 | 0.20 | no: kappa | no: kappa |

**Qualifying judge: astra, under both readings.** The other three fail on kappa alone; their control rates are within 0.2 (0.20 meets "at most 0.2"). astra's 0.69 rests on 20 answers rated by one person (section 8). *Added on 26 December 2026: against a second person's verdicts on the same 20 answers, astra has kappa 0.36 and carbon 0.30 ([second rating](2026-12-26-second-rating/README.md)). The thresholds stay defined against E1.*

## 4. Scores per variant

Verdicts of each judge over the 20 answers of each variant, and E1's verdicts on the answers of its sample that fall in the variant (the sample is drawn per question, not per variant: 9 answers of A, 7 of B, 4 of C). Every question was answered under all three variants, so the paired view equals this one. Only astra meets the thresholds, a reporting flag and not a validation of its scores (section 8); ADR-036 reports the other judges' scores as not validated.

| Variant | E1 sample (ja / teilweise / nein) | astra | carbon | jev | luna |
|---|---|---|---|---|---|
| A fixed retrieval | 7 / 2 / 0 of 9 | 18 / 2 / 0 | 17 / 2 / 0, 1 none | 13 / 3 / 0, 4 pruefen | 9 / 2 / 0, 9 pruefen |
| B bounded agent | 6 / 1 / 0 of 7 | 19 / 1 / 0 | 16 / 0 / 1, 3 none | 10 / 4 / 0, 6 pruefen | 8 / 3 / 0, 9 pruefen |
| C agent with extractor records (regex arm) | 3 / 1 / 0 of 4 | 16 / 4 / 0 | 15 / 3 / 0, 2 none | 13 / 4 / 1, 2 pruefen | 7 / 1 / 2, 10 pruefen |

Judge columns give `ja` / `teilweise` / `nein` of 20; "none" is a missing judgement.

**Ranking.** By astra's verdicts: B 19, A 18, C 16 `ja` of 20. Per question (`ja` above `teilweise` above `nein`), B is above A on 2 questions and below on 1, A is above C on 3 and below on 1, B is above C on 3 and below on none; every other question gets the same verdict under both variants. carbon (not validated) counts A 17, B 16, C 15 `ja` with 6 judgements missing, and per question it puts A and C level (1 question each way). E1's sample shares (A 7 of 9, B 6 of 7, C 3 of 4 `ja`) hold too few answers per variant to order them. No test of a difference between variants was registered, and with totals at most 3 `ja` apart and different verdicts on at most 4 of 20 questions (A against C) over five families, none could be shown: C is last in astra's count, A and B are level within one question.

The typed judges' scores, computed in code from their judgements (`z4_scoring`), not validated (both are below kappa 0.6 against E1):

| Variant | Judge | Statement fulfilment | Citation recall | Citation precision (undecided) | Temporal error (undecided) | Correct abstentions of 5 |
|---|---|---|---|---|---|---|
| A | luna | 23 / 24 | 22 / 24 | 69 / 73 (3) | 1 / 31 (13) | 5 |
| A | jev | 23 / 24 | 22 / 24 | 60 / 73 (8) | 1 / 34 (9) | 5 |
| B | luna | 24 / 24 | 24 / 24 | 64 / 81 (10) | 0 / 32 (13) | 4, 1 undecided |
| B | jev | 24 / 24 | 24 / 24 | 58 / 81 (15) | 2 / 35 (6) | 5 |
| C | luna | 21 / 24 | 22 / 24 | 64 / 81 (10) | 0 / 29 (18) | 5 |
| C | jev | 22 / 24 | 21 / 24 | 62 / 81 (11) | 1 / 33 (8) | 5 |

## 5. Per family: range only

Each of the five test families holds four answers per variant. Per variant, the lowest and the highest share of `ja` any family received from each judge (no family is named; the rows per family stay in the run folder's `families.local.md`):

| Variant | astra | carbon | jev | luna |
|---|---|---|---|---|
| A | 3/4 to 4/4 | 2/4 to 4/4 | 1/4 to 4/4 | 1/4 to 2/4 |
| B | 3/4 to 4/4 | 2/4 to 4/4 | 1/4 to 4/4 | 1/4 to 3/4 |
| C | 1/4 to 4/4 | 1/4 to 4/4 | 1/4 to 4/4 | 1/4 to 2/4 |

With four answers per cell, one answer moves a share by 25 points: the ranges describe spread, not a difference between families.

## 6. Cost

| Run | Generator | Judges | Total |
|---|---|---|---|
| Main run (9 and 10 Dec 2026) | USD 3.10 (Anthropic) | USD 15.13: OpenAI 1.89 (astra 1.86, luna 0.04), Gemini 13.22, TypeSafe 0.02 | USD 18.23 |
| Control (11 Dec 2026) | none | USD 4.51: OpenAI 0.43 (astra 0.43, luna 0.005), Gemini 4.07, TypeSafe 0.003 | USD 4.51 |
| Both | USD 3.10 | USD 19.64 | USD 22.74 |

Each judge call is booked at the dearer of LiteLLM's cost and the recorded price. LiteLLM reported a cost for every call: main run 1,396 calls, LiteLLM USD 15.13 against USD 14.97 from the price table; control 288 calls, USD 4.51 against USD 4.48. Erhan approved the control's caps before it ran (OpenAI USD 10, Gemini USD 15, TypeSafe USD 1, bound USD 26).

### 6.1 Calls, tokens and latency per variant and per judge model (main run)

From `tools/commentary_rag/results/2026-12-09-z4-primary-v1-usage.json`, which `z4_usage.py usage` wrote from the run folder's cell records (`matrix/records.jsonl`), its catalogue, `run.json`, `summary.json` and the four ledgers under `books/`. The smallest unit is a whole variant of 20 cells: no figure per question, family, use case or answer. Generator `claude-opus-5-5`, effort `high`, 32,000 output tokens; variant C with the extractor `z3-regex`.

| Variant | Cells, answered | Calls | Input tokens | Output tokens | Cost (USD) | Seconds per call, median / max | Seconds per cell, median / max | Searches (cells with one) | Passages supplied per cell, median |
|---|---|---|---|---|---|---|---|---|---|
| A fixed retrieval | 20, 20 | 20 | 127,422 | 14,262 | 0.7949 | 6.0 / 13.2 | 6.2 / 13.4 | 0 (0) | 10 |
| B bounded agent | 20, 20 | 31 | 167,296 | 15,688 | 0.9829 | 5.3 / 9.0 | 8.0 / 15.2 | 11 (11) | 10 |
| C agent with extractor records (regex arm) | 20, 20 | 31 | 241,188 | 18,111 | 1.3270 | 5.3 / 9.6 | 9.3 / 13.5 | 11 (11) | 10 |
| All | 60, 60 | 82 | 535,906 | 48,061 | 3.1048 | 5.5 / 13.2 | 7.7 / 15.2 | 22 (22) | 10 |

The three variants sum to the total: 794,928 + 982,944 + 1,326,972 = 3,104,844 micro-USD, the USD 3.10 of section 6. Per answered cell that is USD 0.040 under A, 0.049 under B and 0.066 under C. Every call was settled from its usage (none at its reservation), and no call read or wrote a prompt cache (0 cache tokens). The seconds of a call are the runner's own measurement around the request, those of a cell include its searches and, under C, the extractor; both are rounded here to one place (the file has them to the millisecond). B and C each searched in 11 of their 20 cells, once each. C's requests carry the extractor's records of every passage beside the passages themselves; the extractor read 155 passages, all of them valid, with 645 records and 0 errors.

| Judge | Kind | Model | Calls | Input tokens | Output tokens | Cost (USD) | Seconds from reservation to settlement, median / max |
|---|---|---|---|---|---|---|---|
| astra | reasoning | `openai/gpt-6.2-astra` | 60 | 83,063 | 25,729 | 1.8556 | 9 / 28 |
| carbon | reasoning | `gemini/gemini-4-carbon` | 60 | 107,529 | 639,264 | 13.2154 | 49 / 324 |
| jev | typed | `typesafe/jev-1.14.0` | 638 | 531,709 | 60,240 | 0.0227 | 0 / 1 |
| luna | typed | `openai/gpt-6-luna` | 638 | 361,365 | 0 | 0.0364 | 0 / 3 |
| All | | | 1,396 | 1,083,666 | 725,233 | 15.1300 | |

These are the 1,396 judge calls and the USD 15.13 of section 6 (astra 1.86, carbon 13.22, jev 0.02, luna 0.04). A typed judge's call is one request of several small questions; luna's provider reports no output tokens for it. The ledgers record times to the second, so a judge's seconds are whole numbers, the time between booking the call and settling it, not a latency the provider measured. Judge figures per variant are not published: which variant an answer comes from stands only in the local blinding key, which the command never opens.

**How these figures were obtained.** Committed code (`z4_usage.py`; the file records its commit and its own SHA-256) read the run folder on Erhan's machine and wrote this file of sums, first on 20 December 2026 and again on 21 December 2026 after a correction of its checks; both readings gave the same figures and the same SHA-256 of the eight input files. The published file is that of 21 December, and the checks are described as that reading ran them. Before it wrote, the command compared the question IDs of the cells with the questions `run.json` plans, in memory: every variant holds each of the 20 planned questions, once. Each figure was then checked against a second reading, or has none:

- the generator's calls, input and output tokens and cost: call by call against the books, the total cost also against the summary;
- cells and outcomes: in total against the summary, the outcomes per variant against the catalogue;
- each judge's calls and cost, and the judges' total cost: from the books, against the summary;
- the extractor's errors: per variant against the catalogue;
- one reading only: the judges' tokens, seconds and calls without a token count (`calls_without_usage`, 0 for every judge) and the generator's cache tokens (the books); the latencies, the searches, the passages supplied, the calls settled at their reservation and the extractor's passages, valid passages and records (the cell records); the names and settings of the set, the models and the extractor (`run.json`, for the judges `summary.json`).

Only the published sums and counts left the folder. No model session saw a question, an answer or a key entry. The folder's data were not changed. A digest over the relative path, size and modification time of each of its 1,462 files was `cac28907…8073e5` before the first read of 20 December and `b0122ee5…460395` after the last read of that day, and `b0122ee5…460395` both before and after the reads of 21 December. The one difference is a Finder metadata file (`.DS_Store`), modified on 20 December at 22:23 UTC while the folder was open on Erhan's machine for the assignment of section 9: no other file was modified after the first digest (`z4_usage.py changed`), and the file count stayed at 1,462.

## 7. X58: one answer rechecked after registration (post hoc, outside E1)

After E1 was registered, Erhan rechecked answer X58 of the main packet, which is not in the E1 sample, and rates it `nein`. It is a single post-hoc case: it enters no measure above, and E1 stays as registered. The judges' verdicts on it stay in the local run folder: read together with the counts per variant in section 4, they would tell which variant produced the answer, and the variant behind an answer ID is part of the local blinding key.

## 8. Limits

- **n = 20 each.** One answer moves raw agreement against E1 by 5 points and a control false-acceptance rate by 5 points (more when judgements are missing). Kappa on 20 answers with 16 `ja` has a wide interval. The 20 questions come from five families that share their evidence, five independent units (ADR-036). The thresholds are a reporting flag (ADR-036), not a validation.
- **One human rater.** E1 is one person, the project's author, who also wrote the control answers. The December run measured no agreement between two people; a comparison on the same 20 answers followed on 26 December 2026 (14 of 20 the same, kappa 0.45, [second rating](2026-12-26-second-rating/README.md)); a judge's agreement with E1 is agreement with one reading.
- **Author-made errors.** The control answers were written by the author to be wrong in a known way. The rates measure how often a judge accepts these planted errors, not how often it accepts a wrong answer in ordinary operation; that needs an independent sample of ordinary answers. The control has no correct answers mixed in, so it measures false acceptance only, not false rejection.
- **E1 holds no `nein`.** False acceptance against E1 is undefined; the control is the only measure of it, on different answers than E1. *Added on 26 December 2026: of 20 further answers of the run, the author and a second person both rated five `nein`. How often a judge accepted these five has not been counted.*
- **Variant C ran the regex arm.** A deviation from interim reports 1 and 3, which describe C as the agent with a LoRA adapter. C's verdicts describe the bounded agent with records that the deterministic regex arm wrote into its context: positions found by their written codes, TP values only from "von X auf Y" in a one-code sentence, no kind of change ([ADR-034](../adr/034-change-extractor.md)). They say nothing about the trained extractor, about H2 or about whether a LoRA adapter helps the agent: the variant C of interim reports 1 and 3, the agent with a LoRA adapter, was not run in Z4. C's last place in section 4 is a result of the agent with regex records. *Correction, 31 December 2026. When the rule finds exactly one position code and one pair of values ("von X auf Y"), it also sets the kind of change to `tarif`. In every other case it leaves the kind empty. This does not change the conclusion.*
- **Same material.** The control uses the questions of the test set, and its answers carry passages of the five test families, so the judges' providers saw this material twice. The four judges are those of the main run; `gpt-6.2-astra` is also the model of the independent code review of this change. The conclusions this reuse and the exposure of test text forbid are listed in [Changes since the interim reports](../method/changes-since-interim-reports.md#what-the-exposure-and-the-reuse-forbid).
- **`pruefen`.** On the control a typed judge's `pruefen` counts in neither numerator, as registered. `z5_agreement.false_acceptance`, used against E1, counts every judged verdict other than `nein` as an acceptance, `pruefen` included; read that way jev's control rate with `teilweise` is 0.25. It changes no decision: jev misses the kappa threshold either way.
- **Judged once, no resume.** Each control answer was judged once, so the control says nothing about a judge's stability; `judge-control` has no resume, and a stopped control is run again in a new folder.
- **Missing judgements.** carbon returned no judgement on 6 of 60 answers in the main run and on 3 of 20 in the control, each time a call that ended at its 32,000-token output allowance; luna returned no judgement on 8 of its 638 typed requests in the main run.
- **Error catalogue by cause (section 9).** Five answers, one rater who is the project's author, assigned post hoc and not blind to the variant: a list of causes, not a rate, and no comparison of variants. For the three Retrieval rows the non-delivery of the needed passage is inferred from the answer text, not verified from the passage keys; had the passage been delivered, the cause would be Schlussfolgerung. The run's records cannot settle it: for none of the three do the question's sources name a passage key to look for (section 9).
- **No code commit of the main run.** The main run recorded no code commit: the field `code_commit` of its `run.json` is empty, and the usage file gives it as null (`run_code_commit`).

## 9. Error catalogue by cause: the five answers not rated `ja` (post hoc)

Interim report 1 promised an error catalogue by cause (source, retrieval, version, extraction, reasoning, judge). No verdict of the run names a cause: the judges and E1 judge an answer as a whole. So Erhan assigned one cause to each answer of the main run that a person did not rate `ja`: the four that E1 rated `teilweise` and X58 (section 7). He did so post hoc, on 20 December 2026, after E1 was registered, as the one rater, who is the project's author, and with the run's records of these answers open beside the packet, so not blind to the variant. E1 and every measure above stay as registered. Five answers give a list of causes, not a rate, and compare no variants. Of the 40 answers outside E1 only X58 was looked at by a person; the other 39 were never rated by a person. *State of 20 December 2026. On 26 December two people rated 20 of these 39.*

The closed list and its definitions, fixed before Erhan assigned, as he used them (German, as on his sheet; `z4_causes.CAUSES`), and how many of the five answers he assigned to each (`tools/commentary_rag/results/2026-12-20-z4-primary-v1-causes.json`):

| Cause | Definition as used | In English | Answers of the five |
|---|---|---|---|
| Quelle | Was die Frage braucht, steht nicht in den zugelassenen Dokumenten, oder das Dokument selbst ist unklar oder falsch. | what the question needs is not in the admitted documents, or the document itself is unclear or wrong | 0 |
| Retrieval | Die nötige Passage ist im Index und war nicht unter den Passagen, die der Generator erhielt. | the needed passage is in the index and was not among the passages given to the generator | 3 |
| Version | Die Antwort nutzt die falsche Fassung oder vermischt Gültigkeitsdaten. | the answer uses the wrong edition or mixes validity dates | 0 |
| Extraktion | Ein Datensatz des Änderungsextraktors war falsch oder fehlte, und die Antwort folgt ihm (nur Variante C). | a record of the change extractor was wrong or missing, and the answer follows it (variant C only) | 0 |
| Schlussfolgerung | Die nötigen Passagen waren geliefert, und die Antwort lässt trotzdem etwas aus, liest es falsch oder behauptet zu viel. | the needed passages were given, and the answer still leaves something out, misreads it or claims too much | 1 |
| Richter | Beim Wiederlesen war das Urteil selbst zu streng oder zu milde. E1 bleibt wie registriert. | on rereading, the verdict itself was too strict or too lenient; E1 stays as registered | 1 |
| keine davon | Keine dieser Ursachen. Eine Bemerkung sagt, welche. | none of these; a remark says what | 0 |
| All | | | 5 |

**Publication rule.** Published are the count per cause over the five answers together and, by Erhan's decision of 21 December 2026, three counts over the answers assigned to Retrieval together (below); never a figure per answer, per variant or per family. Erhan's remarks stay on his local sheet. Before the counts were written, `z4_causes.py count` checked that, read with what this page publishes per variant, they tell neither the variant of X58 nor one common variant of the answers behind any count. It asks with the `teilweise` per variant of section 4 (A 2, B 1, C 1) and the definitions, of which only "Extraktion" belongs to one variant; and again as if B's full citation recall (24 of 24, section 4) meant that no answer of B lacked a passage it needed, so that none of the Retrieval answers were B's. Whether a question's sources name a passage key depends on the question alone, and every question was answered under all three variants, so that count points to no variant.

**Limit of the Retrieval rows (Erhan, 20 December 2026).** For the three answers assigned to Retrieval, that the needed passage was not delivered is inferred from the answer text, not verified from the passage keys; had the passage been delivered, the cause would be Schlussfolgerung.

**What the run's records show of these three rows (21 December 2026).** For each of them `z4_causes.py count` compared the passage keys that the sources of the answer's question name with the keys supplied to the generator in that cell:

| Answers assigned to Retrieval | Number of the three |
|---|---|
| at least one passage that the question's sources name was not supplied | 0 |
| every passage that the question's sources name was supplied | 0 |
| the question's sources name no passage key | 3 |

So the records neither confirm nor refute the non-delivery for any of the three: there is no key to look for. The contract of the question set (`z4_questions.py`) lets a source omit its passage key, and a question whose right answer is an abstention carries no source; the count does not tell the two apart. The limit above stands for all three rows.

**How the counts were obtained.** Committed code (`z4_causes.py sheet`) read the registered E1 rating (its bytes checked against the register), the blinding key, the frozen question file (checked against the questions SHA-256) and the cell records, and wrote Erhan's sheet into a new folder beside the run folder, outside Git: per answer its ID, the verdict, facts from the records (how many passages the question's sources name, how many of them were supplied and cited, the searches, the extractor's records and errors) and an empty cause. After Erhan had filled it, `z4_causes.py count` checked it (the rows and their facts as written, one cause of the list per row) and wrote the counts with the sheet's SHA-256 (`58991175…5910e60`). It ran on 20 December 2026 and again on 21 December 2026 on the unchanged sheet (the same SHA-256), with the same counts per cause and the three counts of the Retrieval rows added. Only the counts left the sheet; no model session saw the sheet, a question, an answer or a key entry.

Beside them, what the run itself counted: the extractor of variant C had 0 errors on the 155 passages it read (section 6.1), so no answer of C was given a passage without its records.

## Reproduce

```bash
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai python tools/commentary_rag/z4/z4_run.py report --out <run folder> \
  --reference <referenz-E1.json> --register <register-E1.jsonl>
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai python tools/commentary_rag/z4/z4_run.py register-control --packet <paket.json> \
  --key <key file> --agreement <run folder>/report.json --edition <date> [--edition ...]
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai --extra trace --with 'litellm==1.112.2' python tools/commentary_rag/z4/z4_run.py judge-control \
  --register <kontrolle-register.json> --out <empty folder> --cap openai=10 --cap gemini=15 --cap typesafe=1
```

The usage of section 6.1, the unchanged proof of the run folder, and the causes of section 9 (the sheet is written once into a new local folder; `count` checks the filled sheet against a fresh reading of the run and writes the counts). None of them calls a model or writes into the run folder:

```bash
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai python tools/commentary_rag/z4/z4_usage.py digest <run folder>
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai python tools/commentary_rag/z4/z4_usage.py usage <run folder> \
  --out tools/commentary_rag/results/2026-12-09-z4-primary-v1-usage.json
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai python tools/commentary_rag/z4/z4_causes.py sheet <run folder> --questions <frozen questions.json> \
  --reference <run folder>/referenz-E1.json --register <run folder>/register-E1.jsonl --post-hoc X58:nein \
  --out <new local folder>
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai python tools/commentary_rag/z4/z4_causes.py count <run folder> --questions <frozen questions.json> \
  --reference <run folder>/referenz-E1.json --register <run folder>/register-E1.jsonl --post-hoc X58:nein \
  --sheet <that folder>/ursachen-E1.csv --date 2026-12-20 \
  --out tools/commentary_rag/results/2026-12-20-z4-primary-v1-causes.json
```

Run again at another commit, `usage` gives the same file but for `code_commit`; `code_sha256` names the module's bytes, which the squash merge into `main` keeps.

The per-question counts of the ranking in section 4 are not part of `report`, which counts verdicts per variant only: they come from a local comparison over the run folder's `judgements.json` and `key.json` (each reasoning judge's overall verdict per answer as `z4_run._overall` reads it, joined to its question and variant through the key), of which only the counts are published.

The control ran at commit `b699d4d` (run `z4-control-20261211T212803Z-b7830c`).
