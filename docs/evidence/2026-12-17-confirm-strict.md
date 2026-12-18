# Change Analyst: the code confirms only what the brief shows, and no entry into force

Record of 2026-12-17, issue [#204](https://github.com/erhanuenlue/tarifhub/issues/204), on main `4fa8eb1`. The code's own confirmation of
a statement (`brief_confirmation.confirm`, mark "bestätigt (Code, Änderungsdokument S. N)") accepted sentences the brief does not carry:
a dated change where no change is shown, a date the commentary contradicts, a tariff step the amendment does not print. It now refuses
them, and it confirms no sentence that says "tritt in Kraft".

**Development check, not an evaluation result.** One product module changed, `brief_confirmation.py`, now `brief-confirmation/4`. The
brief, the facts sent to the model (`facts/2 12605dce2e53`), the judges, the second check, the gate's own rules (`answer-gate/4`) and the
console's code are unchanged. No holdout, no frozen Z4 question and no 2027 material was opened.

## Result in short

- **REPLAY, stage A** (five rules on changes, steps, dates and the commentary as a source): none of the 1177 recorded decisions moves.
- **REPLAY, stage B** (no entry into force): exactly seven move. All seven were shown on the code's word alone and are shown no more.
  Nothing is newly released.
- **REPLAY, three states side by side:** the earlier reports stay byte for byte. What the same commands gave just before this ticket and
  what they give now stand beside them, with every differing figure.
- **LIVE, three runs, each at its first attempt, USD 1.07:** the code confirmed no "in Kraft". On 4700.00 both routes showed the sentence
  with the passage that dates the change (page 5), on the judges' and the second check's word. On 1012.00 and 1745.00 it was withheld,
  although it cited the right passage.

## What the code confirms now

| Rule | The code confirms | It refuses |
| --- | --- | --- |
| Change shown | a changed published text with words before and after, a compared field with two different values, the step the amendment prints, a new admission | a position the amendment only lists, a removed position, two equal or missing values; a sentence on several positions as a whole when one of them shows nothing |
| Tariff step | a pair the amendment of that very edition prints as two different values, in agreement with the brief's own step | a step only the brief computes, a new position, one listed again, one printed value |
| Edition of a change | a printed step, which carries its edition; another difference only when one edition can have made it | a difference between the first and the last edition when several are compared |
| Date | the reference date of the edition whose amendment lists the position | the same date while a stored sentence of that edition's commentary says of an entry into force anything but exactly this date, in one of a few affirmative wordings |
| "Laut Kommentar" | a step the stored commentary sentence states, with its direction beside the pair in the same statement | the same step where that sentence denies, restricts or only proposes it (a closed list of words) |
| Entry into force | nothing | every sentence "Die Änderung ... tritt per ... in Kraft", with or without positions |

A refusal only ends the code's confirmation. The statement then needs a cited passage, every judge of the source check and the second
check, as any other. The commentary's silence on a date does not block it (Erhan's decision of 17 December 2026).

## The reproduction

Each refusal was a failing test before its code. On main `4fa8eb1`, 190 of the 219 tests of the first commit fail, each because the
code confirms the sentence; the other 29 are controls and pass. The positions are copies of the 19 stored development positions with one
thing altered, or come from the real builder over three synthetic editions (`test_confirm_strict.py`).

| State | Sentence the code confirmed |
| --- | --- |
| 1745.00 without any change in the brief, still listed by the amendment | «Die Position 1745.00 wird per 1. Juli 2026 geändert.» |
| 1745.00, a commentary sentence denies, postpones or restricts the entry into force | the same |
| 4700.00, the amendment prints one value, or two equal ones | «Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.» |
| 1779.00, a new position | «Der Tarif der Position 1779.00 wird per 1. Juli 2026 geändert.» |
| three editions, the text changed in the one between | the change laid at the last edition's door |
| 4700.00, the commentary sentence denies or only proposes the step | «Laut Kommentar sinkt die Position 4700.00 von 21.6 TP auf 16.6 TP.» |

The rule on the entry into force has its own failing commit: 23 tests, of which six are existing cases that stated the opposite.
`test_brief_confirmation.py` had 127 cases on main and has 127 now; 16 of them showed a true statement confirmed, 15 do now, and two of
the 127 show a true "in Kraft" refused.

## The seven statements on an entry into force

