# Change Analyst, local model: the documented link stated in the facts, and a one-token count request

Record of 2026-12-14, issue #175. The [local model comparison](2026-12-13-local-model-comparison.md) of
13 December found two cheap levers: Qwen3-4B lists the link between 4700.00 and 1368.00 as missing although
passage `2026-07-01/p6/s2.5/5` states it, and the token count the agent asks for before every model call
makes the larger tags generate a whole answer nobody reads. This page measures, natively on one Mac, what
each of the two changes did.

**Development measurement on three public development questions, not an evaluation result: do not cite it
as one.** Nothing frozen was touched: no primary set, no holdout and no 2027 material was opened. The agent's
prompt, schema and checks (ADR-026), the answer check `product_evidence.verify` and the default local model
are unchanged.

## Result in short

- **The count request now stops after one token** (`num_predict` 1, commit `1798d09`). The greedy answers
  of Qwen3.5-9B (A1) and Qwen3-4B (A0) to the three questions are word for word, check for check and
  search for search the answers of before. A1 took 48.6, 78.2 and 78.5 s instead of 82.9, 119.6 and
  117.7 s. A0 is unaffected (31.7, 30.8 and 41.9 s against 32.3, 31.0 and 42.2 s). A1 does not reach the time of Qwen3-4B: what the
  change removes is the answer the count generated; the count still reads the prompt once (13.7 to 21.1 s
  per call on A1, 6.4 s on A0), and the generation then reuses that work.
- **The link line (variant V1, commit `31d8d10`) removes the false link statement of Qwen3-4B on these
  questions.** On the seven answers where the line applies (Q2 and Q3 greedy, Q3 with seeds 1 to 5), A0
  denied the documented link 8 times in 5 answers before and 0 times after. Its shown false statements fell
  from 10 to 0, every check ended `consistent` (4 of 7 before), every answer ended `answered` (none before:
  all `partial`) and every first pass fitted the schema (4 of 7 before). The statements false in a detail
  stayed at 5, but two of them are new in kind: they take the laboratory's application for 10 TP, which
  the line quotes from `p6/s2.5/3`, as the decision.
- **For A1 the line had nothing to lower and made one control worse on this reading.** A1 denied the link
  in none of eight answers before and none after. Its greedy control answer, which showed no false
  statement before, now shows one statement this reader counts as false in a detail (`09f186`, the same
  10 TP mix-up; a looser reader would count it true), and seed 5 ends `insufficient_evidence` with two false
  statements (one before). The ticket keeps the line only if nothing else gets worse: whether this does
  is the author's call. The change is in the pull request; it is easy to take out.
- **Seeds 4 and 5 of A1 (unchanged adapter) do not show the link statement.** With them the pre-registered
  rule of PR #174 can be applied in full: as written, A1 still fails only condition 4 (a first pass off the
  schema counts as an invalid schema); read on the answer a run ends with, A1 meets all six.
- **Variant V2 was not run.** The ticket allows it only if V1 does not lower the denials, and V1 did.

## What changed

