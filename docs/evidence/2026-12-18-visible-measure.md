# 2026-12-18: the decision regression measures what a reader sees (review of `352d7ce`: F12, F13, F18)

**Outcome.** The decision regression now reads, per statement, what a user of the Change Analyst sees and not only whether the
statement was released. Each row of the four exports carries a `shown` record taken from the visible answer of its mode: whether
the statement is shown, a digest of its words, each citation shown beside it, each amendment row it opens and each commentary page
its citations open. The comparison reports a change there as `changed_display`; where the replay cannot know a part (no stored
passage carries its document's hash) it counts `display_unknown` instead of calling the two sides equal. The three LIVE runs of
18 December are reproduced claim by claim as a separate reference, 16 of 16 visible claims equal. The judge evaluation refuses an
incomplete or duplicated matrix of today's check, and the tables written as evidence refuse any incomplete variant. The
regenerated decision report counts the second judge's calls where the product makes them (96, 42, 72 and 30, not 87, 33, 72
and 21) and shows the historical gate's releases beside today's replay. No product behaviour changes: between `352d7ce` and this
branch nothing is lost, gained, changed in cause or changed in display.

Labels on this page: **REPLAY** is a recorded answer read back through the gate offline, with the verdicts recorded when it ran.
**LIVE** is a run recorded on 18 December (`2026-12-18-true-reason/live/runs.json`); this ticket made no new paid or network call.
**Constructed** is an offline mutation written for a test. Base of every comparison: `352d7ce`.

## What an evaluator can now observe

| Finding of the review of `352d7ce` | On `352d7ce` | Now |
| --- | --- | --- |
| F12: a changed visible citation, anchor page or commentary link | reported nowhere: the exports held the generated citations, and `compare` looked only at text, citations, positions, label and route | `changed_display` in all four exports; an unknown identity is `display_unknown`, counted per part |
| F12: the LIVE runs of 18 December | in none of the exports | replayed claim by claim beside them ([reference](2026-12-18-visible-measure/live/live-reference.md)) |
| F18: today's check (V0) without a whole pass | a report over the passes that happened to exist, no error | `Incomplete`, with what is missing |
| F18: one answer of a pass missing, or an entry twice | `KeyError`, or the second entry silently replaced the first | `Incomplete`, with what is missing or twice |
| F18: a variant without an answer to every call | named and left out, also in the tables written as evidence | named and left out in a report (interim view, unchanged); `tables --write` and `judge_decision.py` refuse |
| F13: the second judge's calls | 87, 33, 72 and 21: only statements still shown after the attribution | 96, 42, 72 and 30: every statement the judges release, asked before the attribution, as the product does |
| F13: the release column of (a) | «today's gate released live», computed by today's replay of pass 1 | two columns: the historical gate's releases as recorded, and today's gate replayed on pass 1 |

## F12: what a reader sees (REPLAY and constructed)

**Reproduction on `352d7ce`.** In the enforced export, pass 1, the run `ca-20261214T232220Z-a8be2e43` (family `gate_replay`) has
14 statements. Its claim 0 («Laut Kommentar der Ausgabe 2026-07-01 wird der Tarif der Auftragstaxe (Position 4700.00) um 5 TP
gesenkt, von 21.6 TP auf 16.6 TP.») is shown with no citation and one amendment row on page 25; the export held the two passages
the model generated (`2026-07-01/p6/s2.5/5`, `2026-07-01/p6/s2.5/4`), both dropped by the gate. Moving that row to page 11 and
showing a wrong passage (`2026-07-01/p4/s2.4/1`) beside the statement, in memory, left all 14 rows identical, and `compare`
reported 0 lost, 0 gained, 0 changed causes and 0 unavailable verdicts.

**The record.** `decision_export.shown` reads the visible answer (`Gated.answer`) of the row's mode, never the generated one:

