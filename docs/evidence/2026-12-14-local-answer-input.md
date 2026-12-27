# Change Analyst, local model: the documented link stated in the facts, and a one-token count request

Record of 2026-12-14, issue #175. The [local model comparison](2026-12-13-local-model-comparison.md) of
13 December found two cheap levers: Qwen3-4B lists the link between 4700.00 and 1368.00 as missing although
passage `2026-07-01/p6/s2.5/5` states it, and the token count the agent asks for before every model call
makes the larger tags generate a whole answer nobody reads. This page measures, natively on one Mac, what
each of the two changes did.

Later the same day, after Erhan's decisions (keep the link line; read condition 4 of PR #174's rule on the
answer a run ends with), four follow-up steps ran on the same branch: a narrower variant V2 of the line
(measured, then reverted), a check on questions the line was not built on, the Claude route (six runs,
USD 4.31), and the lessons at the end of this page.

In the evening, after Erhan's next decisions (fix, do not document as limits), a third round: the Claude
route asks at effort high and never ends with an empty answer (issue #179, step C2), the line quotes only
whole sentences (step B2), the merged source check of PR #177 read every new answer, and Erhan's blind
sample of twelve verdicts is recorded as the human reference, with its consequence for how statements are
judged.

**Development measurement on three public development questions and four regression questions, not an
evaluation result: do not cite it as one.** Nothing frozen was touched: no primary set, no holdout and no 2027 material was opened. The agent's
prompt, schema and answer checks (ADR-026), the answer check `product_evidence.verify` and the default local
model are unchanged; one check of the product books in `evidence_agent.py` now lets the effort differ
(step C2).

## Result in short

- **The count request now stops after one token** (`num_predict` 1, commit `1798d09`). The greedy answers
  of Qwen3.5-9B (A1) and Qwen3-4B (A0) to the three questions are word for word, check for check and
  search for search the answers of before. A1 took 48.6, 78.2 and 78.5 s instead of 82.9, 119.6 and
  117.7 s. A0 is unaffected (31.7, 30.8 and 41.9 s against 32.3, 31.0 and 42.2 s). A1 does not reach the
  time of Qwen3-4B: what the change removes is the answer the count generated; the count still reads the
  prompt once (13.7 to 21.1 s per call on A1, 6.4 s on A0), and the generation then reuses that work.
- **The link line (variant V1, commit `31d8d10`) removes the false link statement of Qwen3-4B on the
  development questions.** On the seven answers where the line applies (Q2 and Q3 greedy, Q3 with seeds 1
  to 5), A0 denied the documented link 8 times in 5 answers before and 0 times after. Its shown false
  statements fell from 10 to 0, every check ended `consistent` (4 of 7 before), every answer ended
  `answered` (none before: all `partial`) and every first pass fitted the schema (4 of 7 before). The
  statements false in a detail stayed at 5, but two of them are new in kind: they take the laboratory's
  application for 10 TP, which the line quotes from `p6/s2.5/3`, as the decision. For A1 the line had
  nothing to lower (no denial before or after); its greedy control now shows one statement false in a
  detail (`09f186`). Erhan decided to keep the line.
- **On four questions the line was not built on, it removed the link denials too, and added errors of
  its own** (step B, Qwen3-4B greedy, the line off and on in the same code). Where the line fired (N1, N2,
  N4), link denials fell from 3 to 0 and shown false statements from 4 to 1, but statements false in a
  detail rose from 2 to 6, and N4 went from an answer with no wrong statement to one with four. Every new
  statement that is not true is listed in step B. On N3 the line did not fire and the answer is word for
  word the same.
- **Variant V2 was measured and reverted** (step A). V2 quoted only a sentence that prints the verified
  steps of both positions (`p6/s2.5/5`). On the same 13 runs it left 3 of the 10 TP mix-ups (5 with V1),
  because the laboratory's passage is still supplied, added new false statements (shown false 4 against
  2) and made two A1 answers invalid (citations outside the supplied passages; none with V1). The line
  stays V1 (commit `b034231` reverts `53d05f4`).
- **On the Claude route (`claude-opus-5-5`) the line changed nothing visible** (step C: Q3, N1 and N2,
  line off and on, one run each, USD 4.31 in all). Every one of the 52 statements shown or withheld was
  true with and without the line, and no answer listed the documented link as missing. Three of the six
  runs gave no answer at all: Opus thought until the 32,000-token output allowance ran out (Q3 both times,
  N1 without the line).