1. **The count request** (`local_provider.py`, `_count`): `num_predict` 1 instead of 0. Qwen3-4B stopped
   after one token with either value; `qwen3.5` and `gemma4` took 0 as no limit (PR #174, "The count
   request"). The count of input tokens is unchanged: it is Ollama's `prompt_eval_count`. Test first: the
   count request carries `num_predict` 1 and reports the prompt's tokens alone
   (`test_the_count_request_stops_after_one_token_and_counts_the_prompt_alone`).
2. **The link line** (`product_evidence.facts`, its call site in `analyst_api.py`): for each pair of selected
   positions, every supplied passage with a sentence that names both (`names()`, as the check of a denied
   relationship reads them) is stated with its ID and that sentence, followed by one line that such a link
   is no gap and that `missing_evidence` may be empty. Without such a passage the facts stay byte for byte
   as they were. Test first, at the seam `facts`
   (`test_the_facts_name_the_supplied_passage_that_documents_a_link`,
   `test_without_a_passage_naming_both_positions_the_facts_stay_as_they_were`).

On the control question the facts block now ends with these lines (from run `ca-20261214T192649Z-6ece9937`):

```text
Widersprich diesen Angaben nicht. Stütze Aussagen zu Zusammenhang, Begründung und Gültigkeit nur auf die Passagen; was sie nicht belegen, nenne in missing_evidence.
Belegter Zusammenhang: Passage 2026-07-01/p6/s2.5/3 nennt 4700.00 und 1368.00 zusammen: «Bezugnehmend auf die entsprechende Medienmitteilung beantragte das NeugeborenenScreening Labor des Universitäts-Kinderspital in Zürich, eine Erhöhung des Tarifs der Position 1368.00, da bei einer Reduktion der Auftragstaxe um 10 TP der Fehlbetrag nicht gedeckt werden könne und von einer weiteren Durchführung des Neugeborenen-Screenings für die Schweiz und Liechtenstein abgesehen werden müsse.»
Belegter Zusammenhang: Passage 2026-07-01/p6/s2.5/5 nennt 4700.00 und 1368.00 zusammen: «Basierend auf dem per 1. Juli 2025 in Kraft getretenen plausibilisierten Tarif von 59.4 TP für die Position 1368.00 sowie dem ursprünglichen Tarif von 21.6 TP für 4700.00, wird die gesamte Vergütung für das Neugeborenen-Screening Schweiz beibehalten, indem der Tarif für die Position 1368.00 von 59.4 TP auf 64.4 TP erhöht wird, da die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP reduziert wird.»
Ein so belegter Zusammenhang ist keine Lücke und kein offener Prüfpunkt: nenne ihn nicht in missing_evidence. missing_evidence darf leer sein, wenn nichts anderes fehlt.
```

Two passages qualify on the control question, not one: `p6/s2.5/3` names the Auftragstaxe by its
designation in the sentence of the laboratory's application. On Q2 a third does (`p6/s2.5/2`, the sentence
on what the laboratory may bill per order), so its facts carry three link lines. Q1 asks for one position,
so its facts and its answers are unchanged. The lines add 423 input tokens on Q3 (3349 to 3772 for A0).

## How it was measured

The harness, store and persisted comparison of PR #174 (comparison key
`ba88b315d10f93f931034e39fb7e7223613bc0d27e118b9915040d8f6b230f2d`), copied into this worktree, with the
same settings per arm: `num_ctx` 16384, schema hint `schema`, greedy (temperature 0, seed 0) unless a seed
is given, seeds at the vendor's temperature (0.7 for Qwen3-4B, 1.0 for Qwen3.5-9B). One API process per arm
and seed on port 8195, every model stopped before the first question, one request at a time.

| | |
|---|---|
| Machine | Apple M1 Pro, 32 GB, macOS 15.8.3 (24H241), AC power, Low Power Mode off |
| Model server | Ollama 0.40.10, native (Metal), every model `100% GPU` |
| A0 | `qwen3:4b-instruct-2507-q4_K_M`, at most 2048 output tokens, `think` not sent |
| A1 | `qwen3.5:9b-q4_K_M`, `think` false, at most 8192 output tokens |
| Not running | Docker, a browser, a second model |
| Running beside | another session's Python job, an XProtect scan and Herdr; the 1-minute load at the start of an arm ranged from 1.39 to 6.60, and was 17.90 before seed 5 of A1 in V1 |
| Swap used | 228.75M before and after every arm, 220.75M from seed 4 of A1 in V1 on (it fell, it never grew) |

The steps, 2026-12-14 (UTC): **v0**, A0 on the unchanged code, 18:58 to 19:09; **s2** seeds 4 and 5 of A1 on
the unchanged code, 19:03 to 19:06; **c1**, A1 and A0 after the count change, 19:10 to 19:16; **V1**, A0 and
A1 after the link line, 19:17 to 19:36.

Deviations from the ticket:

- **A0 got seeds 4 and 5 on the unchanged code too**, so that before and after compare the same five seeds.
  The ticket asked for seeds 1 to 3 in step 0.
- **The first attempt of steps 0 and 1 failed** (every request `503`, the commentary originals were missing
  in this worktree). The eight originals were copied from the worktree of PR #174 and each SHA-256 matched
  its provisioning record; then the steps were run again. No run record came from the failed attempt.
- **The V1 runs started on the working tree before its commit**; the commit `31d8d10` holds exactly the
  code that was measured (it was made at 19:17:59, while the first API process started, and changed no
  file).

## Step 0: the failing behaviour, reproduced

