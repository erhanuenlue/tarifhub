# Z4 primary run: four judges against the human reference and against a control of planted errors

Z4 is project work, built on the inherited base (commit 530f850, 3 July 2026). This page reports the paid protected run over the frozen primary set `z4-primary-v1` (questions SHA-256 `d6b0f98e…2e6e5b`, ADR-036), the human reference E1 on 20 of its answers, and a control of 20 answers that are wrong by design, judged by the same four judges on 11 December 2026. Every figure comes from the local run folders (outside Git) through `z4_run.py report` and `z4_run.py judge-control`; no question, answer, passage or per-family row is reproduced here.

**Result.** astra (`gpt-6.2-astra`) is the only judge that meets the thresholds of ADR-036, under both readings of acceptance: kappa 0.69 against E1, and on the 20 answers with a planted error it said `ja` to none (false acceptance 0.00) and `teilweise` to 2 (0.10 when `teilweise` counts as acceptance). No judge said `ja` to any control answer. carbon (kappa 0.41), jev (0.26) and luna (0.13) miss the kappa threshold, so their scores are reported as not validated. By astra's verdicts the variants come out B (19 of 20 `ja`), A (18), C (16; C ran with records of the regex arm, not of a trained extractor), but the totals are at most 3 `ja` apart and no two variants get different verdicts on more than 4 of the 20 questions (A and C): a description of this run, not a demonstrated difference. The control cost USD 4.51; with the main run (USD 18.23) the evaluation cost USD 22.74.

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

**Qualifying judge: astra, under both readings.** The other three fail on kappa alone; their control rates are within 0.2 (0.20 meets "at most 0.2"). astra's 0.69 rests on 20 answers rated by one person (section 8).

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

## 7. X58: one answer rechecked after registration (post hoc, outside E1)

After E1 was registered, Erhan rechecked answer X58 of the main packet, which is not in the E1 sample, and rates it `nein`. It is a single post-hoc case: it enters no measure above, and E1 stays as registered. The judges' verdicts on it stay in the local run folder: read together with the counts per variant in section 4, they would tell which variant produced the answer, and the variant behind an answer ID is part of the local blinding key.

## 8. Limits

- **n = 20 each.** One answer moves raw agreement against E1 by 5 points and a control false-acceptance rate by 5 points (more when judgements are missing). Kappa on 20 answers with 16 `ja` has a wide interval. The 20 questions come from five families that share their evidence, five independent units (ADR-036). The thresholds are a reporting flag (ADR-036), not a validation.
- **One human rater.** E1 is one person, the project's author, who also wrote the control answers. There is no inter-rater agreement; a judge's agreement with E1 is agreement with one reading.
- **Author-made errors.** The control answers were written by the author to be wrong in a known way. The rates measure how often a judge accepts these planted errors, not how often it accepts a wrong answer in ordinary operation; that needs an independent sample of ordinary answers. The control has no correct answers mixed in, so it measures false acceptance only, not false rejection.
- **E1 holds no `nein`.** False acceptance against E1 is undefined; the control is the only measure of it, on different answers than E1.
- **Variant C ran the regex arm.** A deviation from interim reports 1 and 3, which describe C as the agent with a LoRA adapter. C's verdicts describe the bounded agent with records that the deterministic regex arm wrote into its context: positions found by their written codes, TP values only from "von X auf Y" in a one-code sentence, no kind of change ([ADR-034](../adr/034-change-extractor.md)). They say nothing about the trained extractor, about H2 or about whether a LoRA adapter helps the agent: the variant C of interim reports 1 and 3, the agent with a LoRA adapter, was not run in Z4. C's last place in section 4 is a result of the agent with regex records.
- **Same material.** The control uses the questions of the test set, and its answers carry passages of the five test families, so the judges' providers saw this material twice. The four judges are those of the main run; `gpt-6.2-astra` is also the model of the independent code review of this change. The conclusions this reuse and the exposure of test text forbid are listed in [Changes since the interim reports](../method/changes-since-interim-reports.md#what-the-exposure-and-the-reuse-forbid).
- **`pruefen`.** On the control a typed judge's `pruefen` counts in neither numerator, as registered. `z5_agreement.false_acceptance`, used against E1, counts every judged verdict other than `nein` as an acceptance, `pruefen` included; read that way jev's control rate with `teilweise` is 0.25. It changes no decision: jev misses the kappa threshold either way.
- **Judged once, no resume.** Each control answer was judged once, so the control says nothing about a judge's stability; `judge-control` has no resume, and a stopped control is run again in a new folder.
- **Missing judgements.** carbon returned no judgement on 6 of 60 answers in the main run and on 3 of 20 in the control, each time a call that ended at its 32,000-token output allowance; luna returned no judgement on 8 of its 638 typed requests in the main run.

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

The per-question counts of the ranking in section 4 are not part of `report`, which counts verdicts per variant only: they come from a local comparison over the run folder's `judgements.json` and `key.json` (each reasoning judge's overall verdict per answer as `z4_run._overall` reads it, joined to its question and variant through the key), of which only the counts are published.

The control ran at commit `b699d4d` (run `z4-control-20261211T212803Z-b7830c`).