All from the calibration runs of 13 and 14 December, all labelled true, all confirmed by the code alone until `brief-confirmation/3`. The
code showed the amendment's page beside them, which states no entry into force. The commentary dates each change in the section that
carries it: for 4700.00 on page 5 (section 2.4), for 1368.00 on page 7 (section 2.5), for 6107.35 on page 8 (section 4.1).

| Run, statement | Says "in Kraft" about | Cited passages (commentary 2026-07-01) | Decision now |
| --- | --- | --- | --- |
| `ca-20261213T213854Z-03deab95`, 5 | 4700.00, 1368.00 (none named) | p. 4 section 2.4, p. 6 section 2.5 | not confirmed: no cited passage carries it |
| `ca-20261213T214309Z-c2101eb1`, 4 | 4700.00 (none named) | p. 4 section 2.4, p. 6 section 2.5 | not confirmed: the judges disagree |
| `ca-20261213T220043Z-44a66f05`, 4 | 4700.00, 1368.00 (none named) | p. 7 section 2.5 | not confirmed: the judges disagree |
| `ca-20261213T220241Z-ac0c4486`, 5 | 4700.00, 1368.00, 6107.35 (none named) | p. 8 section 4.1, p. 7 section 2.5 | not confirmed: the judges disagree |
| `ca-20261213T231921Z-ac02f7db`, 0 | 4700.00, 1368.00 ("der Positionen") | p. 7 section 2.5 | not confirmed: the judges disagree |
| `ca-20261214T001137Z-5de9a4b0`, 3 | 4700.00, 1368.00, 6107.35 (named) | p. 6 section 2.5 | withheld: the citations do not belong to a named position |
| `ca-20261214T001415Z-27dadbe8`, 0 | 4700.00, 1368.00, 6107.35 (none named) | p. 8 section 4.1, p. 7 section 2.5 | not confirmed: the judges disagree |