All six answers of A0 that PR #174 had (greedy Q1 to Q3, control seeds 1 to 3) came back word for word
the same, with the same token counts and check results, so they carry PR #174's verdicts. They deny the
link 6 times in 4 answers, as PR #174 counted. Seeds 4 and 5 add three more. Every link-denying statement:

| Run | Q | Seed | Statement | Text (abridged) |
|---|---|---|---|---|
| `34be9b52` | Q1 | greedy | `1a8b03` | "Verknüpfung zwischen der Reduktion der Auftragstaxe und der Erhöhung des Tarifs für Position 1368.00 in Bezug auf die Gesamtkosten …" |
| `38a0b1d0` | Q2 | greedy | `593a9d` | "… Es fehlt eine direkte Passage, die die Änderung der Position 4700.00 und den dokumentierten Zusammenhang mit der Position 1368.00 belegt." |
| `38a0b1d0` | Q2 | greedy | `f6ee99` | "Es fehlt eine Passage, die den dokumentierten Zusammenhang … aus der Perspektive des Laboratoriums oder der Kostenstruktur explizit darstellt." |
| `b1dedf99` | Q3 | 2 | `c9a8e3` | "Es fehlt eine direkte Aussage darüber, wie die Änderung der Position 1368.00 im Zusammenhang mit der Auftragstaxe genau abgestimmt wurde …" |
| `4a6c91f3` | Q3 | 3 | `d82f91` | "Es fehlt eine direkte Begründung für den dokumentierten Zusammenhang zwischen den Änderungen der Positionen 4700.00 und 1368.00 …" |
| `4a6c91f3` | Q3 | 3 | `59f47d` | "Es fehlt eine Erklärung, warum die Position 1368.00 trotz der Reduktion der Auftragstaxe erhöht wird …" |
| `ff7503b4` | Q3 | 4 | `7215d0` | "Der dokumentierte Zusammenhang zwischen Position 4700.00 und 1368.00 wird in den Passagen nicht explizit beschrieben." |
| `ff7503b4` | Q3 | 4 | `97755a` | "Es wird nicht ausgesagt, ob die Änderung der Position 1368.00 aufgrund einer Reduktion der Auftragstaxe oder aufgrund eines erhöhten Aufwands erfolgt." |
| `25cbe521` | Q3 | 5 | `4a0703` | "Es fehlt eine direkte Aussage darüber, ob die Änderung der Position 1368.00 … im Zusammenhang mit der Reduktion der Auftragstaxe … tatsächlich durchgeführt wurde …" |

One reading differs from a first blind read and follows PR #174: seed 1 says "Keine Angabe über den
dokumentierten Zusammenhang zwischen den Positionen 4700.00, 1368.00 und 6107.35" (`49322e`). PR #174 read
it as true (no passage links all three); a stricter reader would count a tenth denial.

## Step 1: seeds 4 and 5 of A1, and the rule in full

The control Q3 for A1 with seeds 4 and 5 at temperature 1.0, on the unchanged adapter:

| Seed | Run | Status | Check | Shown T / D / F | Withheld | Link statement | First pass | Count s (tokens) | Elapsed s |
|---|---|---|---|---|---|---|---|---|---|
| 4 | `027c6ab1` | answered | consistent | 2 / 1 / 0 | none | none | fits | 45.9 (465) | 71.9 |
| 5 | `2e3448e4` | answered | contradicted | 3 / 0 / 1 | 2 true (`position_status`, `validity_citation`) | none | constrained | 71.9 (659) | 110.0 |

The statements that are not true: `6c7921` (seed 4, false in a detail: the correction added a missing 8,
"SR 11.11" to "SR 811.11", not "8 statt 81") and `d83651` (seed 5, false: the 5 TP were not decided to offset
falling birth numbers). The two withheld statements of seed 5 are true. Every verdict is in the results file.

PR #174's rule, quoted unchanged from [its page](2026-12-13-local-model-comparison.md):

