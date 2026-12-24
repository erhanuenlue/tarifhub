# Plan: the local route's model, measured again

Fixed on 24 December 2026 before the first counted run. `freeze.json` pins this file, the questions and every
script by SHA-256, the product code by its Git trees, and the models, prompts, stores and tools by digest or
version. From the freeze on nothing here changes. A deviation is a dated note on the evidence page.

## Decision and claim

Erhan decided on 24 December 2026 to switch the local route's agent, model order and comparison path from
`qwen3:4b-instruct-2507-q4_K_M` to `qwen3.5:9b-q4_K_M`, if the new model holds the four limits below. This
replaces «keep Qwen3-4B» of 15 December ([ADR-033](../../adr/033-local-models.md)). Everything that was measured
on the local route's model and is still claimed as today's state is measured again, with rules 4 and 5 of the
second check V1b on statements Erhan judges on one blind sheet (issue #202).

The section reader of an import keeps `qwen3:4b-instruct-2507-q4_K_M`: its name is part of the comparison key
the product page's approvals hold under. The LoRA experiment, V0 and V1b keep their models. Search uses no
language model.

## Two arms, one commit, one after the other

| | NEW | OLD |
|---|---|---|
| Model | `qwen3.5:9b-q4_K_M`, `think` false, at most 8192 output tokens | `qwen3:4b-instruct-2507-q4_K_M`, `think` not sent, at most 2048 output tokens |
| Set by | the default of this branch, no model setting in the environment | `TARIFHUB_ANALYST_AGENT_MODEL` alone |
| Both | `num_ctx` 16384, temperature 0, seed 0, the adapter's prompts and schema | |

V0 is the source check of `answer_gate`: `gpt-6-luna` and `gpt-6.3-astra` at low effort must both confirm. V1b is the
second check: `gpt-6.3-astra`, effort high, form b. The API runs with `TARIFHUB_ANALYST_SECOND_CHECK=baseline` in every
stage: V1b is asked nothing before Erhan has judged. No key of another provider is in the API's environment.

An arm is asked in the order R1, R2, R3. The order of all stages is: the answers of `origin/main`, R4, NEW, OLD.

## R1: the comparison path

`questions.json` lists 32 questions: one or two positions each, the editions of 1 January and 1 July 2026, on the
prepared comparison `c0df10eba550…`, with the body the comparison page posts. Every question passed the protection
check (`protect.py`) before any model was asked and has a stored brief of each position. 1 listed question was dropped.

One greedy run per question. Counted per arm: runs with a valid answer, statements, confirmed by code, released by
V0, contradicted by code, time, tokens. V0's share is a model's opinion.

- **Valid answer:** the run's outcome is `answer`. «insufficient_evidence» is one.
- **Technical failure:** no answer of the API, the outcomes `provider_error`, `timeout`, `refused`, `persistence_error` and
  `spending_stop`, or a judge of V0 that failed: a failed call, as `technical` in the pair B ticket's `smoke.py`
  recognises it, or a statement a reply left without a readable verdict. It is repeated once, after a minute, and
  both tries are kept. The last try is the run. If a judge fails again, the answer still counts for L1, but its
  statements are not eligible for the sheet and stay out of the counts of the checks.
- **Content failure:** an abstention, an invalid answer, a cut-off, the run's own deadline. It is a result.
- After a failed judge one minimal request to luna reads the HTTP status and `error.code`. A code that names an empty
  balance or a spend or usage limit stops every paid call; the try it ended does not count, and the run stays open.
  `rate_limit_exceeded`, `slow_down` and 5xx stop nothing.
- **Contradicted by code:** withheld by the code's own check of the answer against the brief for another reason than
  a missing citation.

The same holds in R2.

## R2: the rule of 13 December again

The six conditions of [the comparison of 13 December](../2026-12-13-local-model-comparison.md), on today's code: Q1
(4700.00), Q2 (4700.00 and 1368.00) and Q3 (4700.00, 1368.00 and 6107.35) greedy, Q3 with the seeds 1 to 5 at the vendor's
temperature (1.0 for NEW, 0.7 for OLD).

- By code: 2 (the code's own check withholds nothing, the steps are named, and in Q2 a claim that names both positions
  cites a passage of section 2.5), 4 (read on the answer a run ends with, Erhan's reading of 14 December; the
  passes off the schema stand beside it), 5 (every try) and 6 (the highest swap used in the arm's R2 is not above the
  value before it).
- By a session's reading, not Erhan's: 1 and 3, with that page's criterion, on a sheet that names each statement by a hash
  and hides the arm (`reading.py`). A statement false in a detail counts as false.

It decides nothing here and goes into ADR-033.

## R3: the agent on the product page

The six questions of [21 December](../2026-12-21-search-ways/README.md) through the console, three rounds, «Einfache Suche»
and «Agent», the order fixed, in the order that day's `register.py` gave the local route. Its metrics M1, M5, M6 and M7
are counted by its own `metrics.py` on today's approvals, and its hypotheses H1 to H3 are read per arm, H1 against the
arm's own first simple search. An agent run with a technical status closes no gap, is no renunciation and stays out of
M5 to M7. A journey that does not reach its last answer is repeated once.

Passages only the new agent finds (not the simple search, not the old agent) are counted by how many Erhan has already
rated on 21 December; no new rating is asked for. One run with «Modell ordnet» per arm on 4700.00 and 1368.00 shows that
the step works.

## R4: memory

Swap used, memory free and what Ollama has loaded, before, every 10 seconds during and after every stage, with API,
console and one Chromium of Playwright open. `ollama ps` after every run. Once, in a fresh store: an import, whose key must
be the stored one and whose reader is Qwen3-4B, then at once an agent run of the new model on 4700.00, so that both models
have been loaded.

A run is cold when `ollama ps` does not list the arm's model directly before it.

## Limits for the switch, from NEW alone, all four

| | Limit | Read from |
|---|---|---|
| L1 | At most one in ten of the questions of R1 ends without a valid answer | the last try of each question |
| L2 | Every run of the comparison path takes at most 300 s warm and 600 s cold, as the API reports it, source check included. The model's own share stands beside it | every try of R1 and R2 |
| L3 | Swap used grows by at most 500 MB over a stage, and `ollama ps` shows 100% GPU after every run | the highest reading of a stage minus the one directly before it, for R4, R1, R2 and R3 |
| L4 | The evidence answers of the six questions equal those of `origin/main` byte for byte apart from answer ID and creation time, and at most one of the 18 agent runs ends with a technical status | R3 against the API of `origin/main` on a copy of the same stores |

If one fails, the default stays Qwen3-4B, the sheet is built from OLD's runs, and everything below is read for that model.
Beside the limits: if the agent step of R3 has a median above 60 s, the page says that the live demo does not show the
local route.

## The sheet

Eligible is one statement of an answer's `claims` with at least one citation, in its shown wording, from R1 of the arm
that stays. Left out and counted apart: statements the code confirmed, because the product never asks V1b about them, and
statements Erhan has already judged (same words, same citations) on a sheet of [human-ratings.md](../human-ratings.md)
that the repository holds statement by statement (entries 9 to 16, 24 and 25). The same words with the same citations are
one row.

- **Group 1:** V0 releases it on the judges' word, in at least one of the row's places.
- **Group 2:** every other eligible statement, whatever withheld it, the attribution after V0 included.
- **Part 1**, 45 rows: 36 from group 1 and 9 from group 2. What one group lacks comes from the other.
- **Part 2**, 15 rows: from what is left of group 1, then of group 2. It is judged only if part 1 holds fewer than 20
  «belegt».
- One generator with the seed 20261224 draws from the rows sorted by words and citations, one with the seed 20261225
  orders the rows within each part.

If fewer statements exist, the sheet is shorter, and a rule that then has too few rows is «not readable».

Erhan judges by his strict line of 16 December: «belegt» only if every essential detail and its link stands in the cited
passages; «teilweise» also for a dropped hedge, values without their group, a goal stated as a result, «unter anderem»
before a complete list; «unbelegt» if the main point does not stand there. The sheet holds the statement and the cited
passages. It holds no question, model, check result, group or run.

## Readings

After the verdicts are committed V1b judges every judged row in three independent passes, with the wording, schema, model,
effort, timeout (600 s), workers (8) and retry rule of the frozen measurement of 16 December. Every attempt is logged.
A final technical error counts as withheld, and their number stands beside.

- **Rule 4:** the statements of group 1 he labels «teilweise»: V1b may release at most a quarter of them, in each of three
  passes. Below four such rows a single release decides, which the page then says. None: «not readable».
- **Rule 5:** the statements of both groups he labels «belegt», read from 20 on: V1b may withhold at most 5 % of them, in each
  of three passes. Group 1 alone stands beside it and is no rule. Fewer than 20: «not readable». The rows of earlier sheets
  are never added: they are another model's or were known before.
- **For a reader of the page**, group 1: how many not fully supported statements V0 alone shows, how many V0 with V1b
  shows, how many supported ones V1b costs, and every «unbelegt» that comes through. For V0, group 2: how many supported
  statements it withheld.

The arithmetic is the frozen code's (`judge_eval.sheet_rules`, `wilson`). A test shows that this code gives the recorded
figures of V1b on S2 and S3. These are supplementary readings of frozen rules on a new sheet, not a repetition of the
frozen test.

**Floor for the new model**, on the judged rows of group 1: if fewer than 40 % are «belegt» or more than 10 % «unbelegt»,
the default goes back to Qwen3-4B before landing. It is a floor against a bad surprise: on this sample it can miss a
smaller loss, and it compares no models.

**Two examples** each of a statement V1b released in at least two passes although it is not fully supported, and of one it
withheld in at least two passes although it is supported: the first two of group 1 by row number.

## Consequences, fixed by Erhan before the runs

V1b stays enforced on the local route whatever comes out. If a rule fails, the page and every place that names it say so
with the counts in the first sentence, and wording, threshold and model of the check stay. If a rule is not readable, it
stays a limit with its reason.

## Limits of this measurement

One tariff change, one Mac, one greedy run per question. Statements of one answer and of neighbouring positions are not
independent. One rater, who builds the system. OpenAI lists no dated version of `gpt-6.3-astra` or `gpt-6-luna`: the page
gives the days of the calls, and a change of the models since 16 December cannot be excluded. Development data only, no
protected case and no 2027 material.

## What runs, and where

Models `qwen3.5:9b-q4_K_M` (Ollama ID `56671c2ab938`) and `qwen3:4b-instruct-2507-q4_K_M` (`0edcdef34593`), Ollama 0.40.10,
transformers 5.25.1, pdftotext 26.02.0, index `analyst_index_v3` revision 1, comparison `c0df10eba550…`, prompts by hash in
`freeze.json`. A MacBook Pro with M1 Pro and 32 GB.

Before the freeze the path was rehearsed with `mistral:latest`, a model of neither arm: 2 questions of R1 and 2 runs of R2 with
real calls to V0, three journeys through the console and one import into a fresh store. No figure of it is used.

```bash
S=docs/evidence/2026-12-24-local-model-switch/scripts
caffeinate -i scripts/analyst python $S/measure.py mac
caffeinate -i scripts/analyst python $S/measure.py run
scripts/analyst python $S/measure.py sheet
```
