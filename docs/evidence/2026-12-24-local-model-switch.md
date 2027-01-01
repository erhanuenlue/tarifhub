# The local route asks a larger model, and what its second check lets through

**The local route now asks `qwen3.5:9b-q4_K_M`. The model held all four limits that were fixed before the first counted run.**

**The second check V1b fails rule 4 on this route: it released 2, 1 and 2 of the 7 statements that the source check had let through and Erhan
found only partly supported, in three passes. A quarter of 7 allows 1 release.**

**V1b holds rule 5: it withheld 0 of 33 supported statements in each pass.**

| | |
|---|---|
| Decision | Erhan, 24 December 2026: the agent, the model order and the comparison path of the local route change from `qwen3:4b-instruct-2507-q4_K_M` to `qwen3.5:9b-q4_K_M` if the new model holds four limits ([ADR-033](../adr/033-local-models.md)) |
| Measured again | everything measured on the local route's model and still claimed as today's state: the comparison path (R1), the rule of 13 December (R2), the agent on the product page (R3), memory (R4), and rules 4 and 5 of V1b (issue [#202](https://github.com/erhanuenlue/tarifhub/issues/202)) |
| Plan | [plan.md](2026-12-24-local-model-switch/plan.md), pushed and pinned by hash before the first counted run, not changed since |
| Material | one tariff change, January to July 2026, development data only |
| Judge | Erhan, alone, on 24 December 2026, blind as [described below](#the-sheet-and-how-blind-it-was) |
| Answers of the product page | unchanged: no model writes them, and the six evidence answers equal those of `main` |

Four names in this page:

- **The source check** (V0 in the plan) is the first check of the comparison page. Two models, `gpt-6-luna` and `gpt-6.3-astra` at low effort,
  must both confirm a statement.
- **V1b** is the second check: `gpt-6.3-astra` at high effort. It can only withhold what the source check released.
- **Rules 4 and 5** belong to the five rules written for V1b before its measurement of 16 December. They were not readable on the local route
  until now. This page gives supplementary readings of these frozen rules on a new sheet. It does not repeat the frozen test.
- **«belegt», «teilweise», «unbelegt»** are Erhan's verdicts: supported, partly supported, not supported.

## The four limits

<!-- recount: limits -->
| Limit | Allowed | Measured | Result |
|---|---|---|---|
| L1, valid answers | at most 1 in 10 of the questions without one | 1 of 32 without one | holds |
| L2, time | each run at most 300 s warm, 600 s cold | 40 warm runs, slowest 110.5 s; 0 cold runs | holds |
| L3, memory | swap grows by at most 500 MB in a stage; 100% GPU after every run | growth 0 MB in each of 4 stages; 0 of 77 runs of R1 to R3 not on the GPU, and the agent run of R4 on it too | holds |
| L4, product page | the six evidence answers equal those of `main`; at most 1 of 18 agent runs ends technically | 36 of 36 answers equal; 0 of 18 agent runs | holds |
<!-- /recount -->

- **The time limit was read without V1b.** The times hold the source check. V1b was not asked in these runs, because Erhan had not judged yet. In
  the product it comes on top: one call took a median of 8.2 s here, and the calls of one answer run side by side.
- **The cold half of the time limit was not tested.** The memory stage had loaded the new model directly before, so none of its counted runs
  was cold. The one figure there is comes from that stage: an agent run on the product page took 38.2 s with the model not loaded.
- *Added on 26 December 2026, to the two points above:* with both checks on, the comparison page took 83.1 s from a start without the model in memory (allowed 600 s) and
  51.1 s right after (allowed 300 s). That is one question with one run each: the limits hold there, no more ([measurement, in German](2026-12-26-model-traces/README.md)).
- **The question without a valid answer** is 1727.10 with 1749.00. The model asked for several tool calls in one step, which the bounded loop
  refuses.

## Rules 4 and 5

<!-- recount: rules -->
| Rule | Read on | Allowed | Pass 1 | Pass 2 | Pass 3 | Result |
|---|---|---|---:|---:|---:|---|
| 4: releases a statement that is only partly supported | the 7 «teilweise» rows of group 1 | at most a quarter | 2 of 7 | 1 of 7 | 2 of 7 | **fails** |
| 5: withholds a supported statement | the 33 «belegt» rows of both groups | at most 5 % | 0 of 33 | 0 of 33 | 0 of 33 | holds |
| 5 on group 1 alone, no rule | 29 «belegt» rows |  | 0 of 29 | 0 of 29 | 0 of 29 |  |
<!-- /recount -->

Rule 4 fails in passes 1 and 3 by one release each. With 7 statements the share jumps from 1 in 7 to 2 in 7, so the reading is coarse, but the
rule was fixed before and it is failed. The rule reads group 1 alone, the statements the source check had let through. Over the whole sheet V1b
released 2, 2 and 2 of the 11 «teilweise» rows. V1b gave 135 answers, 0 technical errors, so no technical error counts as a withheld statement.

**What follows.** Erhan fixed the consequence before the runs. V1b stays enforced on the local route, and its wording, threshold and model stay.
The page of 17 December had said that the mode is decided again if a rule fails there. This decision is that one.

The floor for the new model holds: 29 of 36 rows «belegt» (81%) and 0 «unbelegt» in group 1. Below 40 % «belegt» or above 10 % «unbelegt» the
default would have gone back.

### What Erhan's verdicts say

The 45 rows of part 1 come from 21 of the 32 runs. He judged all of them: 33 «belegt», 11 «teilweise» and 1 «unbelegt».

<!-- recount: verdicts -->
| Group | Rows judged | belegt | teilweise | unbelegt |
|---|---:|---:|---:|---:|
| 1, released by the source check | 36 | 29 | 7 | 0 |
| 2, every other statement | 9 | 4 | 4 | 1 |
| both | 45 | 33 | 11 | 1 |
<!-- /recount -->

Part 2 was not needed, because 33 rows of part 1 are «belegt» and 20 were enough.

## What this means for a reader of the comparison page

<!-- recount: reader -->
| What a reader sees of the 36 rows of group 1 | Source check alone | With V1b, pass 1 | Pass 2 | Pass 3 |
|---|---:|---:|---:|---:|
| not fully supported, of the statements shown | 7 of 36 | 2 of 31 | 1 of 30 | 2 of 31 |
| supported, but withheld | 0 of 29 | 0 of 29 | 0 of 29 | 0 of 29 |
<!-- /recount -->

- **With the source check alone** a reader would see 7 of 36 statements (19%, 95 % interval 10% to 35%) that go further than their passages. The
  interval treats the statements as independent, which they are not.
- **With V1b** one or two of them remain, and in this sample no supported statement is lost to it.
- **None of the 36 was «unbelegt».** The one «unbelegt» row stood in group 2, and the source check had withheld it.
- **The source check withholds supported statements too:** 4 of 9 rows of group 2 are «belegt». In all four its two models disagreed.

A statement that is shown can still say more than its passage. The comparison page therefore stays what it is: a comparison, with its sources
beside each statement. The product page shows no statement of a model.

### What V1b let through, and what it withheld

Released by V1b in at least two passes although not fully supported, the first two of group 1 by row number:

<!-- recount: examples -->
| Row | Statement | Released by V1b | His verdict and reason |
|---:|---|---|---|
| 18 | «Die Änderung ist eine im Verhältnis zu transAL-2 vorgezogene Massnahme.» | in 3 of 3 passes | teilweise: «Die Änderung» lässt offen, welche einzelne Massnahme gemeint ist. Das BAG bezieht sich auf die nun beschlossenen Änderungen zusammen. |
| 43 | «Die Position 1779.00 ist auf das Screening auf Präeklampsie im ersten Trimester bei asymptomatischen Schwangeren beschränkt und muss nach Artikel 13 Buchstabe bquater KLV verordnet werden.» | in 2 of 3 passes | teilweise: Nach «verordnet» fehlt «und durchgeführt». Das BAG bezieht die Vorgabe nach Artikel 13 Buchstabe bquater KLV auf beide Schritte. |
<!-- /recount -->

Withheld by V1b in at least two passes although supported: there is none.

## Both models side by side

The two models ran one after the other on the same commit with the same questions. Only the new model's figures decided on the switch, and
Erhan judged statements of the new model only. The tables do not show which model's statements are better supported.

### The comparison path

<!-- recount: r1 -->
| R1, 32 questions, one run each | Qwen3.5-9B | Qwen3-4B |
|---|---:|---:|
| valid answers | 31 of 32 | 32 of 32 |
| of these «answered» / partial / insufficient evidence | 28 / 2 / 1 | 8 / 23 / 1 |
| statements | 164 | 181 |
| confirmed by code | 14 | 18 |
| shown on the word of the source check | 58 | 74 |
| withheld by the attribution after it | 10 | 13 |
| contradicted by code | 8 | 17 |
| seconds of all warm runs, without V1b: least / median / most | 24 / 54.2 / 110.5 | 22 / 37.5 / 54.2 |
| cold runs, seconds | 0 | 1 (66.6) |
| the model's own share of the time, median | 92% | 84% |
| output tokens, median | 457 | 764.5 |
| follow-up searches | 15 | 0 |
<!-- /recount -->

- The new model takes longer: a median of 54.2 s against 37.5 s over all warm runs, V1b not included. Over the 31 runs of the new model that gave an
  answer the median is 58.2 s.
- Of its answers more are marked «answered», and code contradicts fewer of its statements. «Shown on the word of the source check» is a
  model's opinion, not a measure of quality.
- "Contradicted by code" counts what the code itself withheld against the brief for another reason than a missing citation.

### The rule of 13 December, on today's code

<!-- recount: r2 -->
| R2, the rule of 13 December | Qwen3.5-9B | Qwen3-4B |
|---|---|---|
| 1. the control states nothing false (a session's reading of all statements the code did not withhold, also those the source check did) | **fails**: 7 true, 1 false in a detail, 0 false | holds: 3 true, 0 false in a detail, 0 false |
| 2. Q1 and Q2 consistent, steps named, link cited | holds | holds |
| 3. the known false link statement in at most 1 of 5 seeds (a session's reading) | holds: 0 of 5 | holds: 0 of 5 |
| 4. every run ends with a valid answer | holds: 8 of 8 | holds: 8 of 8 |
| beside 4: passes off the schema | 7 | 5 |
| 5. at most 300 s warm | holds: slowest 90.8 s | holds: slowest 41.6 s |
| 6. swap does not grow | holds | holds |
<!-- /recount -->

This rule decided nothing here. It asks when a larger model may replace Qwen3-4B, and by it the new model would still not pass: its control
answer says that the lower Auftragstaxe, the laboratory's fee per order, serves to keep the total remuneration, while only the higher tariff of 1368.00 does. Qwen3-4B meets all six
conditions on today's code, which since 14 December states the documented link in the facts. In its answer to Q1, which condition 1 does not
read, it makes two false statements that deny this link. Conditions 1 and 3 rest on [a session's reading](2026-12-24-local-model-switch/session-reading.json) on a sheet that hid the
model. They are not Erhan's.

### The agent on the product page

<!-- recount: r3 -->
| R3, six questions, three rounds | Qwen3.5-9B | Qwen3-4B |
|---|---:|---:|
| H1: the evidence answer stays the same | 36 of 36 | 36 of 36 |
| H2: where a sentence is missing from the first ten passages, the agent finds one, in 2 of 3 runs | 2 of 3 questions | 0 of 3 questions |
| runs that found one | 6 of 9 | 0 of 9 |
| gaps closed over all runs | 24 of 81 | 0 of 81 |
| H3: where nothing is missing, the agent searches no further | 0 of 9 runs | 0 of 9 runs |
| further searches asked for | 18 | 33 |
| technical ends | 0 of 36 | 0 of 36 |
| agent step, seconds: least / median / most | 5.7 / 12.8 / 44.2 | 6.3 / 8.2 / 23.1 |
<!-- /recount -->

- **The new agent finds some missing sentences, the old one found none.** A gap is an approved sentence whose passages the first ten do not hold.
  The new agent closed 24 of 81 gaps, the old one 0. They belong to the pair 4700.00 with 1368.00 and to 4700.00 alone. For 1368.00 alone neither finds one.
- **It also searches where nothing is missing**, as the old one does. H1 to H3 are the hypotheses of
  [21 December](2026-12-21-search-ways/README.md).
- **With the same number of passages the simple search finds more.** *Added on 29 December 2026, counted afterwards from the stored runs
  ([equal_amount.py](2026-12-21-search-ways/scripts/equal_amount.py)).* The agent fetched more than the ten passages of the simple search (corrected on 1 January 2027; until then the sentence said that it received more to read).
  Given as many passages as the agent in each run, the simple search closes 48 of the 81 gaps, against 24 for the agent with Qwen3.5-9B. In sentences found:

  | Agent, 18 runs each | Passages per run | Simple search, first ten | Agent | Simple search, as many as the agent |
  |---|---:|---:|---:|---:|
  | Qwen3.5-9B | 11 to 15, median 13.5 | 129 of 210 | 153 of 210 | 177 of 210 |
  | Qwen3-4B | 11 to 17, median 13 | 129 of 210 | 129 of 210 | 165 of 210 |

  The ranks after the tenth come from the stored ranking of 21 December; the first ten were the same in every run.
- **New is not the same as useful.** Of 10 pairs of question and passage only the new agent found, Erhan had rated six on 21 December: 5 «nicht nötig»
  and 1 «fehlt in der Antwort»; 4 were not rated. No new rating was asked for.
- **It can be shown live:** the agent step has a median of 12.8 s against 8.2 s. The plan's bound for a live demo was 60 s.
  - *Added on 26 December 2026:* the first agent run of each model left the loading of the search model out of its duration, 7.9 s each, because the
    clock started after it ([what was wrong and what holds now](2026-12-26-model-traces/README.md)). Counted again with the whole request
    (`server_ms` beside `agent.elapsed_ms` in `runs-page.json`), the medians move by 0.1 s, to 12.9 s and 8.3 s. The slowest run of the old model is 25.8 s
    instead of 23.1 s, that of the new one 44.3 s instead of 44.2 s. The bound of 60 s holds as before.
- **The optional model order did not work in its one run.** With «Modell ordnet» on 4700.00 and 1368.00 the new model returned no complete
  reordering, and the page kept the fixed order and said so. Qwen3-4B ordered the same cards and moved one. One question says nothing about
  others, but whoever shows this step live must expect the fixed order.

### Memory

<!-- recount: r4 -->
| R4, stage | Swap before, MB | Most growth, MB | Least memory available, MB |
|---|---:|---:|---:|
| fresh import, then the agent | 0 | 0 | 7982 |
| Qwen3.5-9B, R1 | 0 | 0 | 4206 |
| Qwen3.5-9B, R2 | 0 | 0 | 7718 |
| Qwen3.5-9B, R3 | 0 | 0 | 7624 |
| Qwen3-4B, R1 | 0 | 481 | 4174 |
| Qwen3-4B, R2 | 473 | 0 | 11663 |
| Qwen3-4B, R3 | 473 | 0 | 11959 |
<!-- /recount -->

The API, the console and one browser were open in every stage. In R3 every journey opened a second browser while it ran. The plan names only one, so
this is a deviation, the same for both models. All swap growth belongs to Qwen3-4B, whose first stage grew by 481 MB. It ran after
the new model, so the order may be the cause, and the limit was not read for it. The fresh import took 85.5 s, gave the stored comparison key and read the sections with Qwen3-4B. The agent
run after it loaded the new model beside it.

## The sheet, and how blind it was

From the new model's answers in R1 the plan left 48 rows for group 1 and 75 for group 2. Left out were 8 without a citation, 10 confirmed by code and 12 judged before.
Group 1 holds what the source check released, group 2 every other statement. A fixed seed drew 36 and 9 rows for part 1.

- **What the sheet hid:** question, model, check result and group. It showed each statement with the full text of its cited passages.
- **What Erhan knew:** that all rows come from one of two local models, not which one. He knew the limits, the floor and the rules in words from the
  start file of this work. He judged before V1b was asked anything.
- **What had been public:** counts per route of earlier sheets have been in this repository and in #202. On 24 December he said that he had read
  nothing between 01:42 and 09:52. He was asked not to read them until his verdicts are in. Whether he had read any before is not recorded.
- **What was published before the verdicts:** the blank sheet and one file with the SHA-256 of runs, key and sheet. Runs, limits, key and counts
  followed after the verdicts, with the same hashes.

He judged by his strict line of 16 December, which stands at the top of the [blank sheet](2026-12-24-local-model-switch/blind-sheet.md). His
[verdicts](2026-12-24-local-model-switch/verdicts-erhan.json) are committed as he gave them. The
[filled sheet](2026-12-24-local-model-switch/blind-sheet-erhan.md) is made from them, reasons character for character.

## What stays on Qwen3-4B

- **The section reader of an import.** Its name is part of the comparison key, and Erhan's 37 approvals for the product page hold under that key.
  Another reader would mean a new comparison and new approvals. How well it finds reasons was measured
  [separately](2026-12-24-section-reader.md).
- **The LoRA experiment.** Its data, adapters and results belong to that base model ([ADR-034](../adr/034-change-extractor.md)).

So an installation needs both models. The setting `TARIFHUB_ANALYST_AGENT_MODEL` changes the agent, the model order and the comparison path.
`TARIFHUB_ANALYST_LOCAL_MODEL` changes the section reader as well, and with it the comparison key.

## What this does not show

- **One tariff change, one Mac, one greedy run per question.** Statements of one answer and of neighbouring positions are not independent.
- **One rater, who builds the system.**
- **Whether the new model writes better supported statements than the old one.** Every row was drawn from the new model's runs. 3 judged rows stand
  word for word, with the same citations, in answers of the old model too, which is no comparison.
- **A fixed state of the checks.** OpenAI lists no dated version of `gpt-6.3-astra` or `gpt-6-luna`. All calls are of 24 December 2026. A change of
  these models since the measurement of 16 December cannot be excluded.
- **Why rule 4 fails.** A hypothesis from the two examples: V1b passes a statement whose words all stand in the passage, although what they refer to
  is open or a part is left out. This was not tested.
- **Another way of writing.** Whether a model shows fewer insufficiently supported statements when it picks its evidence first was not measured
  ([#201](https://github.com/erhanuenlue/tarifhub/issues/201), not planned).

1 listed question was dropped before any model was asked. The questions that ran are in [questions.json](2026-12-24-local-model-switch/questions.json).

## Requests, cost, files

**Which model was asked.** [requests.json](2026-12-24-local-model-switch/requests.json) groups every request to Ollama, extracted after the runs from the
API's log. All 173 requests of the new model's runs went to `qwen3.5:9b-q4_K_M` with `think` false, a context of 16384 and at most 8192 output tokens (1 for
a token count), without any model setting in the environment. They cover the agent, the model order and the comparison path. All 135 of the old
model's went to Qwen3-4B, and so did all 10 requests of the section reader.

**Cost, calculated from the tokens at the recorded prices:** USD 4.85 for V1b and USD 3.00 for the source check in the counted runs. The rehearsals before
the freeze cost USD 0.13 more ([rehearsal-cost.json](2026-12-24-local-model-switch/rehearsal-cost.json)). Cached input is billed at other prices. The local models cost nothing.

| File | Holds |
|---|---|
| [freeze.json](2026-12-24-local-model-switch/freeze.json) | hashes of plan, questions, scripts, prompts, models and stores |
| [runs-comparison.json](2026-12-24-local-model-switch/runs-comparison.json), [runs-rule.json](2026-12-24-local-model-switch/runs-rule.json), [runs-page.json](2026-12-24-local-model-switch/runs-page.json), [memory.json](2026-12-24-local-model-switch/memory.json) | R1 to R4 of both models, without the passages' texts |
| [key.json](2026-12-24-local-model-switch/key.json), [hashes.json](2026-12-24-local-model-switch/hashes.json) | group and runs of each row; what was hashed before the verdicts |
| `raw/sheet.jsonl` in the same folder | every answer of V1b |

This command recounts every table and counted phrase of this page offline. It also makes the draw again and compares the hashes:

```bash
scripts/analyst python docs/evidence/2026-12-24-local-model-switch/recount.py
```

The measurement itself, in order. `measure.py run` and `second_passes.py run` call paid checks. `freeze.py check` ran before every counted run; it also
compares the product folders, so it refuses every later commit that touches one of them, such as this page's change to a README. `product-page.cjs` and
`open-page.cjs` are frozen and open `/change-analyst`, where the product page stood on that commit. Since 28 December 2026 it stands at `/change-analyst/alle-aenderungen`;
both open it there when the address they are given ends with that path and the sign `#`:

```bash
S=docs/evidence/2026-12-24-local-model-switch/scripts
scripts/analyst python $S/freeze.py check
caffeinate -i scripts/analyst python $S/measure.py run
scripts/analyst python $S/measure.py sheet
scripts/analyst python $S/verdicts.py check docs/evidence/2026-12-24-local-model-switch/verdicts-erhan.json
scripts/analyst python $S/second_passes.py run --limit 90
scripts/analyst python $S/evaluate.py numbers
```