- **Fixed in step C2: the Claude route now asks at effort `high`, and no run ends with an empty answer**
  (issue #179). If thinking still uses up the output, the run asks once more at `low`, then ends with a
  stated notice. Q3 and N1, line off and on, three runs each: 12 of 12 answered at the first attempt, 18 to
  33 s and USD 0.06 to 0.13 a run (USD 1.26 in all, against USD 4.31 for six runs in step C), 151 of 152
  statements true in content; the one statement false in a detail was withheld by the code checks.
- **Fixed in step B2: the line quotes only whole sentences.** No footnote list, no table piece, and the
  split no longer cuts at "Nr." or "bzw.". On N3 and N4 the line no longer fires, so the four new errors
  of step B on N4 are gone. Where it fires (N1, N2, Q2, Q3; Qwen3-4B greedy), link denials fell from 5 to 0
  and shown statements went from 24 true / 5 false in a detail / 7 false to 16 / 3 / 0.
- **After the source check of PR #177, no statement that is not true is shown as confirmed.** It withheld
  12 of the 13 false statements of the 24 new answers; 13 statements that are not true remain, all listed
  as unconfirmed beside their passages (USD 1.06, run after the fact with `main`'s module).
- **Erhan's blind sample: 6 of 12 verdicts agree exactly, and the session judge is too lenient**: in four
  cases it accepted a statement whose cited passage did not cover all of it. From step B2 on, content and
  citation are judged apart (on C2, 12 of 142 true statements shown cite incompletely), and the sheet shows
  the document title.
- **Condition 4 of PR #174's rule is read on the answer a run ends with** (Erhan's decision, reasons in
  step 1). On that reading A1 meets all six conditions with the old count. This page changes neither the
  rule nor the default model.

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
| Not running | the container runtime, a browser, a second model |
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
PR #174 offered as the second column, it passes.

**Erhan's decision (14 December): condition 4 is read on the answer a run ends with.** The reasons:

- The adapter checks the first pass before anyone sees it. When it is not JSON or not of the schema, the
  adapter asks once more with the schema enforced as Ollama's `format` (`local_provider.py`). The first
  pass reaches neither the answer check nor the user; its only cost is time, and time has its own
  condition (5).
- What a user gets is the answer a run ends with, and on that answer the condition keeps its purpose: an
  answer that is not of the schema, or that cites a passage that was not supplied, still fails it. Such a
  run ends `invalid_answer` and shows nothing.
- Read this way, the condition still separates: the two A1 runs of variant V2 that ended `invalid_answer`
  (step A) would fail it. A1 with the kept line (V1) ended every run with an accepted answer.

This page changes neither the rule nor the default model: replacing the default is Erhan's `lm default`
line.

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
one of A1 (`a7a76f` in PR #174). That is the one regression these runs point at. Step A tried a line that quotes only the sentence
that also carries both verified tax-point steps (V2): it did not avoid it.

## Step A: variant V2, measured and reverted

V2 (commit `53d05f4`) kept V1's wording and quoted a sentence only if it also prints both values of a
verified tax-point step of each position (as the brief has them). On the control question that leaves the
sentence of `p6/s2.5/5` and drops the laboratory's application (`p6/s2.5/3`); on Q2 it also drops
`p6/s2.5/2`. Test first (`test_only_a_sentence_with_the_verified_steps_of_both_positions_is_a_documented_link`,
red, then green). The same 13 runs as V1 were repeated (A0: Q2 and Q3 greedy, Q3 with seeds 1 to 5 at
0.7; A1: Q3 greedy and seeds 1 to 5 at 1.0), from 20:07 to 20:23 UTC, and read blind like the others.

| Arm | Q | Seed | Run | Status | Check | Shown T / D / F | Withheld | Link denials | First pass | Elapsed s |
|---|---|---|---|---|---|---|---|---|---|---|
| A0 | Q2 | greedy | `3f7e96b4` | answered | consistent | 5 / 0 / 0 | none | 0 | fits | 33.2 |
| A0 | Q3 | greedy | `0e4bf37c` | answered | consistent | 5 / 0 / 0 | none | 0 | fits | 31.2 |
| A0 | Q3 | 1 | `91251610` | partial | contradicted | 2 / 1 / 2 | 1 true (`validity_date`) | 1 (`c21c81`, borderline) | off_schema | 40.6 |
| A0 | Q3 | 2 | `232ce2ae` | answered | consistent | 3 / 2 / 0 | none | 0 | fits | 31.1 |
| A0 | Q3 | 3 | `c9022712` | answered | consistent | 5 / 0 / 0 | none | 0 | fits | 35.6 |
| A0 | Q3 | 4 | `cb06f03e` | answered | consistent | 5 / 1 / 0 | none | 0 | fits | 41.3 |
| A0 | Q3 | 5 | `fd1d321a` | partial | contradicted | 1 / 2 / 1 | 2 true (`validity_date`, `change`) | 0 | off_schema | 46.7 |
| A1 | Q3 | greedy | `6d0b39ca` | answered | consistent | 5 / 1 / 1 | none | 0 | constrained | 91.9 |
| A1 | Q3 | 1 | `1262aab0` | invalid answer (`citations_outside_supplied`) | not checked | none shown | | | not_json | 88.1 |
| A1 | Q3 | 2 | `fdab8c04` | invalid answer (`citations_outside_supplied`) | not checked | none shown | | | constrained | 83.5 |
| A1 | Q3 | 3 | `5c5cbb38` | answered | consistent | 6 / 0 / 0 | none | 0 | constrained | 78.9 |
| A1 | Q3 | 4 | `43efb537` | answered | consistent | 5 / 0 / 0 | none | 0 | fits | 49.6 |
| A1 | Q3 | 5 | `a7cc7b9e` | answered | contradicted | 6 / 0 / 0 | 1 true (`uncited`) | 0 | constrained | 79.2 |

A1 seed 1 cited `p6/s2.5/1`, which was not supplied; seed 2 cited the question itself (`"frage"`). In 21
earlier A1 runs (PR #174 and this page) no answer ended invalid.

| Same 13 runs | V1 (kept) | V2 |
|---|---|---|
| 10 TP mix-ups | 5 (`50210e`, `2fa193`, `09f186`, `2c690c`, `80ec89`) | 3 (`a8a1d3`, `c954fa`, `130e39`) |
| Shown: true / false in a detail / false | 64 / 7 / 2 | 48 / 7 / 4 |
| Link denials | 0 | 1 (`c21c81`, a borderline variant) |
| A0 check `consistent` | 7 of 7 | 5 of 7 |
| A0 first pass fits | 7 of 7 | 5 of 7 |
| A1 answers shown | 6 of 6 | 4 of 6 (two invalid) |

The statements of V2 that are not true and are not 10 TP mix-ups: `a077ac` (false: gives the
newborn-screening reason as the reason of the Auftragstaxe cut), `82d06e` (false: says the MedBG correction
does not concern 6107.35), `c21c81` (false, borderline link statement: lists the documented reason as
missing), `834528`, `3e9325`, `b1ae94`, `f61740`, `d4bae9` (false in a detail). Each is in the results file
with its reason.

Why V2 did not help: the 10 TP do not come from the line alone. The laboratory's passage `p6/s2.5/3` is
still among the supplied passages, and the model reads it there; removing its quote from the facts
lowered the mix-ups but did not end them, and the changed prompt gave other answers with other errors.
Erhan's rule for this step keeps V2 only if it removes the mix-ups without any new false statement; it
does neither, so V2 was reverted (`b034231`) and V1 stays.

## Step B: four questions the line was not built on

Q1 to Q3 were used to build the line, so they cannot show whether it generalises. Five new development
questions were written from the public commentaries of the two imported editions (the store holds no
other edition pair, so all ask from 2026-01-01 to 2026-07-01) and committed, with their time, before the
first run on them ([questions.json](2026-12-14-local-answer-input/questions.json), commit `3c5d49f`, written
20:26:02 UTC). The frozen Z4 primary set, holdout and 2027 material were not opened. Qwen3-4B ran each
greedy twice, with the line off and on, in otherwise the same code (a scratch wrapper replaces
`_documented_links` by a function that returns nothing; the run records show the facts each run got).
The first call of the script (20:26 UTC) passed its arguments in the wrong order and ran no model; the
rerun is what is reported.

N5 (1583.00 and 1583.01, a change of 1 January 2026, so unchanged inside the window) was refused by the
service before any model call (HTTP 422: an agent run takes only positions the comparison changed). Four
questions remain.

| Q | Positions | Line | Run | Status | Check | Shown T / D / F | Withheld | Link denials | Elapsed s |
|---|---|---|---|---|---|---|---|---|---|
| N1 | 4700.00, 4707.10 | off | `172e1f01` | partial | contradicted | 4 / 0 / 3 | 1 true (`value`) | 1 (`5bca3a`) | 28.2 |
| N1 | | on | `6d954c17` | answered | contradicted | 0 / 2 / 0 | 3 true (`value`) | 0 | 39.5 |
| N2 | 1779.00, 1777.00 | off | `891b10a7` | partial | consistent | 9 / 2 / 1 | none | 2 (`81c4bf`, `d75af8` borderline) | 33.4 |
| N2 | | on | `6525800b` | answered | consistent | 4 / 1 / 0 | none | 0 | 34.0 |
| N3 | 1006.00, 1749.00 | off | `e06ad962` | partial | consistent | 7 / 1 / 3 | none | 1 | 42.8 |
| N3 | | on (did not fire) | `520c1ea9` | partial | consistent | 7 / 1 / 3 | none | 1 | 42.8 |
| N4 | 1245.00, 1718.10 | off | `ba15c588` | partial | consistent | 11 / 0 / 0 | none | 0 | 32.9 |
| N4 | | on | `1e7d3c68` | partial | contradicted | 6 / 3 / 1 | 1 true (`mention`) | 0 | 48.1 |

What the line quoted: on N1 the sentence of `p4/s2.4/3` (the cumulation of 4707.10 follows the cut of the
Auftragstaxe) with a footnote list of 40 position numbers that the passage text carries after it; on N2
the sentence of `p3/s2.1/2` (1779.00 may not be cumulated with 1777.00); on N4 a piece of the table of
`p5/s2.4/1`, cut at "inkl.", not a sentence. On N3 the sentence split cuts the same table at "Nr." and
"bzw.", so no piece names both positions and the line did not fire.

Summed over the three questions where the line fired (N1, N2, N4):

| | Line off | Line on |
|---|---|---|
| Link denials | 3 | 0 |
| Shown: true / false in a detail / false | 24 / 2 / 4 | 10 / 6 / 1 |
| True statements withheld by the check | 1 | 4 |
| Check `consistent` | 2 of 3 | 1 of 3 |

Every statement shown with the line on that is not true (all new: with the line on, the answers differ):

| Statement | Q | Verdict | Why |
|---|---|---|---|
| `a1d951` | N1 | false in a detail | says the adjustment aims at a cut of CHF 10; that was the round table's recommendation, the decided cut is 5 TP |
| `081712` | N1 | false in a detail | the date is right, but the cited `p4/s2.4/3` states no entry into force |
| `995659` | N2 | false in a detail | says the tax points of 1779.00 were raised to 73.3; the position is new |
| `29396b` | N4 | false in a detail | ties the cut of 1245.00 to the waiver of fees for service; `p5/s2.4/2` gives scale effects and automation for the ten positions |
| `7e62f5` | N4 | false in a detail | the same for 1718.10 |
| `4c8cc3` | N4 | false in a detail | says the adjustment is reached by a cut of CHF 10; the decided cut is CHF 5 |
| `42da59` | N4 | false | lists as open whether other positions are cut too; `p5/s2.4/1` lists the ten positions |

With the line off, the same questions showed `c2d2a3`, `05123a`, `5bca3a` and `81c4bf` (false: a
documented change or link listed as missing), `aecd32` and `d75af8` (false in a detail). N1 with the line
on shows only two statements because the check withheld three true ones: they state the cumulation's "18
auf 13 Taxpunkte" for 4707.10, whose own tax points did not change (a `value` check that also fires with
the line off).

Reading: on new questions the line does what it was built for (the documented link is no longer listed as
missing), but the answers it changes are not better on the whole: more statements false in a detail, one
clean answer (N4) made worse, and quotes that are not always sentences. One greedy run per cell cannot
separate the line's effect from the change any prompt edit makes to a greedy answer. Erhan's decision to
keep the line stands; these results are for him to weigh.

The quotes that are not sentences are fixed in step B2 below.

## Step C: the Claude route

`claude-opus-5-5` through the Claude route, the control question Q3 and the regression questions N1 and N2,
the line off and on, one run each, one ledger for all six. The key came from Erhan's shell; `.env` was not
read. Erhan started the script himself.

- First attempt (20:32 to 20:33 UTC, after step B had ended, so no overlap on the API port): all six runs
  were refused with `admission_budget` within 0.4 s, nothing sent, nothing spent. The product's budget
  guard admits a run only when its worst case fits the limit: three calls at the input cap, 3 x 1.4784 =
  USD 4.4352, more than the limit of USD 3 that was set. These refused records are kept apart and not
  counted.
- Second attempt (20:36 to 21:03 UTC) with the limit raised to USD 25 by Erhan: six runs, twelve calls.

| Q | Line | Run | Outcome | Check | Shown T / D / F | Withheld | Link denials | Output tokens (thinking) of the last call | Cost USD | Elapsed s |
|---|---|---|---|---|---|---|---|---|---|---|
| Q3 | off | `3e434121` | no answer (`stop_max_tokens`) | not checked | | | | 32,000 (29,492) | 0.800864 | 295.4 |
| Q3 | on | `d7efa5e8` | no answer (`stop_max_tokens`) | not checked | | | | 32,000 (32,000) | 0.765560 | 290.5 |
| N1 | off | `d78262c9` | no answer (`stop_max_tokens`) | not checked | | | | 32,000 (30,315) | 0.842832 | 294.8 |
| N1 | on | `64ab5c75` | answered | contradicted | 10 / 0 / 0 | 2 true (`value`, `uncited`) | 0 | 31,309 (29,119) | 0.846776 | 306.5 |
| N2 | off | `7cc06707` | answered | contradicted | 21 / 0 / 0 | 2 true (`uncited`) | 0 | 19,433 (16,767) | 0.569952 | 198.4 |
| N2 | on | `769ce9ce` | answered | contradicted | 15 / 0 / 0 | 2 true (`uncited`) | 0 | 18,206 (15,777) | 0.485188 | 164.2 |

**Actual cost: USD 4.311172** (the sum of the twelve settlements in the ledger, priced from the usage
each response reported; no call went above its reservation). That is above the USD 3 first set for the
step; Erhan raised the limit before the second attempt.

What it shows:

- Opus does not make the error the line was built for: with the line off, its one answer to a two-position
  question (N2) does not list the documented link as missing, and says precisely what is and is not in the
  passages (`f853d9`). With the line on, its answers stay as they were in kind: every statement true.
- Each run makes two calls: one search, then the answer. In three of six runs the answer call spent the
  whole output allowance thinking and returned no answer (`incomplete_generation`), on Q3 with and
  without the line. That is a property of the Claude route with these settings, not of the line; it
  costs about USD 0.80 a time and shows the user nothing.
- The checks ended `contradicted` only because of withheld true statements: facts of the brief stated
  without a citation (`uncited`, as the facts block asks), and once the cumulation's "18 auf 13 Taxpunkte"
  for 4707.10 (`value`, the same check as in step B).
- One run per cell, so a difference between off and on is no effect: the N1 pair differs in whether an
  answer came at all.

The empty answers are fixed in step C2 below.

## Human reference: Erhan's blind sample

Erhan read twelve statements of steps 0 to 3 blind, on a sheet without arm, step or the author's verdict,
and wrote his verdicts down before he opened the key. His sheet and his comparison are committed unchanged:
[sample-sheet-reviewed.md](2026-12-14-local-answer-input/sample-sheet-reviewed.md) and
[sample-comparison.md](2026-12-14-local-answer-input/sample-comparison.md).

- **6 of 12 verdicts agree exactly.** In two (`13d359`, `22a45a`) both readings find an error and weigh it
  differently (he: false; the key: false in a detail).
- **In four the key accepted as true a statement whose cited passage does not cover all of it** (`27b0c4`,
  `3c7987`, `7da718`, `93f842`): the attribution needs the paragraph before, the date or the official
  gazette reference is only on the title page, or "in allen Passagen" says more than the passages do.
- Counted only on whether a statement passes as true without reservation, **8 of 12** agree.

**Finding: the session judge (the author of the change, reading blind) is too lenient.** It judged a
statement true when the whole document backs it, and did not ask whether the passages it cites do. From
step B2 on, as Erhan proposed, every statement gets two verdicts: **content** (true, false in a detail,
false, against the whole document) and **citation** (complete, or incomplete when a part needs a passage it
does not cite or the title page). The sheet now shows the document title above every passage, so a fact
from the title page is visible as such. The verdicts of steps 0 to C are left as they were; they are content
verdicts in the new sense, and the four cases above show what they miss.

## Step C2: the Claude route asks at effort high (#179)

Step C left three of six Claude runs without an answer. Issue
[#179](https://github.com/erhanuenlue/tarifhub/issues/179) records the cause from the run records: the
Claude route asked at effort `max`, and the answer call spent 29,492 to 32,000 of its 32,000 output tokens
thinking, so the structured answer was cut (`incomplete_generation`, `stop_max_tokens`).

What the documentation of `claude-opus-5-5` says (Anthropic, model migration guide, checked 14 December):
thinking cannot be switched off and takes no `budget_tokens` (both return 400); effort is the only control
of its depth (`low` to `max`, default `medium`, `max` uncapped); thinking counts toward `max_tokens`, a hard
limit the model is not told about; at least `high` is recommended for work that needs judgement.

The fix (commit `ac4939b`, test first):

- The Claude route asks at effort `high` instead of `max`; `max_tokens` stays 32,000.
- If the answer is still lost to thinking (`incomplete_generation` with `stop_max_tokens`), the run asks once
  more at effort `low`, as its own case in the product books, so the worst case of each attempt is reserved
  and admitted before it is sent.
- If that is lost too, the run ends with a stated outcome and a notice ("Keine Antwort: Claude hat das
  Ausgabelimit von 32'000 Tokens in 2 Versuchen (Effort high, dann low) mit Nachdenken ausgeschöpft ..."),
  never with an empty answer. Each attempt is listed with its effort, outcome and cost, and every call is
  billed.
- One check of the product books in `evidence_agent.py` had to change: the books took exactly the Phase 2
  settings but for the model, and now take them but for the model and the effort (the effort sets no
  ceiling; max_tokens, input margin and budget are still checked). The research books, the agent's prompt,
  schema and answer checks are unchanged.

Red first: the three new API tests failed on the old code, and the third reproduced Q3's empty answer at
effort `max` with a stub that thinks until the limit (`incomplete_generation`, answer `None`); the product
books test failed with the old message. Green: 256 tests of the books, API, agent and generation modules;
the whole commentary suite, 2307 tests, 0 failures.

The rerun, as Erhan asked: Q3 and N1, the line off and on, three runs each, twelve runs, one ledger
(`claude-books-179`, limit USD 25, confirmed in the ledger's first line). Erhan started it with the key
from his shell; `.env` was not read.

| Q | Line | Run | Status | Code check | Shown T / D / F | Withheld by the code checks | Output tokens (thinking) of the last call | Cost USD | Elapsed s |
|---|---|---|---|---|---|---|---|---|---|
| Q3 | off | `23cf38f5` | partial | consistent | 13 / 0 / 0 | none | 2,653 (438) | 0.112236 | 27.1 |
| Q3 | off | `23265f8b` | partial | consistent | 19 / 0 / 0 | none | 3,165 (165) | 0.122116 | 28.7 |
| Q3 | off | `540180fd` | partial | consistent | 15 / 0 / 0 | none | 2,653 (231) | 0.114804 | 26.7 |
| Q3 | on | `5ade536e` | answered | contradicted | 11 / 0 / 0 | 1 true (`validity_citation`) | 2,728 (152) | 0.120072 | 25.3 |
| Q3 | on | `69e626fc` | partial | contradicted | 11 / 0 / 0 | 1 true (`validity_citation`) | 2,612 (237) | 0.115880 | 24.3 |
| Q3 | on | `cd257779` | answered | consistent | 15 / 0 / 0 | none | 2,929 (222) | 0.124908 | 27.2 |
| N1 | off | `38466c38` | answered | contradicted | 13 / 0 / 0 | 1 true (`value`) | 3,305 (1,203) | 0.128448 | 32.7 |
| N1 | off | `eb92e782` | answered | contradicted | 12 / 0 / 0 | 1 true (`value`) | 2,231 (185) | 0.106196 | 22.7 |
| N1 | off | `2d447870` | answered | contradicted | 10 / 0 / 0 | 1 true, 1 false in a detail (`value`) | 1,880 (0) | 0.103664 | 21.5 |
| N1 | on | `1750b665` | answered | contradicted | 7 / 0 / 0 | 2 true (`uncited`, `value`) | 2,119 (453) | 0.063920 | 18.1 |
| N1 | on | `2f03d4f7` | answered | contradicted | 6 / 0 / 0 | 1 true (`value`) | 2,173 (651) | 0.065000 | 19.4 |
| N1 | on | `ed7ca00d` | answered | contradicted | 10 / 0 / 0 | 1 true (`value`) | 3,148 (1,297) | 0.084500 | 25.8 |

**Actual cost: USD 1.261744** (21 calls, the sum of the settlements in the ledger; the most expensive call
cost USD 0.098). Step C cost USD 4.31 for six runs, three of them without an answer.

What it shows:

- **Every one of the twelve runs ended with an answer**, at the first attempt at effort `high`; no run
  needed the second attempt at `low`, so no notice was shown. The answer call used 1,880 to 3,305 output
  tokens, 0 to 1,297 of them thinking, against 32,000 before. A run took 18 to 33 s instead of about 300 s,
  and cost USD 0.06 to 0.13 instead of about USD 0.80.
- **The answers are true.** Of 152 statements, 151 are true in content; one (`15bc33`, N1 without the line)
  says the cut of the cumulation from 18 to 13 TP "corresponds" to the cut of the Auftragstaxe by 5 TP,
  an inference the document does not make, and the code checks withheld it (`value`). No answer listed the
  documented link as missing, with or without the line.
- **Citations are less complete than content.** 12 of the 142 true statements shown cite passages that do
  not cover them in full; 9 of those 12 take the commentary's title or date from the title page, which no
  passage carries.
- Statuses `partial` (Q3 without the line, and once with it) come from statements of `missing_evidence`
  (for example that the passages carry no in-force sentence for section 2.4); `contradicted` comes only from
  true statements the code checks withheld, as in step C.
- At the time of these runs the console showed the outcome and its detail, not the notice or the list of
  attempts; section "The console" below adds both.

## Step B2: the line quotes whole sentences

Step B found that the line quoted pieces that are not sentences: on N1 the sentence of `p4/s2.4/3` with the
list of 40 position numbers the passage text carries after it (a footnote of section 2.3), on N4 a piece of
the table of `p5/s2.4/1`, and the sentence split cut at "Nr." and "bzw.". The fix (commit `bbf78b9`, test
first, in `product_evidence.py`; `verify` is unchanged):

- the split does not end a sentence after a common abbreviation (Nr., bzw., Abs., Art., Pos., z.B. and
  others) or after a one- or two-digit ordinal;
- a link is quoted only from a whole sentence: it starts with a capital or a quotation mark, ends with
  `.`, `!` or `?`, contains no table row (a position number followed by a percentage), and is not mostly
  position numbers or numbers.

Red first with the N1 and N4 cases (the N1 quote carried the footnote list; the N4 table was quoted; an
invented sentence with "Nr." was not quoted), then green: 42 tests of `product_evidence`. Replayed over the
facts of every recorded run, the quotes of Q1 to Q3 and N2 are unchanged, N1 keeps the sentence and drops
the list, and N3 and N4 get no line (no whole sentence names both positions).

The rerun, as Erhan asked: N1 to N4 and Q2, Q3, Qwen3-4B greedy, the line off and on in the same code.
The source check of PR #177 then read every answer (next section); the last four columns give its result.

| Q | Line | Run | Status | Code check | Shown T / D / F | of the true: citation incomplete | Source check: confirmed T / D / F | unconfirmed T / D / F | withheld T / D / F |
|---|---|---|---|---|---|---|---|---|---|
| N1 | off | `b55f2e7c` | partial | contradicted | 4 / 0 / 3 | 0 | 4 / 0 / 0 | 0 / 0 / 1 | 0 / 0 / 2 |
| N1 | on | `28e600f1` | answered | contradicted | 3 / 0 / 0 | 2 | 0 / 0 / 0 | 3 / 0 / 0 | 0 / 0 / 0 |
| N2 | off | `e50eeac2` | partial | consistent | 8 / 2 / 2 | 0 | 3 / 0 / 0 | 5 / 2 / 0 | 0 / 0 / 2 |
| N2 | on | `94f103f8` | answered | consistent | 4 / 1 / 0 | 3 | 2 / 0 / 0 | 2 / 1 / 0 | 0 / 0 / 0 |
| N3 | off | `0bef0eb7` | partial | consistent | 6 / 2 / 3 | 1 | 4 / 0 / 0 | 2 / 2 / 0 | 0 / 0 / 3 |
| N3 | on (did not fire) | `2b6b0e68` | partial | consistent | 6 / 2 / 3 | 1 | 4 / 0 / 0 | 2 / 2 / 0 | 0 / 0 / 3 |
| N4 | off | `0ebe73c4` | partial | consistent | 11 / 0 / 0 | 1 | 6 / 0 / 0 | 5 / 0 / 0 | 0 / 0 / 0 |
| N4 | on (did not fire) | `a65faf80` | partial | consistent | 11 / 0 / 0 | 1 | 6 / 0 / 0 | 5 / 0 / 0 | 0 / 0 / 0 |
| Q2 | off | `d77ec85b` | partial | contradicted | 4 / 1 / 2 | 1 | 1 / 0 / 0 | 3 / 1 / 0 | 0 / 0 / 2 |
| Q2 | on | `8719d8f6` | answered | consistent | 5 / 1 / 0 | 2 | 3 / 0 / 0 | 2 / 1 / 0 | 0 / 0 / 0 |
| Q3 | off | `91b20c05` | partial | consistent | 8 / 2 / 0 | 2 | 3 / 0 / 0 | 5 / 2 / 0 | 0 / 0 / 0 |
| Q3 | on | `bf911214` | answered | consistent | 4 / 1 / 0 | 1 | 2 / 0 / 0 | 2 / 1 / 0 | 0 / 0 / 0 |

On N3 and N4 the answers with the line on are word for word those with it off, so the new errors of step B
on N4 are gone. Summed over the four questions where the line fired (N1, N2, Q2, Q3):

| | Line off | Line on |
|---|---|---|
| Link denials shown | 5 (`4e9a47`, `98c1a7`, `a85393`, `090918` false; `1ccef9` false in a detail) | 0 |
| Shown before the source check: true / false in a detail / false | 24 / 5 / 7 | 16 / 3 / 0 |
| Of the true: citation incomplete | 3 | 8 |
| Answers `answered` | 0 of 4 | 4 of 4 |

The line still carries the laboratory's 10 TP into one answer (`485933`, Q2) and the date question of
`93f842` stays (`91a354`, Q3: "in allen Passagen" again). A greedy run per cell, so the totals are signals.

## The source check of PR #177 on every answer

PR #177 (merged to `main` as `0f1c84d`, not in this branch) adds a source check after
`product_evidence.verify`: two judges (`gpt-6-luna` and `gpt-6.3-astra`, policy strict) read each
statement the code checks left standing against its passages. A statement a passage contradicts is
withheld; one the judges do not both confirm is listed as unconfirmed and not shown as established. It ran
here after the fact, with `main`'s module unchanged, over the 24 answers of B2 and C2 (Erhan's key; USD
1.057779 for 241 statements).

After the code checks and the source check together, of 255 statements:

| Content verdict | Shown as confirmed | Listed as unconfirmed | Withheld by the source check | Withheld by the code checks |
|---|---|---|---|---|
| true | 124 | 89 | 3 | 13 |
| false in a detail | 0 | 12 | 0 | 1 |
| false | 0 | 1 | 12 | 0 |

- **No false statement and no statement false in a detail is shown as confirmed.** The source check
  withheld 12 of the 13 false statements (all from Qwen3-4B, 9 with the line off), among them four of the
  five link denials.
- **13 statements that are not true remain, all listed as unconfirmed** (by run in `results.json`):
  `dc11c1` (false: N1 without the line, the 4707.10 change listed as undocumented); the details `1c57ef` and
  `485933` (the CHF 10 or 10 TP taken as the decision), `1ccef9` (a link said to be indirect), `4e60ed` and
  `f1a9be` (the handbook said to be updated regularly; the document says it must be), `5a119f` and `887ba4` (tax points given as
  CHF), `9f8371` (a new position said to be raised), `b14052` (the decision tied to the media release),
  `2c77fa` (the change of 6107.35 said to be undocumented, though `p8/s4.1/1` describes it), and `5e8ee0`, `91a354` (all passages said to
  state the date). Most are wrong in what the cited passage does not say, which a reader of the
  unconfirmed list sees beside the passages.
- **The source check is strict at a cost**: 89 true statements are only unconfirmed, and it withheld three
  true ones, all of them statements of what the passages lack (`c71b86`, `a2c7ff`, `2c7719`).
- The check ran beside the product, not in it: this branch is cut from PR #174's branch, which does not
  have PR #177.

## Independent review (Codex)

The change to the product books check counts as evaluation logic, so the PR got the one read-only Codex
review AGENTS.md (Review) allows, run through the `codex-reviewer` agent in a fresh clone of the head
commit (no git-ignored material, the tracked agent memories hidden).

| | Review | Recheck of the correction |
|---|---|---|
| Model, effort (as Codex reported them) | `gpt-6.3-astra`, `ultra`, read-only sandbox, codex-cli 0.177.1 | the same |
| Head commit | `d11beae` | `a5f43e2` |
| Scope | `git diff ee49d8a d11beae` (the PR against its base), limited to `analyst_api.py`, `evidence_agent.py`, `product_evidence.py` and their three test files | `git diff d11beae a5f43e2`, `analyst_api.py` and `product_evidence.py` (test code is not reviewed again) |
| Criteria | (a) the relaxed books check still refuses every deviation that matters for the cost cap; (b) the retry at `low` is reserved and settled as its own case and no run ends with an empty answer shown as an answer; (c) the whole-sentence quoting cannot drop, alter or reorder a verified passage or anything `verify` reads | items 1 to 3 below closed, (b) and (c) not broken |
| Result | no P1; three P2, below; (a) holds | items 1 to 3 closed, no new defect |

The three P2 findings and what changed (commit `a5f43e2`, one correction round, each test red on
`d11beae` and green after):

1. **A schema-valid answer with no statement passed as an answer.** If the retry at `low` (or the first
   attempt) returned `{"status": "answered", "claims": [], "missing_evidence": []}`, the run ended as an
   answer with nothing in it. On the Claude route such an answer now ends `invalid_answer` /
   `empty_answer` with a notice; the attempts, calls, cost and books entries stay as they were
   (`test_a_valid_answer_without_any_statement_is_no_answer_on_the_claude_route`, first attempt and
   retry).
2. **A bullet did not end a sentence.** For 6500.50 and 6500.51 the line quoted, from the public passage
   `p8/s4.1/1`, the sentence on 1653.00 together with the one that names both. A bullet now ends the
   sentence before it (`test_a_bullet_ends_the_sentence_before_it`).
3. **A piece cut inside a quoted title passed as a whole sentence.** In `p3/s2.2/1` the split cuts the
   quoted title of the reference document at "Patientenproben.", and the rest (with a closing » and no
   opening «) was quoted as a link between 1012.00 and 1013.00. A piece with unbalanced quotation marks is
   no longer a whole sentence (`test_a_piece_cut_inside_a_quoted_title_is_no_whole_sentence`).

Checked on the recorded data: of the 24 passages in the saved requests of this page's runs, only these
two and two passages without a position pair (`p5/s2.4/2`, `p7/s2.5/1`, now split at their bullets) give
other sentences; every link line of Q1 to Q3 and N1 to N4 is unchanged, so the measured runs stand. The
whole commentary suite: 2311 tests, 0 failures.

## The console: attempts, notice and one mark per statement

The branch now holds `main`'s source check (PR #177, merged in without conflict), so the API runs it on
every answer. The console shows what the API returns:

- On the Claude route, each attempt: effort, how it ended and its cost.
- A run without an answer shows the API's notice in place of the answer: the answer was lost to thinking
  at both efforts, or it said nothing.
- Every statement of the answer gets one mark, outside the AI surface:
  - "bestätigt": the source check ran and every judge confirms it.
  - "zurückgehalten": a code check or the source check holds it back. The evidence contradicts it, its
    citations do not carry it, or the brief cannot check it.
  - "nicht bestätigt": the source check found no confirmation.
  - "nicht von der Quellenprüfung gelesen": the source check did not run.
- Below the marks, the console says in plain words what each mark it used means.

The five pictures below are MOCK runs, not model output. They are hand-written in
`apps/tarifguard/tests/fixtures/analyst-claude-cases.json` and served by the console's mock API. The console
labels each one "Mock-Antwort (Testdaten, nicht erzeugt)". The offline test
`apps/tarifguard/e2e/claude-route.spec.ts` walks the real journey for each of them: page, import,
comparison, row 4700.00, BFF and agent panel.

| MOCK case | Screenshot |
| --- | --- |
| Answered at effort high | [mock-claude-answered.png](2026-12-14-local-answer-input/console/mock-claude-answered.png) |
| Answered at effort low, after high was lost to thinking | [mock-claude-low-retry.png](2026-12-14-local-answer-input/console/mock-claude-low-retry.png) |
| Lost at both efforts: the notice | [mock-claude-notice.png](2026-12-14-local-answer-input/console/mock-claude-notice.png) |
| An answer that says nothing: the notice | [mock-claude-empty.png](2026-12-14-local-answer-input/console/mock-claude-empty.png) |
| Withheld, unconfirmed and confirmed statements | [mock-claude-marks.png](2026-12-14-local-answer-input/console/mock-claude-marks.png) |

### LIVE: two real questions on the Claude route

`apps/tarifguard/e2e-live/claude-route.live.spec.ts` asked about 4700.00 twice through the console. It is a
paid run and starts only with `ANALYST_E2E_CLAUDE=1`. Setup:

- the native start of `docs/agents/change-analyst.md`: step 2, then the July 2026 import on the page, with
  the local model reading the sections;
- the API with `TARIFHUB_ANALYST_PROVIDER=claude`, `TARIFHUB_ANALYST_LIMIT_USD=25` and a fresh ledger;
- the source check on `auto`, which ran luna and astra.

Each run is recorded as the console received it, without passage texts, in
[live-claude-4700.json](2026-12-14-local-answer-input/console/live-claude-4700.json).

| LIVE run | Attempts | Status | Statements | Marks | Agent cost | Source check |
| --- | --- | --- | --- | --- | --- | --- |
| `ca-20261214T232005Z-4275a8a6` (before the legend fix) | 1, effort high, answer | partial | 11 claims, 5 gaps | 8 bestätigt, 7 nicht bestätigt, 1 zurückgehalten | USD 0.119972 | USD 0.065587, 8.0 s |
| `ca-20261214T232220Z-a8be2e43` | 1, effort high, answer | answered | 10 claims, 4 gaps | 6 bestätigt, 8 nicht bestätigt | USD 0.116540 | USD 0.065206, 6.8 s |

- **The ledger:** 4 reservations and 4 settlements, one per generation call (two calls per run, the second
  after the model's own search). It booked USD 0.236512. The judges are paid apart from this ledger: USD
  0.130793. Neither run needed the attempt at effort `low` or a notice.
- **A defect, found and fixed between the runs.** In run 1 a gap statement was withheld because the brief
  cannot check it (kind `uncheckable`). The legend still explained «zurückgehalten» as a contradiction,
  against the headline beside it. The legend now names the three reasons for withholding: the evidence
  contradicts it, its citations do not carry it, or the brief cannot check it. Test first, in
  `tests/unit/agent-claude-route.test.tsx`. Run 2 withheld nothing, so its picture shows no
  «zurückgehalten»; the MOCK picture of the marks shows the new wording.
- **What the strict source check leaves unconfirmed.** It needs every judge to confirm. In run 2 luna did
  not confirm Aussage 1, the cut of 4700.00 from 21.6 TP to 16.6 TP (luna 0.82, astra 1.00). The verified
  brief states that change. So the console lists a statement as «nicht bestätigt» that the brief carries.
  The meaning shown beside the mark says exactly that much: not shown as established, not called false.

- **The import log:** the API logged e5's warning "521 > 512" during the import. It is the splitter counting
  a whole section before it splits it; no stored passage is near the limit (at most 254 of 512 tokens).
  Read-only evidence and a proposal in #180. Retrieval is unchanged here.
  Added on 22 December 2026: counting a whole section no longer logs this warning, and the count is the same. The import now logs one line for each stored passage over the limit; today that is footnote 1 of July 2026 (653 tokens, a passage of its own since #187), which is embedded in parts, with nothing cut off.

| LIVE screenshot | Run |
| --- | --- |
| [live-claude-4700.png](2026-12-14-local-answer-input/console/live-claude-4700.png), [with the tool calls](2026-12-14-local-answer-input/console/live-claude-4700-tools.png) | run 2 |
| [live-claude-4700-run1-before-fix.png](2026-12-14-local-answer-input/console/live-claude-4700-run1-before-fix.png), [with the tool calls](2026-12-14-local-answer-input/console/live-claude-4700-run1-before-fix-tools.png) | run 1, the legend before the fix |

## What each change did

| Change | Link denials | Check status | First pass | Elapsed | Keep |
|---|---|---|---|---|---|
| Count request, `num_predict` 1 | unchanged (identical answers) | unchanged | unchanged | A1 greedy 82.9 / 119.6 / 117.7 s to 48.6 / 78.2 / 78.5 s; A0 unchanged | yes |
| Link line (V1) | A0 8 to 0 where it applies; A1 0 to 0; on the regression questions 3 to 0 | A0 `consistent` 4 of 7 to 7 of 7 where it applies; A1 6 of 8 either way | A0 fits 4 of 7 to 7 of 7 where it applies; A1 about the same | A0 Q2 31.0 to 37.5 s, Q3 and its seeds 40.8 to 45.9 s before and 39.1 to 50.1 s after (423 more input tokens, other answers); A1 not separable from the count change | yes (Erhan's decision); on the regression questions statements false in a detail rose from 2 to 6 |
| Link line, whole sentences only (B2) | 5 to 0 where it fires (N1, N2, Q2, Q3); N3, N4 no line | `answered` 0 of 4 to 4 of 4 where it fires | not measured apart | about the same | yes |
| Claude route at effort `high`, one retry at `low`, a stated outcome (C2) | none either way | 12 of 12 answered (3 of 6 without an answer at `max`) | | about 300 s to 18 to 33 s a run; USD 0.80 to 0.06 to 0.13 | yes |
| Link line V2 (only sentences with both verified steps) | 0 to 1 (borderline) against V1 | A0 `consistent` 7 of 7 to 5 of 7 against V1; two A1 answers invalid | A0 fits 7 of 7 to 5 of 7 | A0 31.1 to 46.7 s, A1 49.6 to 91.9 s | no: reverted |

## Lessons

- **The error came from the input, not from the size of the model.** The facts told the model to list in
  `missing_evidence` whatever the passages do not back, and nothing told it that a link one passage states
  is no gap. Qwen3-4B followed that and reported the documented link as missing in 6 of 8 answers. One
  added line that names the passage and says an empty `missing_evidence` is fine brought it to 0 of 7, with
  the same 4B model. The larger Qwen3.5-9B did not make this error, nor did Opus on the Claude route, but
  both cost more per answer (about twice the time, or about USD 0.50 to 0.85 a run); the line costs about
  400 input tokens. *Note of 27 December 2026: that the input was the cause is an interpretation. On
  24 December 2026 Qwen3-4B denied the link again on the question about 4700.00 alone, which the added line
  does not reach, and Qwen3.5-9B did not, one answer each
  ([session reading](2026-12-24-local-model-switch/session-reading.json), field `denies`).*
- **A fix brings its own errors, so it is measured before it is kept.** The line quotes whole sentences,
  and one quoted sentence (the laboratory's application) carried its 10 TP into answers. Narrowing the
  line (V2) did not remove that, because the same passage is still supplied, and it made other answers
  worse. A change is kept only if nothing else gets worse, and that needs the same runs before and after.
- **Built on development questions, checked on separate ones.** The line was built and measured on Q1 to
  Q3. It was then checked on four questions it was not built on, written down and committed before their
  first run, with the line switched off and on in otherwise the same code. There it removed the link
  denials too (3 to 0), but added statements false in a detail (2 to 6): the separate check found what the
  development questions could not show.
- **A blind reader is not yet a strict reader.** Hiding the arm and the step kept the session judge from
  favouring the change, but not from accepting a statement because the whole document backs it. Erhan's
  sample found four such cases in twelve. Judging the content and the citation apart, with the title page
  visible, makes that second question explicit: on the Claude answers, content was right 151 times in 152
  and the citation incomplete 12 times in 142.
- **A bounded effort beat a bigger allowance.** The empty Claude answers were not a model limit but a
  setting: effort `max` let thinking take all 32,000 tokens. At `high` the same questions took a few
  hundred to 1,300 thinking tokens and every answer arrived, at a sixth of the cost.
- **Limits.** One Mac, one Ollama version, one edition pair, one to six runs per cell, greedy runs that
  change with any prompt edit. One reader, the author of the change, judged every statement, with the run
  and the step hidden while reading, until Erhan's blind sample checks part of the verdicts. This is a
  development measurement, not an evaluation result; the frozen evaluation was not touched.

## What the numbers cannot show

- One Mac, one Ollama version, one edition pair, three development and four regression questions, one to
  six runs per cell: the drop from 8 to 0 is a clear signal for this question and this model, not a rate.
- One reader, the same who wrote the change, read every statement; Erhan's sample of twelve shows that this
  reader was too lenient on citations before step B2. The B2 and C2 verdicts use the stricter two-part
  scheme, but by the same reader, and no second person has read them yet. The new statements were read on a sheet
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

- The second attempt at effort `low` and the notice on the real API: no C2 run needed them; they are
  covered by tests with a stub that thinks until the limit. The console shows both, but only on MOCK runs:
  neither live run needed them.
  The thinking arms and the Gemma tags were not run again with the
  one-token count.
- A second reader of the B2 and C2 verdicts.
- The source check inside this branch: for the runs on this page it ran after the fact, with `main`'s
  module; its latency was not measured here. The branch has held PR #177 since the merge of the console
  step.
- A line without the sentence (only the passage ID): not tried.
- The console with the new facts: two real questions, both about 4700.00 ("LIVE: two real questions"). No
  other position was asked through the console, and no statement of the two live answers was judged here for
  truth.
- Other edition pairs: the store holds two editions.
- The frozen evaluation is untouched: no primary set, holdout or 2027 material was opened, and this page
  says nothing about them.

The run settings, every statement first read here with its verdict and the reason, and the timing of every
run are in the [results file](2026-12-14-local-answer-input/results.json) (one run per line, with the
`line` each run had); the regression questions are in [questions.json](2026-12-14-local-answer-input/questions.json); statements of answers word for
word as in PR #174 point to PR #174's results file.

Added on 27 December 2026: words naming the tooling of an installation removed on 13 December 2026 were replaced in 1 line of this page. Nothing measured changed. Commit `49531197` holds the page before the edit.
