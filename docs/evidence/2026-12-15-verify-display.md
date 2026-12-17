# Change Analyst: only confirmed statements reach the user

> **Note of 17 December 2026 (#204).** This page and its report files were measured with `brief-confirmation/3` and stay as they were. Since
> `brief-confirmation/4` the code confirms no entry into force, so a rerun gives other figures: they stand, with each difference, in
> [2026-12-17-confirm-strict](2026-12-17-confirm-strict.md). `claim_calibration.py report --gate` now writes into the folder or file
> given with `--write` and refuses the files of this page; the commands that work are in that page's rerun section.

<!-- end of the note of #204 -->

Record of 2026-12-15, issue #182. Before this change, an answer of the Change Analyst reached the API and the console
with every statement the checks had not withheld, and the withheld ones could be read there too. In live run 2 of
14 December, 8 of 14 statements were shown struck through or as "not confirmed", one of them misleading. Without a judge
key every statement that passed the code checks was shown as the answer. Erhan's decision of 15 December: a statement
that is not confirmed is not shown on any model, and its wording stays in the run record.

**Development measurement, not an evaluation result.** The replays and the calibration set are the development data of
14 December. No holdout, no frozen Z4 question and no 2027 material was opened. The judges, their thresholds, the strict
policy and the judges' wording (SHA-256 `700830ab…9ce9`) are unchanged.

## Result in short

- **The console starts with the official change**, from the brief and not from a model: "Position 4700.00, Taxpunkte 21.6 →
  16.6, gültig ab 1. Juli 2026", with a button that opens page 25 of the amendment. It was there in all 7 live runs.
- **Live, Claude route, three runs:** 7 of 11, 7 of 10 and 7 of 11 statements released. **Live, local route, three runs:**
  1 of 3 each time; the three answers are word for word the same. Without judge keys: 0 of 3.
- **No live run released the model's own sentence on 21.6 → 16.6 through the code.** Each time it carried something the
  brief does not verify ("hat das EDI ... gesenkt", "Die Passagen bestätigen das"), and one judge did not confirm it. The
  official line shows the fact in every run, and each Claude run released another statement that names the step.
- **Calibration set, read back offline:** 79 of 146 true statements released (54 %), 0 of 13 false in a detail and 0 of 7
  false. The target of 99 of 146 is **not reached**. 24 of the missing 67 are missing-evidence entries, which are never released.
- **S4, Erhan's blind judgement:** 22 of 25 statements supported, 3 partly, 0 unsupported. Both judges had confirmed the three
  that say more than the commentary. See [S4](#s4-erhans-blind-judgement).
- **Independent review:** every P1 of the code confirmation and the number guard is fixed, and the last recheck found no P1.
  Two P2 on the number guard are open ([#185](https://github.com/erhanuenlue/tarifhub/issues/185)); neither form occurs in the recorded runs. See [Independent review](#independent-review).

## What changed

| Part | File | What it does |
| --- | --- | --- |
| Code confirmation | `tools/commentary_rag/brief_confirmation.py` | confirms a claim only when every sentence of it has one of a few fixed forms and every position, step and date in it is a fact of the brief whose step the official amendment confirms |
| Number guard | `tools/commentary_rag/number_guard.py` | every number of a statement must stand in its cited passages, with the table header the model saw, or in the officially confirmed brief; confirms nothing itself |
| Release gate | `tools/commentary_rag/answer_gate.py` | the one function that decides what the API sends; without judges only code-confirmed claims |
| Answer check | `tools/commentary_rag/product_evidence.py` | a "Begründung" given for one position only from sections devoted to other positions is withheld; a change without official confirmation is no longer called "verifiziert" |
| Console | `apps/tarifguard/components/analyst/AgentPanel.tsx` | the official line first, released statements with their original numbers, "Nicht übernommen" without wording |
| Replay | `tools/commentary_rag/gate_replay.py` | reads recorded runs and the calibration set back through the gate, offline, and writes the console's mock answers |

The contract of the response is in the addendum of 2026-12-15 to [ADR-030](../adr/030-change-analyst-api.md).

## Live runs

Native start, revision `056ee2b`, both judges on, through the console, 15 December 2026.

| Route, run | Run ID | Released | Not released | Official line | Core fact confirmed by the code | Model, USD | Judges, USD (luna + astra) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude 1 | `ca-20261215T150631Z-39b2b1c7` | 7 of 11: 2, 3, 4, 5, 6, 9, 10 | 1, 7, 8, 11 | yes | no | 0.1138 | 0.0022 + 0.0665 |
| Claude 2 | `ca-20261215T150714Z-ce3384a0` | 7 of 10: 2 to 8 | 1, 9, 10 | yes | no | 0.1195 | 0.0020 + 0.0636 |
| Claude 3 | `ca-20261215T150753Z-b108f529` | 7 of 11: 3 to 7, 10, 11 | 1, 2, 8, 9 | yes | no | 0.1168 | 0.0023 + 0.0687 |
| Local 1 | `ca-20261215T150429Z-bcf4ec39` | 1 of 3: 2 | 1, 3 | yes | no | 0 | 0.0009 + 0.0320 |
| Local 2 | `ca-20261215T150513Z-f6169b4b` | 1 of 3: 2 | 1, 3 | yes | no | 0 | 0.0009 + 0.0320 |
| Local 3 | `ca-20261215T150539Z-02f67c44` | 1 of 3: 2 | 1, 3 | yes | no | 0 | 0.0009 + 0.0320 |
| Local, no judge key | `ca-20261215T150903Z-15b72af2` | 0 of 3 | 1, 2, 3 | yes | no | 0 | none |

Each answer also listed 5 missing-evidence entries: counted, not shown. Cost calculated from the tokens: Claude route
USD 0.5554 (model 0.3501, judges 0.2054), local route USD 0.0987 (judges only), together USD 0.65 of the 25 allowed.

![LIVE, Claude route, run 1](2026-12-15-verify-display/live/live-claude-4700-1.png)

![LIVE, local route, run 1](2026-12-15-verify-display/live/live-local-4700-1.png)

Why the model's own core sentence was not taken over: in Claude run 1 it also says where the changes are documented, in
run 2 it speaks about "Ihrem Brief" and what the passages confirm, in run 3 it says who decided ("hat das EDI"). The brief
verifies none of these. No form was added for these runs. In the local runs the sentence adds the wrong
reason (the one of 1368.00) and is withheld.

What the API sent is in `2026-12-15-verify-display/live/responses.json`. The raw answers, every verdict with its judge and
probability, and the gate's decisions are in `live/protocols.json` beside it.

## S4: Erhan's blind judgement

On 15 December Erhan judged all 25 statements of the sheet blind: the 24 shown live and statement 10 of run 1 of
14 December. The files are kept unchanged: the [judged sheet](2026-12-15-verify-display/s4-pruefblatt-bewertet.md)
and the [comparison with the full BAG commentary](2026-12-15-verify-display/s4-pruefblatt-BAG-Abgleich.md). The verdicts are also in
the last column of the [review sheet](2026-12-15-verify-display/s4-pruefblatt.md).

| Route | Statements | Supported | Partly | Unsupported |
| --- | --- | --- | --- | --- |
| Claude, three runs | 21 | 18 | 3 | 0 |
| Local, three runs | 3 | 3 | 0 | 0 |
| Claude, 14 December | 1 | 1 | 0 | 0 |
| **All** | **25** | **22** | **3** | **0** |

The verdict counts the full commentary. Against the cited passage alone, the three local statements (word for word the same) are
partly supported too: they cite page 4, which names CHF 10 as an example ("etwa mittels"), and page 6 states it outright. So the
cited passage alone carries 19 of 25.

**For Z5: the evaluator accepted imprecise statements.** 3 of the 25 statements are only partly supported, and both judges had
confirmed all three. Each one generalises beyond its passage:

| Statement | What it says too much | Commentary |
| --- | --- | --- |
| Claude run 1, Aussage 10 | treats a missing surname and one not yet final as the same | page 6 |
| Claude run 3, Aussage 3 | drops the restriction to payments in connection with laboratory analyses | page 4 |
| Claude run 3, Aussage 11 | makes falling birth numbers a reason for more administrative effort; the commentary says they raise the cost per analysis | page 6 |

The numbers in all three are right, so no code check of this ticket can catch them. They are open for the ticket "Prüfer v2"
([#184](https://github.com/erhanuenlue/tarifhub/issues/184)). The session's [own reading](2026-12-15-verify-display/s4-vorpruefung-session.md)
had marked only one of the three.

## The two live runs of 14 December, read back offline

| Run | Released | Not released |
| --- | --- | --- |
| 1, `ca-20261214T232005Z-4275a8a6` | 1 to 6, 9 and 10, all by the judges | 7, 8 (judges disagree), 11 (no passage carries it), 5 missing-evidence entries |
| 2, `ca-20261214T232220Z-a8be2e43` | 1 by the brief (page 25); 3, 4, 6, 7, 9 by the judges | 2 (no passage carries it), 5, 8, 10 (judges disagree), 4 missing-evidence entries |

This is what the ticket expected. Statement 10 of run 1 repeats the reasoning with falling birth rates that the judges split
on in run 2; here both confirm it, so the gate releases it. Erhan judged it supported ([S4](#s4-erhans-blind-judgement)).

## The calibration set, read back offline

The 166 labelled statements that the local-model comparison showed (174 with the ones it withheld), with the recorded
verdicts. T is true, D false in a detail, F false.

| Half | T released | by judges / by the brief | T not confirmed | T missing-evidence entries | D released | F released |
| --- | --- | --- | --- | --- | --- | --- |
| first | 41 of 71 | 23 / 18 | 23 | 7 | 0 of 6 | 0 of 2 |
| second | 38 of 75 | 24 / 14 | 20 | 17 | 0 of 7 | 0 of 5 |
| both | **79 of 146** | 47 / 32 | 43 | 24 | **0 of 13** | **0 of 7** |

- Before this ticket 75 of the 146 were confirmed. 12 of those were missing-evidence entries and are no longer shown, and
  16 claims no judge pair confirmed are now confirmed by the code.
- Over all 174 statements 45 true claims are not released: 22 judges disagree, 21 no passage carries it, 2 code checks.
- The number guard held back no statement of this set: no true one lost, no false one caught.
- **`cc05fe`**, the one statement both judges wrongly confirmed (the reason of 1368.00 given for 4700.00), is now withheld by
  the reason rule in `product_evidence.py`. Neither the code confirmation (the sentence has none of the fixed forms) nor the guard (its numbers
  stand in the passage) catches it. Over 82 recorded runs with 494 claims the rule withholds 7. All 7 give the reason of
  1368.00 for 4700.00. The rule was written after seeing `cc05fe`, so this is no independent test.

### Changed numbers

Mutations of the 94 released claims of both replays and the calibration set:

| Class | Caught | What it is |
| --- | --- | --- |
| 1 | 167 of 167 | a number changed to one that stands neither in the cited passages nor in the brief |
| 2 | 34 of 958 | a number swapped with another one of the same passages or brief |

Class 2 is the error the development data really contains, and the guard does not see it: **only the judges cover it.**
Every number of every released statement is accounted for (94 claims, 0 gaps).

### Positions beyond 4700.00

Claims built from the briefs of 1006.00, 1245.00, 1749.00 and 3396.00 (July 2026, not sealed): 12 of 12 true fact-only
claims confirmed with the right amendment page (4, 7, 20, 24), 40 of 40 changed ones refused.

## Tests

| Check | Result |
| --- | --- |
| New tests on 6488f1f (Python) | 12 failed, as they should |
| New browser spec on the console of 6488f1f | 4 of 4 failed, as they should |
| `python -m pytest tools/commentary_rag` | 2635 passed |
| Console: `vitest`, `tsc`, lint, build | 124 passed, clean |
| Playwright, offline | 75 passed, 1 skipped (the arc42 screenshot capture, off by default) |
| API: no 20 characters in a row of a statement that was not released | passes on the fresh run; the brief, the only route that serves an earlier recorded answer, sends its counts and no wording |
| Facts beside the question, recorded runs of 13 and 14 December | 159 of 159 unchanged byte for byte |

Mock pictures: [with judges](2026-12-15-verify-display/mock/mock-gate-4700.png),
[amendment page 25](2026-12-15-verify-display/mock/mock-gate-amendment-p25.png),
[without judges](2026-12-15-verify-display/mock/mock-gate-no-judges.png),
[nothing released](2026-12-15-verify-display/mock/mock-gate-nothing.png).

### Changed assertions of older specs

| Spec | Before | Now | Why |
| --- | --- | --- | --- |
| `e2e/change-analyst.spec.ts`, 6107.35 | 2 statements withheld with their wording, 2 shown | 0 of 4 released, four reasons, no wording | two contradict the brief, two cite no passage; wording leaves the API no more |
| same, effective date | the struck-through sentences with both dates | reasons only; "1. Januar 2026" is nowhere | the wrong date is wording of a withheld statement |
| same, 6107.35 on the AI surface | withheld wording stands on a labelled AI surface | no such wording in the page's HTML | there is no wording left to label |
| same, ad-hoc brief | the recorded answer's statements | official lines, 0 of 3, the notice | that answer had no source check |
| same, 1368.00 | the model's query and what it says it seeks | the query only | "seeking" is a sentence no check reads |
| `e2e/claude-route.spec.ts` | one mark per statement, also for missing evidence; "Status" | who confirmed, "N von M", a count | new contract |
| `e2e-live/claude-route.live.spec.ts` | marks of every statement | the official line, released marks, reasons, both routes | new contract |

## How to run it again

```bash
# Offline: the replays, the calibration set and the mutations
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai --extra dev --extra trace python tools/commentary_rag/claim_calibration.py report --gate
# Offline: the console with the gated run
(cd apps/tarifguard && npx playwright test e2e/release-gate.spec.ts)
# Live and paid, against the native start of docs/agents/change-analyst.md (API with the judges' key)
(cd apps/tarifguard && ANALYST_E2E_ROUTE=local ANALYST_E2E_RUNS=3 ANALYST_E2E_URL=http://127.0.0.1:3000 \
  ANALYST_E2E_SHOTS=test-results/live npx playwright test -c playwright.analyst.config.ts e2e-live/claude-route.live.spec.ts)
```

## Open, not fixed here

- True statements that stay out: 43 of 146 that the judges do not all confirm.
- Footnote 1 of section 2.3 is glued into passage `p4/s2.4/3-5`, and the neighbours `p5/s2.4/3` and `p7/s2.5/1` are not
  supplied: ticket "Passagen".
- The judges confirm statements that generalise beyond their passage, a statement of several sentences is judged once, and a
  reason joined to the wrong fact can pass both judges: ticket "Prüfer v2", [#184](https://github.com/erhanuenlue/tarifhub/issues/184).
- Negations in other words and steps "pro Tag" are not read by the code.
- README and ADR-036 have sentences that go beyond what Z4 measured.
- The Z6 notebook prints no wording of a statement that was not released. Its cell 27 reads the model's `status`, which the
  API no longer sends: after a new export of `agent-run.json` that cell needs a change.
- A model's search terms are still shown, on the AI surface. In 36 recorded runs with such a search, 5 shared 20 characters
  with a statement beyond the public text, mostly the position with its designation.

## Independent review

Codex, model `gpt-6.3-astra`, effort `ultra`, read-only, on a clean checkout, nothing uncommitted in any run:

| Run | Diff | Result |
| --- | --- | --- |
| ticket | `6488f1f..d61fae8` | 5 findings: 3 fixed, 2 decided as they are |
| recheck of the first correction | `d61fae8..1106171` | 8 findings, 4 of them P1: all fixed in the second correction, which Erhan ordered |
| recheck of the second correction | `1106171..22b81bc` | no P1, 2 P2 open as [#185](https://github.com/erhanuenlue/tarifhub/issues/185) |

**What the second correction changes.** The code used to accept any combination of listed words around true facts. Now each
sentence of a claim must match one of a few fixed forms from its first word to its last, with slots for position,
designation, step, difference, date and edition. Any other sentence is left to the judges. Every reproduction was a failing
test first (28 tests red before, green after).

| Finding of the first recheck | Example | Now |
| --- | --- | --- |
| P1 an effect of one step on another | "4700.00 sinkt von 21,6 TP auf 16,6 TP und erhöht den Tarif der Position 1368.00 ..." | not confirmed |
| P1 a position related to itself | "Die Position 1368.00 für die Position 1368.00 wird ... geändert" | not confirmed |
| P1 designations swapped between commas | "4700.00, das Neugeborenen-Screening, und 1368.00, die Auftragstaxe, werden ... geändert" | not confirmed |
| P1 a minus directly after the currency | "CHF−5" | read as minus 5 |
| P2 a negative amount read as a position number | "CHF −4700.00" | read as an amount |
| P2 three true forms refused | "in der Ausgabe 2026-07-01", "von 4700.00 und von 1368.00", "Bei Position 4700.00 wird die Auftragstaxe ..." | confirmed again, so they cost no statement |

**What it costs: nothing in the recorded data.** Of 635 recorded claims the code confirmed 57 before and confirms the same 57
now. The calibration set still has 79 of 146 true statements released and no false one. All seven live runs show the same
statements, word for word, as the API sent them, so the review sheet is unchanged and no new paid run was needed.

**A check beyond the findings:** 52,920 changed versions of the true test sentences (a part left out, doubled, exchanged, or two
sentences joined). The code still confirms 478 of them. By my reading these are all true, most of them spelling variants. This
was a one-off script of the session and is not in the repository.

**Open, sorted by Erhan as one later issue ([#185](https://github.com/erhanuenlue/tarifhub/issues/185); both P2, reproduced on the real module):**

| Finding | Example | Effect |
| --- | --- | --- |
| a range with spaces is read as a minus | passage "8 – 10", statement "−10" | the guard accepts −10; a statement "8 – 10" for a passage "8-10" is held back |
| a list dash on the line after a currency is read as a minus | "Beträge in CHF", next line "- 4700.00 Auftragstaxe" | the guard accepts "CHF −4700" |

Both come from reading a spaced minus as a minus. The guard alone releases nothing: all judges would have to confirm such a
statement too. Neither form occurs in the 24 passages and 678 claims of the recorded runs.

**Decided, not changed:**

- "Laut Kommentar der Ausgabe 2026-07-01 ..." is confirmed by the code when the commentary prints the step: acceptance check 1
  of the ticket asks for it.
- The number guard applies to statements that would be released. One the judges did not confirm keeps the judges' reason, and the
  run record holds the missing number.

The live runs used revision `056ee2b`, before both corrections. Read back offline through the corrected gate, all seven runs give
the same decision for every statement.