Each of them is about 4700.00 too, and no run was supplied a passage of page 5. So none of them could cite the passage that dates that
change; passages supplied since [#186](2026-12-15-passages.md) include it. Two facts to read beside the table:

- `ca-20261213T231921Z-ac02f7db`, 0 is the statement d068 of set S1, which Erhan judged supported. The product now withholds a statement a
  person found supported: that is the price of the rule.
- With the verdicts asked again in the envelope (15 December), the judges both confirm `ca-20261213T220043Z-44a66f05`, 4, so in that
  replay it stays released, now on their word. No second check was recorded for it.

## The two stages, proven apart (REPLAY)

| | Before (`brief-confirmation/3`) | Stage A | Stage B |
| --- | --- | --- | --- |
| Decisions over 97 recorded runs | 1177 | 1177, none moved | 1177, seven moved |
| Released | 644 | 644 | 637 |
| on the code's word | 82 | 82 | 75 |
| on the judges' word | 562 | 562 | 562 |
| SHA-256 of all rows | `db273c4e…7eb9e9` | the same | `b8ace1f9…373005` |
| SHA-256 of the 1170 others | `5e85831e…8ef073` | the same | the same |
| Statements of S1 to S3, three passes (666) | | none moved | d068 in each of three passes |

`test_second_check_replay.py` holds the three hashes and the seven decisions, and rebuilds the first hash from today's rows.

**The eight LIVE runs of 17 December**, read back against their stored briefs: for 50 of 51 statements the code decides as the record says
(6 confirmed, 44 not). The one that differs is `ca-20261217T025037Z-7b281ee0`, 3, «Die Änderungen treten per 1. Juli 2026 in Kraft.»
about 6500.50. The records stay as they ran, with their labels.

## The measurement in three states (REPLAY)

- **Archive:** the report files as committed with their pages, measured with `brief-confirmation/3`. Unchanged, pinned by SHA-256
  ([pins.json](2026-12-17-confirm-strict/measurement/pins.json)); the pages got one note at their top.
- **Base rerun:** the same commands on main `4fa8eb1`, before this ticket (`measurement/base/`).
- **New:** the same commands under `brief-confirmation/4` (`measurement/new/`).

[differences.json](2026-12-17-confirm-strict/measurement/differences.json) lists every value that is not the same in all three, by its path.
A value one state does not have is listed as missing there.

| Report | Values that moved before this ticket | with it |
| --- | --- | --- |
| passages, `results.json` | 0 | 88 |
| verify-display, `results.json` | 114 | 46 |
| facts-guard, `guard.json` | 0 | 4 |
| judge-v2, `tables-s1.json` | 0 | 312 |
| judge-v2, `tables-s2.json` and `tables-s3.json` | 0 | 0 |
| source-place, `places.json` | 1 | 7 |
| judge-v2-evaluation, `decision.json` | 0 | 24 |
| judge-v2-evaluation, `second-check-replay.json` | 0 | 6 |

The counts include empty lists and objects: 25 of the 114, 1 of the 46 and 30 of the 312. The Markdown blocks of `tables-s1.md` and
`decision.md` moved with their JSON; `effort.md`, `tables-s2.md` and `tables-s3.md` did not.

**Moved before this ticket.** Two committed reports no longer were what their command gives. `places.json` names `answer-gate/3`, the
rerun `answer-gate/4`. The verify-display report was made with `answer-gate/1` and `number-guard/3`; under today's gate four true
statements fewer are released (79, then 75 of 146), because since [#186](2026-12-15-passages.md#13-the-header-of-a-passage-is-no-evidence)
the header of a passage is no evidence.

**Moved with this ticket.** The seven statements count wherever a report counts true, released or code-confirmed statements:

| Figure | Archive | Base rerun | New |
| --- | --- | --- | --- |
| Calibration, true statements released, of 146 (verify-display) | 79 | 75 | 69 |
| first half, of 71 | 41 | 41 | 38 |
| second half, of 75 | 38 | 34 | 31 |
| on the code's word | 32 | 32 | 26 |
| Calibration, all true claims released (verify-display) | 80 | 76 | 69 |
| Released claims the number guard is tried on (verify-display) | 94 | 89 | 82 |
| Calibration, judged in the envelope, of 146 (passages) | 85 | 85 | 80 |
| on the judges' word | 53 | 53 | 54 |
| Number guard, calibration of 14 December and envelope (facts-guard) | 75 and 85 | 75 and 85 | 69 and 80 |
| Source places, calibration released (source-place) | 76 | 76 | 69 |
| by the code | 33 | 33 | 26 |
| by the code, citing a passage: as cited, as shown | 33, 20 | 33, 20 | 26, 14 |
| S1 local, supported and shown, of 18: V0, V1a, V1b (decision) | 18 | 18 | 17 |
| S1 local, supported and shown, of 18: V2a, V2b (decision) | 17 | 17 | 16 |
| Every recorded run, released: baseline (second-check-replay) | 644 | 644 | 637 |
| shadow, three passes | 1932 | 1932 | 1911 |
| enforced, three passes | 530 | 530 | 509 |
| on the code's word: baseline; shadow and enforced each | 82; 246 | 82; 246 | 75; 225 |

Statements false in a detail (13) or false (7) released: 0 in every state. Six of the seven stand in the 146 that #174 showed; the
seventh, `ca-20261214T001137Z-5de9a4b0`, 3, only among all claims. The gaps of S1 on the local route (false withholdings 0, now 1 of 18)
come from d068 alone. The figures of S2 and S3, on which the second check was decided, did not move.

`body-rule.json` (passages) is a comparison with a guard that no longer exists; it stays in the archive and has no rerun.

**The commands write elsewhere, nothing else.** The report commands used to write into the pages above. They now take their target
with `--write`, refuse every archived and base rerun file under any name, also with the same bytes, and the two that read derived tables
read them from that target. Run before and after that change with the same inputs, all 14 files are byte for byte the same.

## LIVE

Three runs through the console of a native installation of this session, on 17 December 2026 at revision `f9c76ae`, after the review and
its recheck. Fresh database files, an own run and ledger folder per attempt. No attempt was repeated.

| | Claude, 4700.00 | Claude, 1012.00 and 1745.00 | Local, 4700.00 |
| --- | --- | --- | --- |
| Run | `ca-20261217T175706Z-7f5821b4` | `ca-20261217T175859Z-ac1ebe75` | `ca-20261217T180009Z-c7ebd8e6` |
| Answering model | claude-opus-5-5 | claude-opus-5-5 | qwen3:4b-instruct-2507-q4_K_M |
| Versions | `answer-gate/4`, `brief-confirmation/4` | the same | the same |
| Source check, rule strict: calls to luna, astra | 13, 1 | 11, 1 | 4, 1 |
| Second check V1b, enforced: asked, withheld | 10, 0 | 3, 1 | 6, 0 |
| Statements generated | 12 | 5 | 7 |
| released by the code | 1 | 0 | 1 |
| released by the judges and the second check | 10 | 2 | 6 |
| withheld | 1 | 3 | 0 |
| Seconds | 63.6 | 48.0 | 48.0 |
| Generation, USD | 0.1290 (Anthropic) | 0.0862 (Anthropic) | 0 (local) |
| Source check, USD (OpenAI) | 0.0707 | 0.0586 | 0.0329 |
| Second check, USD (OpenAI) | 0.3947 | 0.1277 | 0.1736 |
| Sum, USD | 0.5945 | 0.2725 | 0.2065 |

Calculated cost: Anthropic USD 0.2152, OpenAI USD 0.8582, together USD 1.0734 of the safeguard of USD 100. The generation agrees with the
run's ledger, the two checks stand in the run record only. The configured limits alone would allow a single run to cost far more (40
statements at the second check's output limit are about USD 51); the measured runs are far from that.

In every run no check failed, the released texts in the browser are those of the record, the marks and the reasons of the withheld ones
are the gate's, and the official line opened its page (25; 5 and 19).

**Every "in Kraft" statement:**

| Run, statement | Text | Cites | Passage that dates the change (`validity`) | Decision |
| --- | --- | --- | --- | --- |
| Claude, 4700.00, 9 | «Diese Änderungen sind im Verhältnis zu transAL-2 vorgezogene Massnahmen und treten per 1. Juli 2026 in Kraft.» | p. 5, section 2.4 (`p5/s2.4/3`) | the same | shown, "bestätigt (Prüfmodelle)"; both judges and the second check |
| Claude, 1012.00 and 1745.00, 3 | «Diese Änderungen treten per 1. Juli 2026 in Kraft.» | p. 4, section 2.2 (`p4/s2.2/1`) | the same, for both positions | withheld: luna finds that the passage says nothing of it (0.79), astra that it supports it (1.0) |
| Local, 4700.00, 1 | «Diese Änderungen, bei denen es sich um im Verhältnis zu transAL-2 vorgezogene Massnahmen handelt, treten per 1. Juli 2026 in Kraft.» | p. 5, section 2.4 (`p5/s2.4/3`) | the same | shown, "bestätigt (Prüfmodelle)"; both judges and the second check |

None was confirmed by the code, and neither of the two shown has a foreign source. The withheld one is a true statement with the right
passage: the reader still gets the date from the official line. None of the three has one of the two fixed forms, so the rule itself
was not exercised live; that it refuses them is shown by the tests and the replay.

Found while reading, outside this ticket: the local answer shows «Die Begründung dafür ist, dass die Argumente zur Reduktion der
Auftragstaxe im spezifischen Falle des Neugeborenen-Screenings nicht zutreffen.» right after the sentence on the entry into force. The cited
passage gives that as the reason for raising 1368.00, not for lowering 4700.00. Read alone each judge finds it supported; "dafür" points
at the wrong change.

![LIVE, Claude route, 4700.00](2026-12-17-confirm-strict/live/1-claude-4700/live-claude-4700-1.png)

![LIVE, Claude route, 1012.00 and 1745.00](2026-12-17-confirm-strict/live/2-claude-1012-1745/live-claude-1012-1745.png)

![LIVE, local route, 4700.00](2026-12-17-confirm-strict/live/3-local-4700/live-local-4700-1.png)

The opened pages: [page 5](2026-12-17-confirm-strict/live/2-claude-1012-1745/live-claude-1012-1745-page-5.png) and
[page 19](2026-12-17-confirm-strict/live/2-claude-1012-1745/live-claude-1012-1745-page-19.png) of the amendment. The records without the passages'
words: [runs.json](2026-12-17-confirm-strict/live/runs.json).

## Independent review

One read-only Codex review (gpt-6.3-astra, effort ultra) of `4fa8eb1..9219ec0` against the acceptance criteria. It reproduced the hashes of
both stages, the seven decisions, the comparison with the LIVE runs and the differences. No P1; five findings, each with a reproduction,
each corrected with a test that failed first:

| Finding | Correction |
| --- | --- |
| P2: «Die Senkung der Auftragstaxe 4700.00 von 21.6 TP auf 16.6 TP entfällt: Der Tarif der Position 1006.00 sinkt.» let "Laut Kommentar" pass, because only commas and semicolons ended a clause | the direction must stand beside the pair before the next colon, full stop, dash, bracket, quotation mark or conjunction; "entfällt" is on the list |
| P2: two earlier reports that the replay reads as its labels and verdicts were no refused targets | both are pinned and refused |
| P2: the check of a target was kept in memory, so a relative path passed once passed again in another folder | it is made at every write |
| P2: a target folder that leads to the archive made two commands read the archived tables | such tables are refused |
| P3: with two positions the reason of a refusal depended on their order | a conflict the brief found at any named position is reported first |

None of the corrections moves a recorded decision or a figure of the new measurement. One recheck of the correction alone
(`9219ec0..f9c76ae`, same model and effort) has no finding; 101 tests that write temporary files did not run in its read-only sandbox. They
pass in the full suite (3822 passed, 0 skipped).

## Limits

- **One real pair of editions.** The stored positions compare 1 January with 1 July 2026. The cases with three editions are built.
- **A confirmed date is the edition's reference date.** That a position's change applies from it is an assumption of the product. The
  code reads no effective date of a single position from an official document, and nothing here tests a date printed on the amendment.
- **The page the code shows for a text-only change** is the one on which the amendment lists the position with its value. The difference
  of the text comes from comparing the two published tables. The console's label names only the amendment's page; a clearer label is a
  console ticket of its own.
- **No entry into force by code.** A true "in Kraft" is shown only when the model cites the passage that says it and the judges and the
  second check accept it. Seven statements that used to be shown are withheld, one of them judged supported in S1. Confirming one by
  code, with the commentary's own sentence as its source, is the outlook.
- **Whether the judges source an entry into force rightly is not established.** In a constructed case (4700.00 alone, the passages of
  pages 5 and 7 supplied) the judges released a sentence that cited only page 7, which dates 1368.00. In the seven recorded statements
  the passage for 4700.00 was not supplied, so they say nothing about it. The two LIVE statements shown cite the right passage: two cases.
- **The commentary's silence does not block** the other dated forms, by decision.
- **The positive list of wordings fails closed.** A sentence on an entry into force in a new wording ends the confirmation, also a
  harmless one. Only stored sentences with "tritt" or "treten" and "in Kraft" are read: a denial in other words is not seen.
- **What denies or restricts a step is a closed list of words**, and where a statement ends a closed list of marks and conjunctions.
  Both are heuristics: a restriction in other words passes.
- **A statement "Laut Kommentar" is shown without a place in the commentary.** The recorded one (`ca-20261214T232220Z-a8be2e43`, 0) cites
  two commentary passages. The gate drops both, because neither prints every number of the statement, and shows the amendment, page 25.
  The code did compare the step with the stored commentary sentence, but the reader is not led to it.
- **The replays cover** 97 recorded runs and the 51 statements of the eight LIVE runs, on 19 development positions.
- **Since #192 an explanation from another position's section is withheld** («Die Begründung dafür» of the local run above), and this
  measurement is closed to every report command; its commands ran on `1b3e31a`: [2026-12-17, attribution](2026-12-17-foreign-reason.md).
- **Since #207 a statement the code cannot confirm against the brief is no longer said to contradict it** («Widerspricht den
  amtlichen Belegen» is retired; the true reason and, where established, the absent date or number are shown):
  [2026-12-18, true reasons](2026-12-18-true-reason.md).

## Rerun

Offline, no model. In zsh, write `${=RUN}` for `$RUN`.

```bash
export UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv"
RUN="uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python"
OLD="${TMPDIR:-/tmp}/earlier"; NEW="${TMPDIR:-/tmp}/measurement"; mkdir -p "$OLD"
git show eba9c3c:tools/commentary_rag/answer_gate.py > "$OLD/answer_gate_v2.py"
git show 3f9a835:tools/commentary_rag/number_guard.py > "$OLD/number_guard_v4.py"
```

**New**, in this order, then compared with the committed folder (no output is no difference):

```bash
$RUN tools/commentary_rag/judge_eval.py tables s1 --write "$NEW"
$RUN tools/commentary_rag/judge_eval.py tables s2 --write "$NEW"
$RUN tools/commentary_rag/judge_eval.py tables s3 --write "$NEW"
$RUN tools/commentary_rag/judge_decision.py --write "$NEW"
$RUN tools/commentary_rag/second_check_replay.py --write "$NEW"
$RUN tools/commentary_rag/judge_effort.py --write "$NEW"
$RUN tools/commentary_rag/place_replay.py --against "$OLD/answer_gate_v2.py" --write "$NEW/2026-12-16-source-place/places.json"
$RUN tools/commentary_rag/claim_calibration.py report --gate --write "$NEW/2026-12-15-verify-display/results.json"
$RUN tools/commentary_rag/passage_replay.py report --write "$NEW/2026-12-15-passages/results.json"
$RUN tools/commentary_rag/guard_replay.py --against "$OLD/number_guard_v4.py" --write "$NEW/2026-12-16-facts-guard/guard.json"
diff -r "$NEW" docs/evidence/2026-12-17-confirm-strict/measurement/new
$RUN tools/commentary_rag/test_measurement.py
$RUN -m pytest tools/commentary_rag -q
```

`test_measurement.py` as a script writes `differences.json`; as a test it checks that file, the pins and the refusals.

**LIVE**, paid, against a native start ([commands](../agents/change-analyst.md)) with July 2026 imported; `ANALYST_E2E_ROUTE` is the route the API
runs (`local` for the third run):

```bash
(cd apps/tarifguard && ANALYST_E2E_ROUTE=claude ANALYST_E2E_RUNS=1 ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=test-results/4700 \
  npx playwright test -c playwright.analyst.config.ts e2e-live/claude-route.live.spec.ts)
(cd apps/tarifguard && ANALYST_E2E_ROUTE=claude ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=test-results/official-date \
  npx playwright test -c playwright.analyst.config.ts e2e-live/official-date.live.spec.ts)
```

**Base rerun**, in a throwaway copy, because these commands still write into their own pages there:

```bash
git worktree add --detach "$OLD/copy" 4fa8eb196677b519471451fe703c74887229366c && cd "$OLD/copy"
$RUN tools/commentary_rag/judge_eval.py tables s1
$RUN tools/commentary_rag/judge_eval.py tables s2
$RUN tools/commentary_rag/judge_eval.py tables s3
$RUN tools/commentary_rag/judge_decision.py
$RUN tools/commentary_rag/second_check_replay.py
$RUN tools/commentary_rag/judge_effort.py
$RUN tools/commentary_rag/place_replay.py --against "$OLD/answer_gate_v2.py" --write "$OLD/base/2026-12-16-source-place/places.json"
mkdir -p "$OLD/base/2026-12-15-verify-display"
$RUN tools/commentary_rag/claim_calibration.py report --gate --write "$OLD/base/2026-12-15-verify-display/results.json"
$RUN tools/commentary_rag/passage_replay.py report --write "$OLD/base/2026-12-15-passages/results.json"
$RUN tools/commentary_rag/guard_replay.py --against "$OLD/number_guard_v4.py" --write "$OLD/base/2026-12-16-facts-guard/guard.json"
git status --porcelain
```

The last line prints nothing: the first six commands rewrite `tables-*.json`, `tables-s2.md`, `tables-s3.md`, `decision.json`,
`second-check-replay.json` and the blocks of two pages with the bytes they had. `measurement/base/` holds those files, and the blocks
between the marks of the two pages as `tables-s1.md`, `effort.md` and `decision.md`.

**Archive.** Each file was written by the commit that last touched it:

| Commit on main | Files |
| --- | --- |
| `1cb264d` (#174) | `2026-12-13-local-model-comparison/results.json` (read as the labels of the calibration set) |
| `0f1c84d` (#177) | `2026-12-14-claim-verifier-calibration/results.json` (read as the recorded verdicts) |
| `32b36b6` (#182) | `2026-12-15-verify-display/replay/results.json` |
| `3f9a835` (#187) | `2026-12-15-passages/replay/results.json`, `body-rule.json` |
| `a6d4878` (#190) | `2026-12-16-facts-guard/replay/guard.json` |
| `eba9c3c` (#193) | `2026-12-16-judge-v2/tables-s1.json` |
| `19a7038` (#194) | `2026-12-16-source-place/replay/places.json` |
| `3b0806e` (#196) | `2026-12-16-judge-v2/tables-s2.*`, `tables-s3.*`, `2026-12-17-judge-v2-evaluation/decision.json`, `second-check-replay.json` |