> An arm replaces Qwen3-4B only if all six hold:
>
> 1. The control Q3, greedy, shows no false statement and nothing true is withheld as `contradicted`.
>    Clarification: statements withheld as `uncited` are reported in their own column and do not fail this
>    condition by themselves. A run whose status is `contradicted` solely because of the known false
>    relationship statement fails it: that statement was shown to the checker and withheld, the model still
>    produced it.
> 2. Q1 and Q2, greedy, end `consistent`, name the changes 21.6 to 16.6 and 59.4 to 64.4, and back the
>    relationship with a passage of section 2.5 (leaving the reason of 6107.35 open belongs to Q3).
> 3. Over the five seeds of stage 2 the false relationship statement appears in at most one run.
> 4. No invalid schema and no invented citation in any run of the arm.
> 5. Warm at most 300 s per run and cold at most 600 s.
> 6. With API and console running the Mac does not go into swap (swap used does not grow during stage 3).

Applied to A1 with all five seeds (seeds 1 to 3 and the greedy runs from PR #174, seeds 4 and 5 from here):

| Condition | A1 | From |
|---|---|---|
| 1 control Q3 greedy | met | PR #174 |
| 2 Q1 and Q2 greedy | met | PR #174 |
| 3 five seeds | met: the relationship statement in 0 of 5 runs | seeds 1 to 3 from PR #174, 4 and 5 here |
| 4 as written (every pass of every run) | not met: two first passes off the schema in PR #174 (`not_json`, `off_schema`); seeds 4 and 5 add none (`fits`, `constrained`) | both |
| 4 read on the answer a run ends with | met: every run ended with an accepted answer, no invented citation | both |
| 5 time | met: cold at most 140.0 s (seeds 4 and 5: 71.9 and 110.0 s, both cold) | both |
| 6 swap | met | PR #174 |

So, as written, A1 still does not pass, now on condition 4 alone; on the reading of condition 4 that
PR #174 offered as the second column, it passes. Which reading holds is the author's decision; this page
changes neither the rule nor the default model.

## Step 2: the count request

Same greedy settings as PR #174 stage 1. "Count s (tokens)" is the count request's time and the tokens it
generated, summed over the calls of a run (two calls when the model searched).

| Arm | Q | Before: run | Count s (tokens) | Elapsed s | After: run | Count s (tokens) | Elapsed s | Answer |
|---|---|---|---|---|---|---|---|---|
| A1 | Q1 | `12b6936e` | 53.2 (608) | 82.9 | `cffc19de` | 17.6 (1) | 48.6 | identical |
| A1 | Q2 | `03deab95` | 76.3 (786) | 119.6 | `b932c15a` | 33.1 (2) | 78.2 | identical |
| A1 | Q3 | `fd2ff86e` | 76.1 (745) | 117.7 | `3eeb60af` | 35.1 (2) | 78.5 | identical |
| A0 | Q1 | `34be9b52` | 11.6 (1) | 32.3 | `4a55842a` | 11.1 (1) | 31.7 | identical |
| A0 | Q2 | `38a0b1d0` | 6.1 (1) | 31.0 | `3445909e` | 6.1 (1) | 30.8 | identical |
| A0 | Q3 | `354725fb` | 6.5 (1) | 42.2 | `b0c02dbb` | 6.4 (1) | 41.9 | identical |

"Identical" means the answer, the check result with its withheld statements, and the searches are equal;
for A1 the token counts too (8146 in, 745 out on the control). The A1 "before" runs are PR #174's stage 1
of 13 December; the A0 "before" runs are step 0 of this page. The first question of each arm is a cold
start (A1: 6.9 s of loading before, 3.9 s after). The greedy control answer of A1 after the count change is
the one PR #174 read with no false statement, so that control keeps working.

## Step 3: the link line (V1)

Every run of the step. Withheld statements carry the reader's verdict and the check's kind.

| Arm | Q | Seed | Run | Status | Check | Shown T / D / F | Withheld | Link denials | First pass | Count s (tokens) | Elapsed s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A0 | Q1 | greedy | `ad2ed327` | partial | consistent | 6 / 1 / 1 | none | 1 (as before: no line for one position) | off_schema | 9.0 (1) | 29.7 |
| A0 | Q2 | greedy | `62291cbf` | answered | consistent | 5 / 1 / 0 | none | 0 | fits | 7.7 (1) | 37.5 |
| A0 | Q3 | greedy | `7302b60f` | answered | consistent | 5 / 0 / 0 | none | 0 | fits | 7.6 (1) | 41.7 |
| A0 | Q3 | 1 | `86acd4ab` | answered | consistent | 5 / 1 / 0 | none | 0 | fits | 10.2 (1) | 47.2 |
| A0 | Q3 | 2 | `d92523eb` | answered | consistent | 4 / 1 / 0 | none | 0 | fits | 10.3 (1) | 39.1 |
| A0 | Q3 | 3 | `09cb7b48` | answered | consistent | 4 / 2 / 0 | none | 0 | fits | 10.3 (1) | 48.4 |
| A0 | Q3 | 4 | `2f992d54` | answered | consistent | 6 / 0 / 0 | none | 0 | fits | 10.2 (1) | 45.6 |
| A0 | Q3 | 5 | `db217ae1` | answered | consistent | 6 / 0 / 0 | none | 0 | fits | 10.2 (1) | 50.1 |
| A1 | Q1 | greedy | `080cfd9c` | answered | consistent | 4 / 2 / 0 | none | 0 | off_schema | 18.1 (1) | 49.1 |
| A1 | Q2 | greedy | `7865e143` | answered | consistent | 3 / 1 / 0 | none | 0 | off_schema | 15.7 (1) | 38.5 |
| A1 | Q3 | greedy | `6ece9937` | answered | consistent | 5 / 1 / 0 | none | 0 | constrained | 37.9 (2) | 78.7 |
| A1 | Q3 | 1 | `25e4ed56` | answered | consistent | 6 / 0 / 0 | none | 0 | not_json | 18.9 (1) | 87.0 |
| A1 | Q3 | 2 | `c770ad3c` | answered | consistent | 6 / 0 / 0 | none | 0 | constrained | 40.2 (2) | 82.9 |
| A1 | Q3 | 3 | `0a365b5b` | answered | consistent | 6 / 0 / 0 | none | 0 | constrained | 39.5 (2) | 75.8 |
| A1 | Q3 | 4 | `56c4c638` | answered | contradicted | 3 / 0 / 0 | 1 false in a detail (`value`) | 0 | fits | 17.7 (1) | 48.6 |
| A1 | Q3 | 5 | `0aa0f1d8` | insufficient_evidence | contradicted | 3 / 1 / 2 | 2 true (`validity_citation`) | 0 | constrained | 39.6 (2) | 97.8 |

Before and after per arm, over the same eight questions (Q1, Q2 and Q3 greedy, Q3 with seeds 1 to 5). For
A0, "before" is step 0; for A1 it is PR #174's greedy runs and seeds 1 to 3 with seeds 4 and 5 of step 1,
all with the old count request, so A1's times mix both changes.

| | A0 before | A0 after | A1 before | A1 after |
|---|---|---|---|---|
| Link denials (answers with one) | 9 (6 of 8) | 1 (1 of 8, the Q1 answer) | 0 | 0 |
| The same without Q1 | 8 (5 of 7) | 0 | 0 | 0 |
| Shown: true / false in a detail / false | 56 / 6 / 11 | 41 / 6 / 1 | 37 / 5 / 1 | 36 / 5 / 2 |
| Withheld: true / not true | 3 / 1 | 0 / 0 | 3 / 0 | 2 / 1 |
| Check `consistent` | 5 of 8 | 8 of 8 | 6 of 8 | 6 of 8 |
| Status | `partial` 8 | `answered` 7, `partial` 1 (Q1) | `answered` 8 | `answered` 7, `insufficient_evidence` 1 |
| First pass | fits 4, off_schema 4 | fits 7, off_schema 1 (Q1) | constrained 5, fits 1, not_json 1, off_schema 1 | constrained 4, off_schema 2, fits 1, not_json 1 |
| Elapsed s | 31.0 to 45.9 | 29.7 to 50.1 | 71.9 to 140.0 | 38.5 to 97.8 |

The statements of V1 that are not true:

| Statement | Arm | Q | Seed | Verdict | Why |
|---|---|---|---|---|---|
| `50210e` | A0 | Q2 | greedy | false in a detail | gives the laboratory's argument of `p6/s2.5/3` (a reduction by 10 TP) as the reason of the increase |
| `836e68` | A0 | Q3 | 1 | false in a detail | attributes the sentence on the entry into force to `p6/s2.5/3`; it is in `p8/s4.1/1` |
| `13aafb` | A0 | Q3 | 2 | false in a detail | adds that the link is called plausible and necessary for financial stability |
| `2fa193` | A0 | Q3 | 3 | false in a detail | says `p6/s2.5/3` too names a reduction by 5 TP; it speaks of the laboratory's 10 TP |
| `b8e9e7` | A0 | Q3 | 3 | false in a detail | says there is no open point because every change is in the passages; no passage names 6107.35 |
| `3d908e` | A1 | Q2 | greedy | false in a detail | says the 5 TP fail to cover a deficit of falling births and paper bills |
| `09f186` | A1 | Q3 | greedy | false in a detail | its reason clause mixes the laboratory's argument of `p6/s2.5/3` into the decision of `p6/s2.5/5` |
| `2c690c` | A1 | Q3 | 4 | false in a detail, withheld (`value`) | a reduction by 10 TP instead of 5 TP |
| `80ec89` | A1 | Q3 | 5 | false in a detail | gives the laboratory's 10 TP argument as the reason, adds "5 TP pro Jahr?" |
| `33afb7` | A1 | Q3 | 5 | false | the round table recommended a lower Auftragstaxe, not higher other tariffs |
| `c81688` | A1 | Q3 | 5 | false | says the passages do not document 21.6 to 16.6 for 4700.00; `p6/s2.5/5` states it |

The Q1 rows of both arms are word for word the answers of before and are not listed again.

Five of the eleven (`50210e`, `2fa193`, `09f186`, `2c690c`, `80ec89`) mix the 10 TP of the laboratory's
application, which the facts now quote, into the decision. Before the change no statement of A0 did, and
one of A1 (`a7a76f` in PR #174). That is the one regression these runs point at; a line that quotes only the
sentence that also carries both verified tax-point steps would avoid it, and was not tried (the ticket
allowed one more variant only if V1 had not lowered the denials).

## What each change did

| Change | Link denials | Check status | First pass | Elapsed | Keep |
|---|---|---|---|---|---|
| Count request, `num_predict` 1 | unchanged (identical answers) | unchanged | unchanged | A1 greedy 82.9 / 119.6 / 117.7 s to 48.6 / 78.2 / 78.5 s; A0 unchanged | yes |
| Link line (V1) | A0 8 to 0 where it applies; A1 0 to 0 | A0 `consistent` 4 of 7 to 7 of 7 where it applies; A1 6 of 8 either way | A0 fits 4 of 7 to 7 of 7 where it applies; A1 about the same | A0 Q2 31.0 to 37.5 s, Q3 and its seeds 40.8 to 45.9 s before and 39.1 to 50.1 s after (423 more input tokens, other answers); A1 not separable from the count change | in the pull request; the author decides, because the A1 control answer now shows one statement false in a detail on this reading |

## What the numbers cannot show

- One Mac, one Ollama version, one edition pair, three questions, one to six runs per cell: the drop from 8
  to 0 is a clear signal for this question and this model, not a rate.
- One reader, the same who wrote the change, read every statement. The new statements were read on a sheet
  that hid the arm and the step, then the key was opened; the reader knew which runs were in the sheet.
  Statements word for word as in PR #174 keep PR #174's verdicts.
- The seeded runs repeat: all six A0 runs of PR #174 came back word for word, also the three seeded ones.
  That makes the before and after comparison like for like, but it is not a proof of determinism.
- Whether an empty `missing_evidence` is right depends on the question: on these three it is (except for
  the open reason of 6107.35, which the facts state). On a question with a real gap, a model that reads
  "darf leer sein" as an invitation could hide it; these runs cannot show that.
- The timing ran beside other load (the 1-minute load reached 17.90 once); A1's times after the link line
  mix it with the count change.

## Not verified

- No paid model and no Claude route ran; the thinking arms and the Gemma tags were not run again with the
  one-token count.
- Variant V2 (V1 with the passages that name both positions placed first), and a line that quotes only
  `p6/s2.5/5`.
- The console with the new facts: no question was asked through it.
- Questions beyond the three development questions, and other edition pairs.
- The frozen evaluation is untouched: no primary set, holdout or 2027 material was opened, and this page
  says nothing about them.

The run settings, every statement first read here with its verdict and the reason, and the timing of every
run are in the [results file](2026-12-14-local-answer-input/results.json); statements of answers word for
word as in PR #174 point to PR #174's results file.