| Part | Fields | Where it comes from |
| --- | --- | --- |
| shown | `released`, `text_sha256` | the claim in the visible answer, by index |
| citations | `passage_id`, `edition`, `document_sha256` | the citations shown beside it, each with the passage the run was given |
| anchors | `position`, `document_sha256`, `edition`, `page`, `mode`, `find` | the amendment rows of a statement the code confirmed |
| links | `document_sha256`, `edition`, `page`, `find_sha256` | what the console opens for each shown citation (`AgentPanel`: the edition's commentary at the passage's page, found by the passage's text) |

A part the replay does not know is written as `unknown`. A statement that is not shown has `released: false` and empty lists. The
four export paths read it: `rows()` for the recorded families, the LIVE runs and the enforced replay, and `set_decisions()` in
both modes (baseline: today's gate without a second check, the same call as the tables' rows; enforced: the product). Fields that
are new are read with `get`, so the same file exports on `352d7ce`.

**The comparison.** `compare` keeps its four buckets and adds two, for every statement whose release is the same on both sides:
`changed_display` where a part known on both sides differs or the parts do not line up, and `display_unknown` where no known part
differs but a part is `unknown` on either side. Unknown never compares equal. It also stops when a row's decision and its visible
answer disagree.

**Tests** (`test_decision_export.py`): the mutation above through `rows()` is one `changed_display` and nothing else; a gate whose
visible answer is moved is reported in every export path (decisions, live, enforced, and the sets in both modes), each statement
that was released, with no other bucket; an unchanged export reports none and counts its unknown parts; the unknown marker against
itself, against a hash and against nothing is `display_unknown`, and a page that differs beside it is `changed_display`.

## LIVE reference (LIVE, replayed offline)

`decision_export.py live` replays the three runs of
[`2026-12-18-true-reason/live/runs.json`](2026-12-18-true-reason/live/runs.json) through this checkout's gate, with their own
verdicts and second check, and sets each claim's `shown` record against the visible answer the run recorded (`shown` in the run
record): shown or not, the digest of its words, who confirmed it, its citation IDs and its amendment rows. They are not part of
the four exports.

| Run | Route | Positions | Claims | Shown, recorded | Shown, replayed | Equal |
| --- | --- | --- | --- | --- | --- | --- |
| `ca-20261218T021307Z-04be5a97` | Claude | 1012.00 and 1745.00 | 4 | 1 | 1 | 4 of 4 |
| `ca-20261218T021555Z-ea92cb47` | Claude | 4700.00 | 12 | 11 | 11 | 12 of 12 |
| `ca-20261218T021905Z-1daa69fb` | local | 4700.00 | 7 | 4 | 4 | 7 of 7 |

16 of 16 visible claims are equal, and 23 of 23 claims. The run record keeps a shown citation by its ID alone, so its edition, its
document's hash and the commentary page it opens are not compared; the replay itself marks the hash unknown. Every claim:
[live-reference.md](2026-12-18-visible-measure/live/live-reference.md) and
[live-reference.json](2026-12-18-visible-measure/live/live-reference.json).

## F18: today's check must be complete (a deliberate change of reporting behaviour)

**Reproduction on `352d7ce`.** `Measured.passes` was read from the V0 entries that exist, and `complete()` never looked at V0.
Removing pass 3 of the log `v0-s1` in memory gave `report("s1")` the passes [1, 2], `not_complete` [] and no error; removing half
of pass 3 raised `KeyError ('ca-20261215T181714Z-5f1aa096', 3)`.

**Now.** `judge_eval.today_s_check` needs exactly one final entry for every answer of a set in every pass of `jr.PASSES` (S1: 75
answers, S2: 5, S3: 10; passes 1 to 3; pass 1 of a sheet is its live run). A pass that is missing, one answer missing in a pass,
an entry twice or an entry of no answer of the set raise `Incomplete`, and `Measured`, `report()` and everything built on it
refuse. This is a deliberate change of what the evaluation reports, written so in the module's docstring. A variant without an
answer to every call is still named and left out of `report()`, as the interim view it was (the existing test
`test_a_variant_that_is_not_complete_is_named_and_left_out` stays green unchanged). The tables written as evidence
(`judge_eval.py tables --write`) refuse any variant that is not complete (`judge_eval.final`), and `judge_decision.py` refuses
tables that leave one out, and raw logs that leave a call out beside complete tables (V0 or a variant), since
it reads both. The committed raw logs are complete: S1 225 V0 entries, S2 15 and S3 30, none twice.

**Tests** (`test_judge_eval.py`, `test_judge_decision.py`): a whole pass, one answer of a pass and one entry twice each raise
`Incomplete`; `tables --write` refuses and writes nothing both without pass 3 of today's check and with one call of V1b missing
(the interim view then lists V1b as not complete); `judge_decision.py --write` refuses tables with `not_complete`, and complete tables beside raw
logs without one call of V1b or without pass 3 of today's check, and writes nothing.

## F13: the second judge's calls and the two release columns (REPLAY)

**Reproduction on `352d7ce`.** The product asks the second judge about every statement the judges of today's check release,
before the attribution reads the answer (`answer_gate.gate`: `second.read`, then `attribution.withheld`). In the set export of
18 December (`sets.json`, enforced) V1b answered 240 times: S2 Claude 96, S2 local 42, S3 Claude 72, S3 local 30.
`judge_decision.added()` counted only the statements today's gate still shows after the attribution: 87, 33, 72 and 21 (213) in
the regenerated decision report of 18 December, whose text on the evaluation page («counts only the calls the product would
make») was therefore wrong for that file. The main evaluation page states 96, 42, 72 and 30, which are correct.

