# Change Analyst: every shown statement has a checked source place

> **Note of 17 December 2026 (#204).** This page and its report files were measured with `brief-confirmation/3` and stay as they were. Since
> `brief-confirmation/4` the code confirms no entry into force, so a rerun gives other figures: they stand, with each difference, in
> [2026-12-17-confirm-strict](2026-12-17-confirm-strict.md). `place_replay.py` now writes into the folder or file
> given with `--write` and refuses the files of this page; the commands that work are in that page's rerun section.
>
> **Note of 23 December 2026: the rows of the new sheet, which the section Limits calls not judged yet, are judged.** 6 of the 52 rows Erhan
> judged anew, 46 keep his verdict of 16 December: 49 belegt, 3 teilweise, 0 unbelegt. Rows 3.2 and 4.1, «unbelegt» while the sheet printed
> «keine», are «belegt» against the row of the amendment. The 3 released statements he did not find fully supported (2.4, 3.6, 3.14) are
> classified in entry 24 of [his ratings](human-ratings.md) (in German). For the gate: what the code released on the amendment holds, and what the
> gate held back stands on no row, so this is no error rate. The [filled copy](2026-12-16-source-place/blind-sheet-erhan.md) holds every reason.

<!-- end of the note of #204 -->

Record of 2026-12-16, issue [#194](https://github.com/erhanuenlue/tarifhub/issues/194), on main `eba9c3c`. Two statements on
the judged [blind sheet](2026-12-16-facts-guard/blind-sheet.md) had to be judged against «keine», although the product shows
the amendment beside them. In one run the console showed a commentary passage beside a code-confirmed statement that does not
print the statement's numbers.

**Development measurement, not an evaluation result.** Recorded runs of 13 to 16 December and four new live runs. No holdout,
no frozen Z4 question and no 2027 material was opened. The judges, their input and thresholds, the number guard, the forms the
code confirms and the facts sent to the answering model are unchanged.

## Result in short

- **REPLAY, 97 recorded answers (the runs two sets share are read in each), 854 statements, 644 released:** 0 released without a checked place. No decision moved against
  the gate of `eba9c3c` (1177 statements compared, the missing-evidence lines included).
- **REPLAY, the 41 facts-guard runs:** exactly one citation is no longer shown (`ca-20261215T231142Z-1687d9df`). On the ten
  runs on new questions, 4 citations of the 4 code-confirmed statements are no longer shown.
- **LIVE, two routes, two questions each:** 35 of 35 statements released, 0 without a place. Each of the 6 code-confirmed
  statements opens the amendment on the page of its position, with all three terms of the row marked.
- **The new [sheet](2026-12-16-source-place/blind-sheet.md)** names the places of all 52 statements: 0 empty cells, row 3.2 on
  page 4 of the amendment, row 4.1 on page 25.

## The reproduction (REPLAY, main `eba9c3c`)

| Finding | Result |
| --- | --- |
| Rows 3.2 and 4.1 of the judged sheet | released by the code, no citation, one anchor each: page 4 (1006.00) and page 25 (4700.00) of the amendment, SHA-256 `ea19b151…`; the sheet printed «keine» |
| Run `1687d9df`, the statement on 1006.00 | cites `2026-07-01/p5/s2.4/1`, whose text prints neither 47.7 nor 38.2; the console showed it beside the amendment |
| The 41 facts-guard runs (39 answered) | 423 released: 380 by the judges, 43 by the code; 32 of the 43 cite one passage, 31 of these print every number; 11 cite none |
| The ten runs on new questions | 38 released: 34 by the judges, 4 by the code, each with one citation that does not print every number |
| A passage with a record that the model was not given | released when the judges support it: no condition asked for a supplied one |
| A citation without a record | stopped the gate with a `KeyError` |

## What changed

| Part | File | What it does |
| --- | --- | --- |
| Gate 3 | `answer_gate.py` | one release condition: by the judges at least one citation, all of them supplied passages with a record; by the code at least one amendment row, all with document hash, edition and page; otherwise withheld as `no_checked_place`, «Die Aussage hat keinen prüfbaren Quellenort» |
| Citations beside the code's word | `answer_gate.py` | a passage is shown only when its own text, without header and without the official line, prints every number; a dropped one is in the run record under `dropped_citations` with its reason, the statement stays |
| Cause group | `judge_v2.py` | the new cause counts as `citation_mismatch`; the only line changed in a judge file |
| Sheet | `facts_runs.py` | `places` names every place through one function, `shown_places`; `sheet` still prints the judged sheet byte for byte |
| Counts | `place_replay.py` | the places of every recorded run, and a comparison of two versions of the gate |
| Console | `AgentPanel.tsx`, `analyst.ts` | a statement whose place it cannot open is not shown as confirmed, it is listed under «Nicht übernommen» without its wording; an unknown passage ID is no longer printed |

## Counts before and after (REPLAY)

[replay/places.json](2026-12-16-source-place/replay/places.json), statements of the answers:

| Set | Statements | Released | By the code | Of these with a passage, before → after | Dropped citations |
| --- | --- | --- | --- | --- | --- |
| Facts-guard runs | 461 | 423 | 43 | 32 → 31 | 1 |
| New questions | 63 | 38 | 4 | 4 → 0 | 4 |
| Calibration answers | 135 | 76 | 33 | 33 → 20 | 29 |
| Passage replay, two rounds | 174 | 94 | 1 | 1 → 0 | 2 |
| Gate replay, the two live runs of 14 December | 21 | 13 | 1 | 1 → 0 | 2 |

The last two sets read the same live run `ca-20261214T232220Z-a8be2e43`. On the new questions the dropped citations are in
`ca-20261216T103604Z-e19167ce` (2) and `ca-20261216T103939Z-140b31a2` (2).

Most dropped citations of the calibration set belong to statements that also name the date of the edition. The passage prints
the step but not that date, so it does not print every number of the statement. The rule is strict on purpose: the statement
keeps its amendment row.

**The position check.** `verification.checks[].commentary` describes what the shown statements cite. It does not change on
the 41 facts-guard runs or the ten new ones. It becomes `not_cited` where the dropped passage was the only one a shown
statement on the position cited: in `a8be2e43` read without judges and in some calibration runs. That is right, because the
user sees no commentary passage for that position either. The official change stays `reported`.

## Live runs (LIVE)

Through the product API on a store of this session, code `04a5001` of the ticket's branch, gate 3, facts
`facts/2 12605dce2e53`: [live/runs.json](2026-12-16-source-place/live/runs.json), without wording.

| Run | Route | Question | Released | By judges | By code | Places | Without a place | Amendment opens on |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `ca-20261216T202535Z-9789927d` | local | 4700.00 | 7 of 7 | 6 | 1 | 7 | 0 | 25 |
| `ca-20261216T202616Z-3a447164` | local | 4700.00, 1006.00 | 3 of 3 | 1 | 2 | 3 | 0 | 25, 4 |
| `ca-20261216T202810Z-3314eb03` | Claude | 4700.00 | 12 of 12 | 11 | 1 | 16 | 0 | 25 |
| `ca-20261216T202904Z-429c4730` | Claude | 4700.00, 1006.00 | 13 of 13 | 11 | 2 | 14 | 0 | 25, 4 |

Both runs on two positions dropped the passages cited beside their two code-confirmed statements: no passage printed the step.
Run `3314eb03` was asked in the console, and its amendment button opened «Seite 25 von 210». For the other runs the API's page
view of the same anchor was read. The invalid answer the local route can give on two positions (a known limit) did not occur
in this one run.

Measured cost: USD 0.284 for the Claude answers, USD 0.239 for the two judges (OpenAI), USD 0 for the local model.

## Pictures

| Picture | Label |
| --- | --- |
| [The statement on 1006.00 with the amendment as its only place](2026-12-16-source-place/mock/mock-1006-statement.png) | MOCK |
| [Its button opens page 4 of 210 with the row marked](2026-12-16-source-place/mock/mock-1006-amendment-p4.png) | MOCK, the marks are the real API's |
| [The real page 4 in the viewer](2026-12-16-source-place/live/viewer-1006-amendment-p4.png), opened from the stored brief | real document, no model call |

## Limits

- A place says where the reader can check a statement. It does not say that a person has checked it: the rows of the new sheet
  are not judged yet.
- The number rule reads numbers, dates and position numbers. A passage that prints all of them can still be about something
  else; it stands beside the amendment row, never in its place.
- The product adds no passage the model did not cite. A code-confirmed statement can therefore stand on the amendment alone
  although a passage with its numbers exists.
- `judge_questions.sheet` still prints «keine Passage zitiert» for a statement without a citation. It belongs to the running
  evaluation of the second judge and stays until that is finished.

## Independent review

One read-only Codex review (`gpt-6.3-astra`, effort `ultra`) of `eba9c3c..24fd935` on a clean clone, the raw logs of the two
sealed sets removed from it. No P0 or P1, four P2 and one P3; no recorded decision, count or judge-v2 figure was disputed. Each
was reproduced, the first three only with an altered input:

| Finding | Outcome |
| --- | --- |
| P2: a statement that cites only a passage the model was not given could be withheld for another reason | corrected: no checkable place is the reason, with or without judges. Without its amendment row a statement that cites nothing is withheld as `uncited`: Erhan's brief for this ticket says so, the issue does not |
| P2: a supplied ID without a record stopped the gate with a `KeyError` | corrected: it is no passage to any check |
| P2: the console took an anchor whose page field is absent for a place | corrected |
| P2: the replay read run `15b72af2`, which ran without judges, as if its judges had failed | corrected: all seven live runs of 15 December decide as they did when they ran; the counts above did not change |
| P3: the table called the gate replay "with and without judges" | corrected: both live runs are read with their verdicts |

The one recheck of the correction (`24fd935..37767da`, same model and effort) has no finding.

The four live runs ran before this correction. Read with the corrected gate in the session, their local records gave the same
decisions, citations and places for every statement. The repository cannot show this: it holds only the summary without wording.

## Rerun

```bash
export UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv"
RUN="uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python"
git show eba9c3c:tools/commentary_rag/answer_gate.py > "$TMPDIR/answer_gate_v2.py"
$RUN tools/commentary_rag/place_replay.py --against "$TMPDIR/answer_gate_v2.py"
$RUN tools/commentary_rag/facts_runs.py places
$RUN tools/commentary_rag/facts_runs.py sheet
$RUN -m pytest tools/commentary_rag -q
(cd apps/tarifguard && npm run lint && npm run build && npm test)
```

All are offline and call no model. In zsh, write `${=RUN}` for `$RUN`.