**Now.** `judge_decision.asked` reads the statements the product asks from the second check's protocol of the product's own gate
under each pass's verdicts, and `added` counts a call for each of them that the log holds, answered or failed; a statement the
product asks whose call the log does not hold is counted apart (`not_recorded`) and never as a call. In `enforced.json` the 1305
statements with the second check's state `failed` are such replay coverage (no recorded verdict), not failed calls.

| Set | Route | Answers and passes | Calls | Answered | Failed | Not in the log | USD per answer, mean | USD per answer, max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S2 | Claude | 9 | 96 | 96 | 0 | 0 | 0.4113 | 0.4768 |
| S2 | local | 6 | 42 | 42 | 0 | 0 | 0.2068 | 0.2358 |
| S3 | Claude | 15 | 72 | 72 | 0 | 0 | 0.2312 | 0.3277 |
| S3 | local | 15 | 30 | 30 | 0 | 0 | 0.1434 | 0.2332 |

The 27 calls the report of 18 December did not count are about statements today's gate does not show:

| Set | Route | Calls | Today's gate (baseline) | V1b on top (enforced) |
| --- | --- | --- | --- | --- |
| S2 | Claude | 9 | `unclear_reason` 6, `foreign_reason` 3 | `unclear_reason` 6, `foreign_reason` 3 |
| S2 | local | 9 | `foreign_reason` 6, `foreign_section` 3 | `foreign_reason` 6, `foreign_section` 3 |
| S3 | local | 9 | `unclear_reason` 9 | `judge_partly` 9 |
| all | | 27 | `unclear_reason` 15, `foreign_reason` 9, `foreign_section` 3 | `judge_partly` 9, `unclear_reason` 6, `foreign_reason` 9, `foreign_section` 3 |

In baseline every one of the 27 is an attribution veto; in enforced V1b withholds 9 of them first and 18 remain attribution
vetoes. The same calls are counted for every variant, since the statements asked do not depend on it; the whole table (e) of the
regenerated report equals table (e) of the evaluation page.

**Release columns of (a).** The last column was headed «today's gate released live» but read today's replay of pass 1. On S3 local
it gave 3 (r009, r020, r037), where the gate of the runs released 6 (also r028, r047, r054). The report now has two columns,
«the historical gate released (recorded)», read from the gate rows of the run records (`new-questions-runs.json`), and «today's
gate releases (replayed, pass 1)»: Claude 2 and 2, local 6 and 3. The evaluation page states 6, the historical count.

**Tests** (`test_judge_decision.py`): the calls, their split by answered and failed and their cost per set and route are the ones
above; the 27 split as above in both modes; a failed call counts and a call the log does not hold does not; the two columns hold
the rows above.

The regenerated report: [decision.md](2026-12-18-visible-measure/measurement/2026-12-17-judge-v2-evaluation/decision.md) and
[decision.json](2026-12-18-visible-measure/measurement/2026-12-17-judge-v2-evaluation/decision.json). Only blocks (a) and (e)
differ from the report of 18 December; the three tables it reads are byte-identical to those of 18 December and are written
beside it.

## Measurement contract (REPLAY)

The extended exporter ran on a clean worktree of `352d7ce` (the exporter copied in, nothing else changed) and on this branch.

| Export | Statements | Released, `352d7ce` | Released, now | Unavailable | Lost | Gained | Changed cause | Changed display | Display unknown |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| recorded families | 1351 | 675 | 675 | 0 | 0 | 0 | 0 | 0 | 633 |
| LIVE runs (15) | 155 | 69 | 69 | 0 | 0 | 0 | 0 | 0 | 62 |
| enforced replay, three passes | 3531 | 480 | 480 | 0 | 0 | 0 | 0 | 0 | 390 |
| S1, S2, S3 per pass and mode | 1332 | 796 | 796 | 0 | 0 | 0 | 0 | 0 | 736 |

The keys are identical on both sides, and so are the four files, byte for byte ([digests](2026-12-18-visible-measure/decisions/digests.json)).
Each `display_unknown` statement is shown on both sides with at least one citation, and its only unknown parts are the citation's
and the link's document hash (`citations.document_sha256` and `links.document_sha256`, the same count): no stored passage carries
it. Without `shown` every row equals the export of 18 December. The 59 files pinned in
[`2026-12-18-true-reason/measurement/pins.json`](2026-12-18-true-reason/measurement/pins.json) keep their digests (59 of 59), and
`git diff --stat 352d7ce -- docs/evidence/2026-12-18-true-reason` is empty.

Committed: [decisions/new](2026-12-18-visible-measure/decisions/new/) (the four exports of this branch),
[compared](2026-12-18-visible-measure/decisions/compared/), the LIVE reference and the regenerated decision report.

## Independent review

One read-only Codex review (codex-cli 0.177.1, model `gpt-6.3-astra`, reasoning effort `ultra`, sandbox read-only) of
`352d7ce..778b9ff` against the ticket's acceptance criteria, in a fresh clone at `778b9ff` with an empty uncommitted diff, no
`.env*` file but the tracked public templates, nothing under `tools/commentary_rag/local/` and no read of any
`.claude/agent-memory/` folder. It confirmed the four exports, the LIVE reference, the corrected V1b figures and the 59 pins, and
reported no P1 and one P2:

| Finding | Reproduced | Correction |
| --- | --- | --- |
| P2 (criterion 3, F18): `judge_decision.py --write` checked only the tables' `not_complete`, but the report also reads the raw logs; with complete tables and one V1b call of S2 (`r002`, pass 2) taken out of the raw log it wrote 95 calls instead of 96 and USD 0.4072 instead of 0.4113 | yes, and the same with pass 3 of today's check of S2 taken out (both wrote a report) | the report refuses unless every variant (`judge_eval.final`) and today's check (`today_s_check`) are complete in the raw logs too; a failing test first, then green; on the committed logs the report is byte-identical |

**Recheck of the correction only.** One read-only Codex run (codex-cli 0.177.1, `gpt-6.3-astra`, `ultra`) of `778b9ff..a3e5bc2`
in a fresh clone at `a3e5bc2` with an empty uncommitted diff, with criterion 3 and the correction. It reported no finding: every
set is checked for incomplete tables and raw logs before anything is computed or written, and the path for complete data is
unchanged.

## Limits

- **The commentary's document hash is unknown to the replay.** No stored passage carries it (the API reads it from the manifest per
  edition), so every shown citation and its commentary link count as `display_unknown`, never as equal. A changed passage ID,
  edition, page or passage text beside it is still reported.
- **The run record keeps a shown citation by its ID.** The LIVE reference therefore compares a citation's ID, not its edition, its
  hash or the page the console opens.
- **What the console and the PDF viewer mark** (F05) is not measured here: that is the ticket «Demo-Belege».
- **The folder of 18 December is not closed to the report commands.** `gate_replay.allow` refuses only the measurements before it;
  this ticket left `gate_replay.py` out of its scope and checked the folder by its diff.
- **The page of 17 December is left as it stands.** Its note on (e), «counts only the calls the product would make», describes
  what `added()` counted then; this page records the correction, and the earlier page is not edited.

## Rerun

Offline, no model. In zsh, write `${=RUN}` for `$RUN`.

```bash
export UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv"
uv sync --project services/ingestion --frozen --extra ai --extra dev --extra trace
RUN="uv run --project services/ingestion --no-sync python"
NEW="${TMPDIR:-/tmp}/measurement"
$RUN tools/commentary_rag/judge_eval.py tables s1 --write "$NEW"
$RUN tools/commentary_rag/judge_eval.py tables s2 --write "$NEW"
$RUN tools/commentary_rag/judge_eval.py tables s3 --write "$NEW"
$RUN tools/commentary_rag/judge_decision.py --write "$NEW"
diff -r "$NEW" docs/evidence/2026-12-18-visible-measure/measurement
$RUN tools/commentary_rag/decision_export.py live --write "${TMPDIR:-/tmp}/live"
diff -r "${TMPDIR:-/tmp}/live" docs/evidence/2026-12-18-visible-measure/live
```

The comparison, with a worktree of `352d7ce` that gets this branch's exporter and the BAG originals (`data/raw`, gitignored):

```bash
BASE="${TMPDIR:-/tmp}/base-352d7ce"; OUT="${TMPDIR:-/tmp}/decisions"
git worktree add --detach "$BASE" 352d7ce
mkdir -p "$BASE/data/raw" && cp -R data/raw/bag "$BASE/data/raw/"
cp tools/commentary_rag/decision_export.py "$BASE/tools/commentary_rag/"
(cd "$BASE" && $RUN tools/commentary_rag/decision_export.py export --write "$OUT/base")
$RUN tools/commentary_rag/decision_export.py export --write "$OUT/new"
$RUN tools/commentary_rag/decision_export.py compare "$OUT/base" "$OUT/new" --write "$OUT/compared"
diff -r "$OUT/base" "$OUT/new"
diff -r "$OUT/new" docs/evidence/2026-12-18-visible-measure/decisions/new
diff -r "$OUT/compared" docs/evidence/2026-12-18-visible-measure/decisions/compared
git worktree remove --force "$BASE"
```

The tests of this ticket, with `$RUN -m pytest`: `tools/commentary_rag/test_decision_export.py`,
`tools/commentary_rag/test_judge_eval.py` and `tools/commentary_rag/test_judge_decision.py`.
