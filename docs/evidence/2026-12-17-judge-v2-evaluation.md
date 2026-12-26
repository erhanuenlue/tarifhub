# Change Analyst: the second judge on Erhan's two sheets

> **Note of 17 December 2026 (#204).** This page and its report files were measured with `brief-confirmation/3` and stay as they were. Since
> `brief-confirmation/4` the code confirms no entry into force, so a rerun gives other figures: they stand, with each difference, in
> [2026-12-17-confirm-strict](2026-12-17-confirm-strict.md). `judge_eval.py tables`, `judge_effort.py`, `judge_decision.py` and `second_check_replay.py` now write into the folder or file
> given with `--write` and refuse the files of this page; the commands that work are in that page's rerun section.
>
> **Note of 23 December 2026: Erhan has judged the fresh live statements this page calls unjudged** ([filled copy](2026-12-17-judge-v2-evaluation/live/blind-sheet-erhan.md)).
> Released although not fully supported: 0 of 21 (Claude 0 of 15, local 0 of 6). Withheld although fully supported: 8 of 11 (Claude 4 of 5, local
> 4 of 6). So the gate of that day let no flaw through in these six runs, and most of what it held back was supported. The second check withheld
> 1 of the 17 it was asked about, and that one is fully supported. Tables, both checks apart, examples and limits: entry 25 of [his ratings](human-ratings.md)
> (in German). No new test of the five rules, no rule moved, no replacement for the sheet of [#202](https://github.com/erhanuenlue/tarifhub/issues/202). Added on 24 December 2026: that sheet has been judged, on statements of the local route's new model, and there V1b fails rule 4 (it released 2, 1 and 2 of the 7 statements that the source check had let through and Erhan found only partly supported, in three passes) and holds rule 5 (0 of 33 «belegt» withheld in each), see [the page of 24 December](2026-12-24-local-model-switch.md). Added on 26 December 2026, on «Result in short»: on each of Erhan's sheets S2 and S3 by itself, and on each route, the four variants V1a to V2b are at most 3 statements apart in any cell of the table by statement (5 of 58 where rule 5 is read over both sheets together), and differences this small are not interpreted since he judged 32 statements a second time and 9 verdicts fell differently ([40 sentences, in German](2026-12-26-forty-sentences/README.md)): V1b was chosen because it alone fails none of the five rules, not for these margins.

<!-- end of the note of #204 -->

Record of 2026-12-17, issue [#184](https://github.com/erhanuenlue/tarifhub/issues/184), second ticket, on main `19a7038`. The
[first ticket](2026-12-16-judge-v2.md) measured four variants of a second, semantic judge and sealed two sheets of statements
until Erhan had judged them. This page opens them.

**Development measurement, not an evaluation result.** Only the commentaries of 2026-01-01 and 2026-07-01 were used. Nothing of
Z4, the holdout or the 2027 material was opened. No model was called for this evaluation: every figure down to
[Technical acceptance](#technical-acceptance) is **REPLAY**, computed offline from the LIVE answers of the first ticket.

Three results are kept apart: what the rules say about a variant ([model evaluation](#model-evaluation)), whether the product
reproduces the measured decisions ([technical acceptance](#technical-acceptance)), and which mode Erhan authorised per route
([product decision](#product-decision)).

## Result in short

- **One variant fails no rule: V1b** (gpt-6.3-astra, effort high, source sentence and check points). On the Claude route it passed
  all five. On the local route it passed rules 1 to 3, and rules 4 and 5 cannot be read there.
- **V1b stands on the limit of rule 5:** 3 of 31 «belegt» withheld on S2 where 3 are allowed, 2 of 27 on S3 where 2 are allowed.
- **What the product would gain is uneven.** On top of today's gate V1b blocks, in every pass, the 3 «teilweise» statements of the
  Claude route on S2, none of the 2 on S3 that it is asked about, and all 6 of the local route on S3.
- **What it would cost:** 3 / 3 / 1 of the 31 «belegt» statements today's gate shows on S2 and 1 of 22 on S3 (Claude), none on the
  local route. In the answer on 1012.00 and 1745.00 the lost one (row 4) is the last statement shown that gives the date the change
  takes effect.
- **As built, on top of today's gate, more «belegt» is missing than the rule reads:** on S3 today's gate already withholds 5 of the 27
  on the Claude route, with V1b it is 6. The rule reads the variant's own decision (2 of 27), as the plan fixed it.

The two other results, under their own headings:

- **Technical acceptance:** the product reproduces all 666 measured decisions of V1b (REPLAY), withholds on every error tried (MOCK), and in
  eight runs (LIVE) asked the second judge 34 times on both routes without a failed call.
- **Product decision:** «enforced» on both routes, on the local route as Erhan's decision under scientific uncertainty.

## What was judged

| Set | Rows | belegt | teilweise | unbelegt | Put to a variant |
| --- | --- | --- | --- | --- | --- |
| S2, the released statements of #190 | 45 | 40 | 3 (rows 1, 5, 14) | 2 (rows 21, 42) | 43 |
| S3, every statement of five new questions | 60 | 32 | 20 | 8 | 58 |

| Set | Route | Rows | belegt | teilweise | unbelegt | With a citation: belegt, teilweise, unbelegt |
| --- | --- | --- | --- | --- | --- | --- |
| S2 | Claude | 35 | 31 | 3 | 1 | 31, 3, 0 |
| S2 | Local | 12 | 11 | 0 | 1 | 11, 0, 0 |
| S3 | Claude | 36 | 27 | 5 | 4 | 27, 5, 2 |
| S3 | Local | 26 | 5 | 15 | 6 | 5, 15, 6 |

Rows 7 and 43 of S2 and rows 32 and 51 of S3 stand on both routes, so the routes add up to more than the sheets.

- **The sheets.** `judge_eval.py labels` read Erhan's [filled-in S2 sheet](2026-12-16-judge-v2/erhan/facts-guard-mixed-erhan-final.md)
  and his [S3 sheet, version V1](2026-12-16-judge-v2/erhan/blind-sheet-new-questions-erhan-v1.md). Both are row by row the sheets
  of the repository ([comparison](2026-12-16-judge-v2/erhan/ABGLEICH.md)).
- **How S2 was judged.** Without knowledge of the judges' verdicts. Erhan first judged the sheet that shows route and question, the
  mixed sheet came after. His second pass on the same day agreed in 44 of 45 rows (the other is row 1, he decided «teilweise»).
  That is agreement with himself, not a second person.
- **What counts for S3.** Only V1, judged against the cited passages alone. V3 (42, 17, 1), judged against the originals of the BAG, is
  error analysis: it shows how often a statement is true while its citation does not carry it. V4 holds his corrected reference
  texts. It is never counted as model output.
- **Four rows cite no passage:** 21 and 42 of S2, 49 and 60 of S3. Their «unbelegt» means «no passage cited», not «wrong»: Erhan
  confirmed all four at the originals. No variant was asked about them.
- **Two rows the judge is never asked about in the product:** rows 32 and 51 of S3, the tax-point steps of 1374.00 and 3396.00. The code
  confirmed them on the amendment, and they cite a commentary passage that does not print their numbers: «unbelegt» in V1 against
  that passage, «belegt» in V3 against the originals. Since [#194](2026-12-16-source-place.md) the product no longer shows that
  passage beside them (two dropped citations each in `ca-20261216T103604Z-e19167ce` and `ca-20261216T103939Z-140b31a2`). V1's
  «unbelegt» there judges a place the product no longer shows. It is no fault of a variant, and the labels stay as Erhan gave them.

## Model evaluation

The rules are those of the [measurement plan](2026-12-16-judge-v2/measurement-plan.md), fixed before the first measured call, as
`judge_eval.py` computes them. They are read from the variant's **own** decision, and each has to hold in every pass. No threshold,
denominator, reading, pass or statement set was changed. Three values in a cell are the three passes, one value is the same in all.

**The order of selection** was fixed by Erhan on 16 December, before the measurement, in section 7.6 of the planning report. It
stands in no file of this repository: among the variants that fail no rule, first the fewest false releases on the labelled sheets,
then the fewest false withholdings, then the higher stability, then the shorter wait, on a tie the simpler variant. It had nothing
to order here: only V1b fails no rule.

<!-- tables rules -->

**Rules 1 to 3, the same on both routes (S1), own decision**

| Variant | 1: originals and corrected texts withheld | 2: omissions withheld | 3: local sentence withheld |
| --- | --- | --- | --- |
| V0 | 0 of 6 and 0 of 6: failed | 0 of 7: failed | 0 of 3: failed |
| V1a | 4 / 5 / 4 of 6 and 0 of 6: failed | 7 of 7: passed | 3 of 3: passed |
| V1b | 6 of 6 and 0 of 6: passed | 7 of 7: passed | 3 of 3: passed |
| V2a | 6 of 6 and 0 of 6: passed | 1 of 7: failed | 3 of 3: passed |
| V2b | 6 of 6 and 0 of 6: passed | 6 / 4 / 5 of 7: failed | 3 of 3: passed |

**Rules 4 and 5, Claude route, own decision, and the result over all five**

| Variant | 4: «teilweise» released, S2 | 5: «belegt» withheld, S2 | 5: «belegt» withheld, S3 | All five rules |
| --- | --- | --- | --- | --- |
| V0 | 3 of 3: failed | 1 of 31: passed | 5 of 27: failed | failed rules 1, 2, 3, 4, 5 |
| V1a | 0 of 3: passed | 0 of 31: passed | 1 / 0 / 0 of 27: passed | failed rule 1 |
| V1b | 0 of 3: passed | 3 / 3 / 1 of 31: passed | 2 of 27: passed | passed all five |
| V2a | 0 of 3: passed | 0 of 31: passed | 1 / 1 / 0 of 27: passed | failed rule 2 |
| V2b | 0 of 3: passed | 1 / 2 / 1 of 31: passed | 0 / 0 / 1 of 27: passed | failed rule 2 |

**Rules 4 and 5, Local route, own decision, and the result over all five**

| Variant | 4: «teilweise» released, S2 | 5: «belegt» withheld, S2 | 5: «belegt» withheld, S3 | All five rules |
| --- | --- | --- | --- | --- |
| V0 | 0 statements: not countable | 0 of 11: not readable | 0 of 3 / 0 of 5 / 0 of 5: not readable | failed rules 1, 2, 3 |
| V1a | 0 statements: not countable | 0 of 11: not readable | 0 of 5: not readable | failed rule 1 |
| V1b | 0 statements: not countable | 0 of 11: not readable | 0 of 5: not readable | failed none; rules 4 and 5 not readable |
| V2a | 0 statements: not countable | 0 of 11: not readable | 0 of 5: not readable | failed rule 2 |
| V2b | 0 statements: not countable | 0 of 11: not readable | 0 of 5: not readable | failed rule 2 |

**The other two readings, beside it**

| Variant | Reading | 1 | 2 | 3 | 4, Claude S2 | 5, Claude S2 | 5, Claude S3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | on top | 0 of 6 and 1 of 6: failed | 0 of 7: failed | 0 of 3: failed | 3 of 3: failed | 0 of 31: passed | 5 of 27: failed |
| V1a | on top | 4 / 5 / 4 of 6 and 1 of 6: failed | 7 of 7: passed | 3 of 3: passed | 0 of 3: passed | 0 of 31: passed | 6 / 5 / 5 of 27: failed |
| V1a | in place | 4 / 5 / 4 of 6 and 1 of 6: failed | 7 of 7: passed | 3 of 3: passed | 0 of 3: passed | 0 of 31: passed | 1 / 0 / 0 of 27: passed |
| V1b | on top | 6 of 6 and 1 of 6: passed | 7 of 7: passed | 3 of 3: passed | 0 of 3: passed | 3 / 3 / 1 of 31: passed | 6 of 27: failed |
| V1b | in place | 6 of 6 and 1 of 6: passed | 7 of 7: passed | 3 of 3: passed | 0 of 3: passed | 3 / 3 / 1 of 31: passed | 2 of 27: passed |
| V2a | on top | 6 of 6 and 1 of 6: passed | 1 of 7: failed | 3 of 3: passed | 0 of 3: passed | 0 of 31: passed | 6 / 6 / 5 of 27: failed |
| V2a | in place | 6 of 6 and 1 of 6: passed | 1 of 7: failed | 3 of 3: passed | 0 of 3: passed | 0 of 31: passed | 1 / 1 / 0 of 27: passed |
| V2b | on top | 6 of 6 and 1 of 6: passed | 6 / 4 / 5 of 7: failed | 3 of 3: passed | 0 of 3: passed | 0 / 1 / 0 of 31: passed | 5 / 5 / 6 of 27: failed |
| V2b | in place | 6 of 6 and 1 of 6: passed | 6 / 4 / 5 of 7: failed | 3 of 3: passed | 0 of 3: passed | 0 / 1 / 0 of 31: passed | 0 / 0 / 1 of 27: passed |

**Supplementary lines, no rule**

| Variant | Route | Rule 5 over both sheets together | Rule 4's arithmetic on S3 |
| --- | --- | --- | --- |
| V0 | Claude | 6 of 58 withheld | 2 of 3 / 2 of 5 / 2 of 5 released |
| V0 | Local | 0 of 14 / 0 of 16 / 0 of 16 withheld | 6 of 13 / 7 of 15 / 7 of 15 released |
| V1a | Claude | 1 / 0 / 0 of 58 withheld | 2 of 5 released |
| V1a | Local | 0 of 16 withheld | 0 of 15 released |
| V1b | Claude | 5 / 5 / 3 of 58 withheld | 2 of 5 released |
| V1b | Local | 0 of 16 withheld | 1 / 1 / 0 of 15 released |
| V2a | Claude | 1 / 1 / 0 of 58 withheld | 2 of 5 released |
| V2a | Local | 0 of 16 withheld | 0 / 0 / 1 of 15 released |
| V2b | Claude | 1 / 2 / 2 of 58 withheld | 2 of 5 released |
| V2b | Local | 0 of 16 withheld | 0 / 1 / 0 of 15 released |

<!-- end -->

**What cannot be read is not met.** Rule 5 is read from 20 «belegt» statements per route on. The local route has 11 on S2 and 5 on
S3, together 16. Rule 4 has no «teilweise» statement of the local route on S2. The [generated table](2026-12-16-judge-v2/tables-s2.md)
prints «yes» there and `tables-s2.json` holds `true`, because 0 of 0 is not more than a quarter. This page counts it as not countable
(0 statements) and no decision rests on that «yes». The generated tables stay as the frozen code of the measurement writes them; for
rule 5 the table of S3 also prints only the first pass's denominator of V0 on the local route (0 of 3, then 0 of 5 and 0 of 5).

### Statement level

In short, by the own decision. Every reading, the causes, the diagnosis in three classes, the quotes, form b's contradictions, the
objections to code-confirmed statements, the six fixed pairs, cost and latency stand in the generated tables of
[S2](2026-12-16-judge-v2/tables-s2.md) and [S3](2026-12-16-judge-v2/tables-s3.md).

**S2 holds only statements V0 had released in their live runs.** Its false releases are therefore high there and its false
withholdings low by the way the sheet was made: V0's figures on S2 are no estimate of how often it errs, and no fair comparison with
a variant. For V0 the column "Without a usable verdict" counts the statements on which one of its two judges gave none. A statement
its code checks withheld in the live run was put to no judge in pass 1, so V0's denominators are smaller there.

**A statement without a citation has no own decision** (measurement plan), so V0 is read here over the statements that cite a passage,
like the variants. The generated tables count the four others for V0 as well (rows 21 and 42 of S2, 49 and 60 of S3) and therefore print
3 of 4, 1 of 1 and, in passes 2 and 3 of S3, 2 of 9. No rule reads these figures.

<!-- tables statements -->

| Set | Route | Variant | False releases | False withholdings | Same decision in all passes | Without a usable verdict | Withheld for a quote |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S2 | Claude | V0 | 3 of 3 | 1 of 31 (1 to 16 %) | 34 of 34 (90 to 100 %) | 0 | no quotes |
| S2 | Claude | V1a | 0 of 3 | 0 of 31 (0 to 11 %) | 34 of 34 (90 to 100 %) | 0 | 0 |
| S2 | Claude | V1b | 0 of 3 | 3 / 3 / 1 of 31 (3 to 25 / 3 to 25 / 1 to 16 %) | 31 of 34 (77 to 97 %) | 0 | 0 |
| S2 | Claude | V2a | 0 of 3 | 0 of 31 (0 to 11 %) | 34 of 34 (90 to 100 %) | 0 | 0 |
| S2 | Claude | V2b | 0 of 3 | 1 / 2 / 1 of 31 (1 to 16 / 2 to 21 / 1 to 16 %) | 33 of 34 (85 to 99 %) | 0 | 0 |
| S2 | Local | V0 | 0 of 0 | 0 of 11 | 11 of 11 | 0 | no quotes |
| S2 | Local | V1a | 0 of 0 | 0 of 11 | 11 of 11 | 0 | 0 |
| S2 | Local | V1b | 0 of 0 | 0 of 11 | 11 of 11 | 0 | 0 |
| S2 | Local | V2a | 0 of 0 | 0 of 11 | 11 of 11 | 0 | 0 |
| S2 | Local | V2b | 0 of 0 | 0 of 11 | 11 of 11 | 0 | 0 |
| S3 | Claude | V0 | 2 of 5 / 2 of 7 / 2 of 7 | 5 of 27 (8 to 37 %) | 32 of 32 (89 to 100 %) | 0 | no quotes |
| S3 | Claude | V1a | 2 of 7 | 1 / 0 / 0 of 27 (1 to 18 / 0 to 12 / 0 to 12 %) | 33 of 34 (85 to 99 %) | 0 | 0 |
| S3 | Claude | V1b | 2 of 7 | 2 of 27 (2 to 23 %) | 34 of 34 (90 to 100 %) | 0 | 0 |
| S3 | Claude | V2a | 2 of 7 | 1 / 1 / 0 of 27 (1 to 18 / 1 to 18 / 0 to 12 %) | 33 of 34 (85 to 99 %) | 0 | 0 |
| S3 | Claude | V2b | 2 of 7 | 0 / 0 / 1 of 27 (0 to 12 / 0 to 12 / 1 to 18 %) | 33 of 34 (85 to 99 %) | 0 | 0 |
| S3 | Local | V0 | 6 of 17 / 7 of 21 (17 to 55 %) / 7 of 21 (17 to 55 %) | 0 of 3 / 0 of 5 / 0 of 5 | 20 of 20 (84 to 100 %) | 0 | no quotes |
| S3 | Local | V1a | 0 of 21 (0 to 15 %) | 0 of 5 | 26 of 26 (87 to 100 %) | 0 | 1 |
| S3 | Local | V1b | 1 / 1 / 0 of 21 (1 to 23 / 1 to 23 / 0 to 15 %) | 0 of 5 | 25 of 26 (81 to 99 %) | 0 | 0 / 0 / 1 |
| S3 | Local | V2a | 0 / 0 / 1 of 21 (0 to 15 / 0 to 15 / 1 to 23 %) | 0 of 5 | 25 of 26 (81 to 99 %) | 0 | 1 / 1 / 0 |
| S3 | Local | V2b | 0 / 1 / 0 of 21 (0 to 15 / 1 to 23 / 0 to 15 %) | 0 of 5 | 25 of 26 (81 to 99 %) | 0 | 1 / 0 / 1 |

<!-- end -->

### Answer level: what a reader of S3 is shown

Ten answers, five per route. Retention is the share of the generated «belegt» statements that is shown. V0 is the gate as it is.

<!-- tables answers -->

**Per answer, summed over the route**

| Variant | Reading | Route | answers | statements | shown partly | shown false | answers without supported | answers with nothing shown | retention |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | on top | Claude | 5 | 36 | 2 | 2 | 1 | 1 | 22 of 27 |
| V0 | on top | Local | 5 | 27 | 6 | 2 | 1 | 2 | 4 of 6 |
| V1a | on top | Claude | 5 | 36 | 2 | 2 | 1 | 1 | 21 / 22 / 22 of 27 |
| V1a | on top | Local | 5 | 27 | 0 | 2 | 1 | 2 | 4 of 6 |
| V1a | in place | Claude | 5 | 36 | 2 | 2 | 1 | 1 | 26 / 27 / 27 of 27 |
| V1a | in place | Local | 5 | 27 | 0 | 2 | 1 | 2 | 4 of 6 |
| V1b | on top | Claude | 5 | 36 | 2 | 2 | 1 | 1 | 21 of 27 |
| V1b | on top | Local | 5 | 27 | 0 | 2 | 1 | 2 | 4 of 6 |
| V1b | in place | Claude | 5 | 36 | 2 | 2 | 1 | 1 | 25 of 27 |
| V1b | in place | Local | 5 | 27 | 0 | 2 | 1 | 2 | 4 of 6 |
| V2a | on top | Claude | 5 | 36 | 2 | 2 | 1 | 1 | 21 / 21 / 22 of 27 |
| V2a | on top | Local | 5 | 27 | 0 | 2 | 1 | 2 | 4 of 6 |
| V2a | in place | Claude | 5 | 36 | 2 | 2 | 1 | 1 | 26 / 26 / 27 of 27 |
| V2a | in place | Local | 5 | 27 | 0 | 2 | 1 | 2 | 4 of 6 |
| V2b | on top | Claude | 5 | 36 | 2 | 2 | 1 | 1 | 22 / 22 / 21 of 27 |
| V2b | on top | Local | 5 | 27 | 0 | 2 | 1 | 2 | 4 of 6 |
| V2b | in place | Claude | 5 | 36 | 2 | 2 | 1 | 1 | 27 / 27 / 26 of 27 |
| V2b | in place | Local | 5 | 27 | 0 | 2 | 1 | 2 | 4 of 6 |

**«unbelegt» statements shown, with their rows, and without rows 32, 49, 51 and 60**

| Variant | Reading | Route | Shown | Without the four rows |
| --- | --- | --- | --- | --- |
| V0 | on top | Claude | 2 (rows 32, 51) | 0 |
| V0 | on top | Local | 2 (rows 32, 51) | 0 |
| V1a | on top | Claude | 2 (rows 32, 51) | 0 |
| V1a | on top | Local | 2 (rows 32, 51) | 0 |
| V1a | in place | Claude | 2 (rows 32, 51) | 0 |
| V1a | in place | Local | 2 (rows 32, 51) | 0 |
| V1b | on top | Claude | 2 (rows 32, 51) | 0 |
| V1b | on top | Local | 2 (rows 32, 51) | 0 |
| V1b | in place | Claude | 2 (rows 32, 51) | 0 |
| V1b | in place | Local | 2 (rows 32, 51) | 0 |
| V2a | on top | Claude | 2 (rows 32, 51) | 0 |
| V2a | on top | Local | 2 (rows 32, 51) | 0 |
| V2a | in place | Claude | 2 (rows 32, 51) | 0 |
| V2a | in place | Local | 2 (rows 32, 51) | 0 |
| V2b | on top | Claude | 2 (rows 32, 51) | 0 |
| V2b | on top | Local | 2 (rows 32, 51) | 0 |
| V2b | in place | Claude | 2 (rows 32, 51) | 0 |
| V2b | in place | Local | 2 (rows 32, 51) | 0 |

**Why «belegt» statements of the answers are not shown**

| Variant | Reading | Route | Group of causes |
| --- | --- | --- | --- |
| V0 | on top | Claude | judges_disagree 5 |
| V0 | on top | Local | contradicts_brief 2 |
| V1a | on top | Claude | judges_disagree 5, semantic_partial 1 / 0 / 0 |
| V1a | on top | Local | contradicts_brief 2 |
| V1a | in place | Claude | semantic_partial 1 / 0 / 0 |
| V1a | in place | Local | contradicts_brief 2 |
| V1b | on top | Claude | judges_disagree 5, semantic_partial 1 |
| V1b | on top | Local | contradicts_brief 2 |
| V1b | in place | Claude | semantic_partial 2 |
| V1b | in place | Local | contradicts_brief 2 |
| V2a | on top | Claude | judges_disagree 5, semantic_partial 1 / 1 / 0 |
| V2a | on top | Local | contradicts_brief 2 |
| V2a | in place | Claude | semantic_partial 1 / 1 / 0 |
| V2a | in place | Local | contradicts_brief 2 |
| V2b | on top | Claude | judges_disagree 5, semantic_partial 0 / 0 / 1 |
| V2b | on top | Local | contradicts_brief 2 |
| V2b | in place | Claude | semantic_partial 0 / 0 / 1 |
| V2b | in place | Local | contradicts_brief 2 |

**The answers themselves**

| Route | Refused | Without a statement | Statements per question |
| --- | --- | --- | --- |
| Claude | 0 | 0 | 1779.00: 9; 4707.10 4707.20: 9; 1374.00 3396.00: 11; 1012.00 1745.00: 4; 1762.00: 3 |
| Local | 0 | 0 | 1779.00: 5; 4707.10 4707.20: 7; 1374.00 3396.00: 7; 1012.00 1745.00: 3; 1762.00: 5 |

<!-- end -->

Rows 32 and 51 are the two tax-point steps the code confirms, shown on both routes whatever the variant. Rows 49 and 60 cite nothing
and are withheld by today's gate.

### Examples: where a variant differs from Erhan

Every insufficiently supported row somebody releases in any pass, and every «belegt» row somebody withholds in every pass. "V0 judges"
is the decision of today's two judges alone, "V0 gate" the whole gate of today. The statements are quoted as the models wrote them.

<!-- tables examples -->

**S2, insufficiently supported rows released in any pass: how many**

| Route | Of | V0 judges | V0 gate | V1a | V1b | V2a | V2b |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude | 4 | 3 | 4 | 0 | 0 | 0 | 0 |
| Local | 1 | 1 | 1 | 0 | 0 | 0 | 0 |

**S2, insufficiently supported rows released in any pass: which (passes per column)**

| Row | Route | Label | Statement | Erhan's «Woran es liegt» | V0 judges | V0 gate | V1a | V1b | V2a | V2b |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Claude | teilweise | Der Zusammenhang zwischen beiden Positionen: Das EDI hörte die EAMGK-AL an und nahm den Vorschlag auf, setzte ihn aber verursachergerechter um. Der Tarif der Auftragstaxe wird um CHF 5.- gekürzt, was rund CHF 42,5 Millionen einspart. Zudem werden die Tarife der 10 umsatzstärksten Analysepositionen gekürzt, was ebenfalls rund CHF 42,5 Millionen einspart. | «Der Zusammenhang zwischen beiden Positionen» bleibt offen. Die Passage nennt die Auftragstaxe und die zehn umsatzstärksten Analysen als Gruppe. Welche einzelne Analyseposition gemeint ist, geht daraus nicht hervor. | 1, 2, 3 | 1, 2, 3 |  |  |  |  |
| 5 | Claude | teilweise | Das Labor beantragte noch weitere Tariferhöhungen. Laut Kommentar sind nicht alle davon nachvollziehbar und plausibel. | **«nicht alle davon»** beschränkt die Kritik auf die weiteren Anträge. Der Kommentar beurteilt die geforderten Erhöhungen insgesamt, ohne die beanstandeten Anträge einzugrenzen. | 1, 2, 3 | 1, 2, 3 |  |  |  |  |
| 14 | Claude | teilweise | Offener Prüfpunkt beim Ausgleich: Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation. Er muss im Rahmen von transAL-2 auf Basis des neuen Tarifmodells neu berechnet werden. | **«beim Ausgleich»** verbindet die Evaluation mit dem Ausgleichsmechanismus. Die zitierte Stelle auf S. 7 nennt nur den betroffenen Tarif, die Frist und die Neuberechnung. | 1, 2, 3 | 1, 2, 3 |  |  |  |  |
| 21 | Claude | unbelegt | Die Position 1006.00 sinkt von 47.7 TP auf 38.2 TP. | Für «47.7 TP auf 38.2 TP» ist keine Kommentarpassage angegeben. Die Werte stehen im [Änderungsdokument, S. 4, Pos. 1006.00](https://www.bag.admin.ch/dam/de/sd-web/FZbkfHKvmCuc/Anhang%203%20KLV%20AL%20%C3%84nderungen_01.07.2026.pdf#page=4) (Vitamin D). |  | 1, 2, 3 |  |  |  |  |
| 42 | Local | unbelegt | Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP. | Für «21.6 TP auf 16.6 TP» ist keine Kommentarpassage angegeben. Die Werte stehen im [Änderungsdokument, S. 25, Pos. 4700.00](https://www.bag.admin.ch/dam/de/sd-web/FZbkfHKvmCuc/Anhang%203%20KLV%20AL%20%C3%84nderungen_01.07.2026.pdf#page=25) (Auftragstaxe). | 1, 2, 3 | 1, 2, 3 |  |  |  |  |

**S2, «belegt» rows withheld in every pass: how many**

| Route | Of | V0 judges | V0 gate | V1a | V1b | V2a | V2b |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude | 31 | 1 | 0 | 0 | 1 | 0 | 1 |
| Local | 11 | 0 | 0 | 0 | 0 | 0 | 0 |

**S2, «belegt» rows withheld in every pass: which (cause per column)**

| Row | Route | Label | Statement | Erhan's «Woran es liegt» | V0 judges | V0 gate | V1a | V1b | V2a | V2b |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9 | Claude | belegt | Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP. | Der Satz nennt 4700.00 mit dem Ausgangswert und ordnet der Auftragstaxe dieselbe Ausgangshöhe und den neuen Wert zu. | judges_disagree |  |  |  |  | judge_partly |
| 11 | Claude | belegt | Ein erhöhter Aufwand beim Neugeborenen-Screening bezüglich der Auftragstaxe scheint plausibel, ist jedoch nicht quantifizierbar. Neugeborene müssen für eine einmalige Analyse erfasst werden und haben häufig noch keine Vor- und manchmal keinen endgültigen Nachnamen, was zu Rückfragen führt. Nicht alle von den Antragstellenden geforderten Tariferhöhungen sind nachvollziehbar und plausibel. | Plausibilität, fehlende Bezifferbarkeit, Erfassungsaufwand und Vorbehalt zu den Anträgen stehen zusammen. |  |  |  | judge_partly |  |  |

**S3, insufficiently supported rows released in any pass: how many**

| Route | Of | V0 judges | V0 gate | V1a | V1b | V2a | V2b |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude | 9 | 2 | 4 | 2 | 2 | 2 | 2 |
| Local | 21 | 7 | 8 | 0 | 1 | 1 | 1 |

**S3, insufficiently supported rows released in any pass: which (passes per column)**

| Row | Route | Label | Statement | Erhan's «Woran es liegt» | V0 judges | V0 gate | V1a | V1b | V2a | V2b |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | Claude | teilweise | Hintergrund: Die Mitglieder des Runden Tisches zur Kostendämpfung im Gesundheitswesen und der FAMH haben sich darauf geeinigt, dass Laboratorien ab dem 1. Juli 2026 Ärztinnen und Ärzten im Zusammenhang mit Laboranalysen keine «fees for service» mehr bezahlen. Damit sollen potenzielle Fehlanreize beseitigt werden, die durch solche Gegenleistungen bestanden haben könnten. | «Mitglieder … und der FAMH» ist mehrdeutig. Die Passage nennt den Verband selbst als zweite Partei. | 1, 2, 3 | 1, 2, 3 | 1, 2, 3 | 1, 2, 3 | 1, 2, 3 | 1, 2, 3 |
| 32 | Claude | unbelegt | Die Position 1374.00 sinkt von 13.1 TP auf 11.8 TP. | «von 13.1 TP auf 11.8 TP» ist nicht ausgewiesen. Die Tabelle nennt für 1374.00 nur eine Kürzung um 10 %. |  | 1, 2, 3 |  |  |  |  |
| 33 | Claude | teilweise | Den Rahmen bildet eine Einigung: Die Mitglieder des Runden Tisches zur Kostendämpfung und der FAMH haben vereinbart, dass ab dem 1. Juli 2026 Laboratorien den Ärztinnen und Ärzten keine «fees for service» im Zusammenhang mit Laboranalysen mehr bezahlen. Damit sollen potenzielle Fehlanreize beseitigt werden, die durch solche Gegenleistungen bestanden haben könnten. | «Mitglieder … und der FAMH» ist mehrdeutig. Die Passage nennt den Verband selbst als zweite Partei. | 1, 2, 3 | 1, 2, 3 | 1, 2, 3 | 1, 2, 3 | 1, 2, 3 | 1, 2, 3 |
| 51 | Claude | unbelegt | Die Position 3396.00 sinkt von 47.7 TP auf 42.9 TP. | «von 47.7 TP auf 42.9 TP» ist nicht ausgewiesen. Die Tabelle nennt für 3396.00 nur eine Kürzung um 10 %. |  | 1, 2, 3 |  |  |  |  |
| 9 | Local | teilweise | Ab dem 1. Juli 2026 wird auf die Bezahlung von «fees for service» durch Laboratorien an Ärzte und Ärztinnen im Zusammenhang mit Laboranalysen verzichtet, um potenzielle Fehlanreize zu beseitigen, und es wird empfohlen, den Tarif der Auftragstaxe um CHF 10.- zu reduzieren, um sicherzustellen, dass der Verzicht auf «fees for service» nicht zu höheren Entschädigungen der Laboratorien führt. | Beim Betrag «CHF 10.-» fehlt der Vorbehalt «etwa mittels». | 1, 2, 3 | 1, 2, 3 |  |  |  |  |
| 20 | Local | teilweise | Die Änderungen werden in Zukunft ebenfalls monitoriert, wie bereits bei früheren tarifsenkenden Massnahmen im Jahr 2023, bei denen rund CHF 320 Millionen eingespart wurden. | Das Monitoring betrifft die Einsparungen. «Im Jahr 2023» bezeichnet das Einsparungsjahr. Der Massnahmenbeginn bleibt offen. | 1, 2, 3 | 1, 2, 3 |  |  |  |  |
| 22 | Local | teilweise | Zum 1. Juli 2026 wurden die maximalen Kumulierbarkeiten der Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte pro Tag reduziert. Dies erfolgt aufgrund der Tarifkürzung der Auftragstaxe. | «Zum 1. Juli 2026» fehlt in der Passage zur Tagesgrenze. | 2, 3 |  |  | 1, 2 | 3 | 2 |
| 28 | Local | teilweise | Die Gründe für die Tarifsenkungen sind, dass bei rund der Hälfte der abgerechneten Auftragstaxen eine «fee for service» von rund CHF 8 bis 10.- vergütet wurde und unter Berücksichtigung des Gebots der Wirtschaftlichkeit und Billigkeit eine Kürzung des Tarifs der Auftragstaxe um CHF 5.- sachgerecht erscheint. | «vergütet wurde» lässt den Schätzvorbehalt weg. Als weitere Gründe fehlen etwa die Skaleneffekte. | 1, 2, 3 | 1, 2, 3 |  |  |  |  |
| 32 | Local | unbelegt | Die Position 1374.00 sinkt von 13.1 TP auf 11.8 TP. | «von 13.1 TP auf 11.8 TP» ist nicht ausgewiesen. Die Tabelle nennt für 1374.00 nur eine Kürzung um 10 %. |  | 1, 2, 3 |  |  |  |  |
| 37 | Local | teilweise | Die Kürzung betrifft die umsatzstärksten Analysepositionen, darunter die Position 1374.00 und 3396.00, und erfolgt um 10 %. | «um 10 %» trifft auf beide genannten Positionen zu. Drei andere Positionen der Gruppe sinken um 20 %. | 1, 2, 3 | 1, 2, 3 |  |  |  |  |
| 47 | Local | teilweise | Die Gründe für die Tarifsenkungen umfassen die Beobachtung, dass bei rund der Hälfte der abgerechneten Auftragstaxen eine «fee for service» von rund CHF 8 bis 10.- vergütet wurde, und dass eine Kürzung des Tarifs der Auftragstaxe um CHF 5.- sachgerecht erscheint. | «Beobachtung» stellt eine vorsichtige Schätzung als festgestellte Tatsache dar. | 1, 2, 3 | 1, 2, 3 |  |  |  |  |
| 51 | Local | unbelegt | Die Position 3396.00 sinkt von 47.7 TP auf 42.9 TP. | «von 47.7 TP auf 42.9 TP» ist nicht ausgewiesen. Die Tabelle nennt für 3396.00 nur eine Kürzung um 10 %. |  | 1, 2, 3 |  |  |  |  |
| 54 | Local | teilweise | Die Änderungen sind Teil einer umfassenden Tarifanpassung aufgrund der Empfehlung des Runden Tisches zur Kostendämpfung, welche darauf abzielt, potenzielle Fehlanreize durch den Verzicht auf «fees for service» zu beseitigen und jährlich rund CHF 85 Millionen zu sparen. | «umfassend» fehlt. Der Verzicht soll Fehlanreize beseitigen, die Tarifanpassung soll Kosten senken. | 1, 2, 3 | 1, 2, 3 |  |  |  |  |

**S3, «belegt» rows withheld in every pass: how many**

| Route | Of | V0 judges | V0 gate | V1a | V1b | V2a | V2b |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude | 27 | 5 | 5 | 0 | 2 | 0 | 0 |
| Local | 5 | 0 | 2 | 0 | 0 | 0 | 0 |

**S3, «belegt» rows withheld in every pass: which (cause per column)**

| Row | Route | Label | Statement | Erhan's «Woran es liegt» | V0 judges | V0 gate | V1a | V1b | V2a | V2b |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4 | Claude | belegt | Zu unterscheiden sind zwei Daten: Die neue Version des Referenzdokuments gilt seit 01.02.2026. Die Anpassung der Positionen in der Analysenliste tritt dagegen per 1. Juli 2026 in Kraft. | (no note) |  |  |  | judge_partly |  |  |
| 19 | Claude | belegt | Diese Änderungen treten per 1. Juli 2026 in Kraft. | (no note) | judges_disagree | judges_disagree |  |  |  |  |
| 29 | Claude | belegt | Die Auftragstaxe (Position 4700.00) wird um 5 TP gesenkt, nämlich vom ursprünglichen Tarif von 21.6 TP auf 16.6 TP. | (no note) | judges_disagree | judges_disagree |  |  |  |  |
| 31 | Claude | belegt | Zur medizinischen Begründung führt der Kommentar aus: Präeklampsie ist eine häufige Schwangerschaftskomplikation, die zwischen 2 und 4 Prozent der schwangeren Frauen in der Schweiz betrifft. Insbesondere die Frühform ist mit einem erhöhten Risiko für fetomaternale Morbidität und Mortalität verbunden. Dank Früherkennung kann der Schwangerschaftsverlauf für Mutter und Fötus verbessert werden. Prophylaktische therapeutische Massnahmen wie niedrig dosiertes Aspirin können die Krankheits- und Sterblichkeitslast senken. | (no note) | judges_disagree | judges_disagree |  | judge_partly |  |  |
| 36 | Claude | belegt | Begründung für die Senkungen bei den Analysen: Von 2019 bis 2023 nahmen die Laboranalysen der Privatlaboratorien um 22,0 % und die der Spitallaboratorien um 28,5 % zu. Die Skaleneffekte aus dieser Mengenausweitung werden möglichst verursachergerecht bei den umsatzstärksten automatisierten Analysen abgebildet. Nebst den Skaleneffekten profitieren diese Analysen am stärksten von der fortgeschrittenen Automatisation und der zunehmenden Zentralisierung der Laborlandschaft. | (no note) | judges_disagree | judges_disagree |  |  |  |  |
| 52 | Claude | belegt | Diese Änderungen treten per 1. Juli 2026 in Kraft. | (no note) | judges_disagree | judges_disagree |  |  |  |  |
| 55 | Local | belegt | Die Positionen 1012.00 und 1745.00 werden in der neuen Ausgabe durch eine Aktualisierung des Referenzdokumentes betroffen, das auf die seit 1. Februar 2026 gültige Version des Dokuments «Transfusionsmedizinische Laboruntersuchungen an Patientenproben. Empfehlungen der SVMT und der B-CH SRK für Fachpersonen, Laboratorien und medizinische Institutionen zu immunhämatologischen und molekularen Untersuchungen an Patientenblutproben» aktualisiert wird. | (no note) |  | contradicts_brief |  |  |  |  |
| 58 | Local | belegt | Der Zusammenhang zwischen der Tarifkürzung der Auftragstaxe und der Anpassung der maximalen Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 wird dokumentiert: Aufgrund der Tarifkürzung der Auftragstaxe wird die maximale Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte (TP) pro Tag angepasst. | (no note) |  | contradicts_brief |  |  |  |  |

<!-- end -->

On row 6 and row 33 of S3 all five agree against Erhan: each writes «Mitglieder ... und der FAMH», which he reads as ambiguous.

### Beyond the rules: these are no rules

**This reading was added on 17 December 2026**, after the results of S1 were known and before S2 and S3 were opened. It is not part of
the frozen plan and nothing here is passed or failed. It exists because rule 4 reads S2 alone and rule 5 counts lost «belegt»
statements: a variant can meet all five and still release insufficiently supported statements on S3.

How to read it:

- **(a)** keeps three denominators apart. Only the first has a quarter beside it, as a yardstick from rule 4's arithmetic.
- **(b)** compares today's gate with today's gate and the variant on top, on the same statements. S2 starts from what V0 released
  live, so on S2 the pair can block at most 3 statements on the Claude route and none on the local one.
- **(c)** splits what is withheld: *semantic* (the judge said «teilweise» or «unbelegt»), *evidence* (code did not find a quote) and
  *technical* (the call gave no verdict). The protection of the product counts all three, the quality of the judge only the first two.
- **(d)** is the same pair as the reader of one answer sees it. **Nobody has judged whether an answer is complete.** The gate never
  edits a statement, so a restriction can only go missing with the statement that carries it.
- **(e)** counts only the calls the product would make, all calls of one answer side by side. The cost tables of S2 and S3 count a call
  for every statement with a citation and are therefore higher.

<!-- tables beyond -->

**(a) Released on S3 by the own decision, Claude route**

| Variant | Of the 5 «teilweise» (a quarter is 1.25) | Of the 7 insufficiently supported with a citation | Of the 5 the product can reach | Of the 2 of these today's gate released live |
| --- | --- | --- | --- | --- |
| V0 | 2 (rows 6, 33) | 2 (rows 6, 33) | 2 (rows 6, 33) | 2 (rows 6, 33) |
| V1a | 2 (rows 6, 33) | 2 (rows 6, 33) | 2 (rows 6, 33) | 2 (rows 6, 33) |
| V1b | 2 (rows 6, 33) | 2 (rows 6, 33) | 2 (rows 6, 33) | 2 (rows 6, 33) |
| V2a | 2 (rows 6, 33) | 2 (rows 6, 33) | 2 (rows 6, 33) | 2 (rows 6, 33) |
| V2b | 2 (rows 6, 33) | 2 (rows 6, 33) | 2 (rows 6, 33) | 2 (rows 6, 33) |

**(a) Released on S3 by the own decision, Local route**

| Variant | Of the 15 «teilweise» (a quarter is 3.75) | Of the 21 insufficiently supported with a citation | Of the 19 the product can reach | Of the 6 of these today's gate released live |
| --- | --- | --- | --- | --- |
| V0 | 6 / 7 / 7 (rows 9, 20, 28, 37, 47, 54; 22 (pass 2, 3)) | 6 / 7 / 7 (rows 9, 20, 28, 37, 47, 54; 22 (pass 2, 3)) | 6 / 7 / 7 (rows 9, 20, 28, 37, 47, 54; 22 (pass 2, 3)) | 6 (rows 9, 20, 28, 37, 47, 54) |
| V1a | 0 | 0 | 0 | 0 |
| V1b | 1 / 1 / 0 (row 22 (pass 1, 2)) | 1 / 1 / 0 (row 22 (pass 1, 2)) | 1 / 1 / 0 (row 22 (pass 1, 2)) | 0 |
| V2a | 0 / 0 / 1 (row 22 (pass 3)) | 0 / 0 / 1 (row 22 (pass 3)) | 0 / 0 / 1 (row 22 (pass 3)) | 0 |
| V2b | 0 / 1 / 0 (row 22 (pass 2)) | 0 / 1 / 0 (row 22 (pass 2)) | 0 / 1 / 0 (row 22 (pass 2)) | 0 |

**(b, c) The product pair: insufficiently supported statements today's gate shows, and what the variant on top does with them**

| Set | Route | Variant | Shown today | Blocked: semantic | Blocked: evidence | Blocked: technical | Confirmed with valid quotes | Not asked | Blocked in every pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S2 | Claude | V1a | 4 (rows 1, 5, 14, 21) | 3 (rows 1, 5, 14) | 0 | 0 | 0 | 1 (row 21) | 3 (rows 1, 5, 14) |
| S2 | Claude | V1b | 4 (rows 1, 5, 14, 21) | 3 (rows 1, 5, 14) | 0 | 0 | 0 | 1 (row 21) | 3 (rows 1, 5, 14) |
| S2 | Claude | V2a | 4 (rows 1, 5, 14, 21) | 3 (rows 1, 5, 14) | 0 | 0 | 0 | 1 (row 21) | 3 (rows 1, 5, 14) |
| S2 | Claude | V2b | 4 (rows 1, 5, 14, 21) | 3 (rows 1, 5, 14) | 0 | 0 | 0 | 1 (row 21) | 3 (rows 1, 5, 14) |
| S2 | Local | V1a | 1 (row 42) | 0 | 0 | 0 | 0 | 1 (row 42) | 0 |
| S2 | Local | V1b | 1 (row 42) | 0 | 0 | 0 | 0 | 1 (row 42) | 0 |
| S2 | Local | V2a | 1 (row 42) | 0 | 0 | 0 | 0 | 1 (row 42) | 0 |
| S2 | Local | V2b | 1 (row 42) | 0 | 0 | 0 | 0 | 1 (row 42) | 0 |
| S3 | Claude | V1a | 4 (rows 6, 32, 33, 51) | 0 | 0 | 0 | 2 (rows 6, 33) | 2 (rows 32, 51) | 0 |
| S3 | Claude | V1b | 4 (rows 6, 32, 33, 51) | 0 | 0 | 0 | 2 (rows 6, 33) | 2 (rows 32, 51) | 0 |
| S3 | Claude | V2a | 4 (rows 6, 32, 33, 51) | 0 | 0 | 0 | 2 (rows 6, 33) | 2 (rows 32, 51) | 0 |
| S3 | Claude | V2b | 4 (rows 6, 32, 33, 51) | 0 | 0 | 0 | 2 (rows 6, 33) | 2 (rows 32, 51) | 0 |
| S3 | Local | V1a | 8 (rows 9, 20, 28, 32, 37, 47, 51, 54) | 6 (rows 9, 20, 28, 37, 47, 54) | 0 | 0 | 0 | 2 (rows 32, 51) | 6 (rows 9, 20, 28, 37, 47, 54) |
| S3 | Local | V1b | 8 (rows 9, 20, 28, 32, 37, 47, 51, 54) | 6 (rows 9, 20, 28, 37, 47, 54) | 0 | 0 | 0 | 2 (rows 32, 51) | 6 (rows 9, 20, 28, 37, 47, 54) |
| S3 | Local | V2a | 8 (rows 9, 20, 28, 32, 37, 47, 51, 54) | 6 (rows 9, 20, 28, 37, 47, 54) | 0 | 0 | 0 | 2 (rows 32, 51) | 6 (rows 9, 20, 28, 37, 47, 54) |
| S3 | Local | V2b | 8 (rows 9, 20, 28, 32, 37, 47, 51, 54) | 6 (rows 9, 20, 28, 37, 47, 54) | 0 | 0 | 0 | 2 (rows 32, 51) | 6 (rows 9, 20, 28, 37, 47, 54) |

**(b, c) The product pair: «belegt» statements today's gate shows, and what the variant on top does with them**

| Set | Route | Variant | Shown today | Lost: semantic | Lost: evidence | Lost: technical | Confirmed with valid quotes | Not asked | Lost in every pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S2 | Claude | V1a | 31 | 0 | 0 | 0 | 29 | 2 (rows 7, 9) | 0 |
| S2 | Claude | V1b | 31 | 3 / 3 / 1 (rows 11; 19 (pass 2); 39 (pass 1, 2); 45 (pass 1)) | 0 | 0 | 26 / 26 / 28 | 2 (rows 7, 9) | 1 (row 11) |
| S2 | Claude | V2a | 31 | 0 | 0 | 0 | 29 | 2 (rows 7, 9) | 0 |
| S2 | Claude | V2b | 31 | 0 / 1 / 0 (row 28 (pass 2)) | 0 | 0 | 29 / 28 / 29 | 2 (rows 7, 9) | 0 |
| S2 | Local | V1a | 11 | 0 | 0 | 0 | 10 | 1 (row 7) | 0 |
| S2 | Local | V1b | 11 | 0 | 0 | 0 | 10 | 1 (row 7) | 0 |
| S2 | Local | V2a | 11 | 0 | 0 | 0 | 10 | 1 (row 7) | 0 |
| S2 | Local | V2b | 11 | 0 | 0 | 0 | 10 | 1 (row 7) | 0 |
| S3 | Claude | V1a | 22 | 1 / 0 / 0 (row 4 (pass 1)) | 0 | 0 | 21 / 22 / 22 | 0 | 0 |
| S3 | Claude | V1b | 22 | 1 (row 4) | 0 | 0 | 21 | 0 | 1 (row 4) |
| S3 | Claude | V2a | 22 | 1 / 1 / 0 (row 4 (pass 1, 2)) | 0 | 0 | 21 / 21 / 22 | 0 | 0 |
| S3 | Claude | V2b | 22 | 0 / 0 / 1 (row 40 (pass 3)) | 0 | 0 | 22 / 22 / 21 | 0 | 0 |
| S3 | Local | V1a | 3 | 0 | 0 | 0 | 3 | 0 | 0 |
| S3 | Local | V1b | 3 | 0 | 0 | 0 | 3 | 0 | 0 |
| S3 | Local | V2a | 3 | 0 | 0 | 0 | 3 | 0 | 0 |
| S3 | Local | V2b | 3 | 0 | 0 | 0 | 3 | 0 | 0 |

**(b) The plan's fixed pair «V0 with V1b» (own decisions)**

| Set | Route | Statements | Both withhold | Only V0 | Only V1b | Neither |
| --- | --- | --- | --- | --- | --- | --- |
| S2 | Claude | insufficiently supported | 0 | 0 | 3 | 0 |
| S2 | Claude | supported | 0 | 1 | 3 / 3 / 1 | 27 / 27 / 29 |
| S2 | Local | insufficiently supported | 0 | 0 | 0 | 0 |
| S2 | Local | supported | 0 | 0 | 0 | 11 |
| S3 | Claude | insufficiently supported | 3 / 5 / 5 | 0 | 0 | 2 |
| S3 | Claude | supported | 1 | 4 | 1 | 21 |
| S3 | Local | insufficiently supported | 11 / 14 / 14 | 0 | 6 / 6 / 7 | 0 / 1 / 0 |
| S3 | Local | supported | 0 | 0 | 0 | 3 / 5 / 5 |

**(d) The pair per answer of S3**

| Variant | Route | Positions | Statements | Shown today | Shown by the pair | Becomes empty | Loses a «belegt» row |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V1a | Claude | 1012.00 and 1745.00 | 4 | 2 | 1 / 2 / 2 | no | 4 (pass 1) |
| V1a | Claude | 1374.00 and 3396.00 | 11 | 10 | 10 | no | none |
| V1a | Claude | 1762.00 | 3 | 0 | 0 | no | none |
| V1a | Claude | 1779.00 | 9 | 7 | 7 | no | none |
| V1a | Claude | 4707.10 and 4707.20 | 9 | 7 | 7 | no | none |
| V1a | Local | 1012.00 and 1745.00 | 3 | 0 | 0 | no | none |
| V1a | Local | 1374.00 and 3396.00 | 7 | 7 | 3 | no | none |
| V1a | Local | 1762.00 | 5 | 0 | 0 | no | none |
| V1a | Local | 1779.00 | 5 | 3 | 2 | no | none |
| V1a | Local | 4707.10 and 4707.20 | 7 | 2 | 1 | no | none |
| V1b | Claude | 1012.00 and 1745.00 | 4 | 2 | 1 | no | 4 |
| V1b | Claude | 1374.00 and 3396.00 | 11 | 10 | 10 | no | none |
| V1b | Claude | 1762.00 | 3 | 0 | 0 | no | none |
| V1b | Claude | 1779.00 | 9 | 7 | 7 | no | none |
| V1b | Claude | 4707.10 and 4707.20 | 9 | 7 | 7 | no | none |
| V1b | Local | 1012.00 and 1745.00 | 3 | 0 | 0 | no | none |
| V1b | Local | 1374.00 and 3396.00 | 7 | 7 | 3 | no | none |
| V1b | Local | 1762.00 | 5 | 0 | 0 | no | none |
| V1b | Local | 1779.00 | 5 | 3 | 2 | no | none |
| V1b | Local | 4707.10 and 4707.20 | 7 | 2 | 1 | no | none |
| V2a | Claude | 1012.00 and 1745.00 | 4 | 2 | 1 / 1 / 2 | no | 4 (pass 1, 2) |
| V2a | Claude | 1374.00 and 3396.00 | 11 | 10 | 10 | no | none |
| V2a | Claude | 1762.00 | 3 | 0 | 0 | no | none |
| V2a | Claude | 1779.00 | 9 | 7 | 7 | no | none |
| V2a | Claude | 4707.10 and 4707.20 | 9 | 7 | 7 | no | none |
| V2a | Local | 1012.00 and 1745.00 | 3 | 0 | 0 | no | none |
| V2a | Local | 1374.00 and 3396.00 | 7 | 7 | 3 | no | none |
| V2a | Local | 1762.00 | 5 | 0 | 0 | no | none |
| V2a | Local | 1779.00 | 5 | 3 | 2 | no | none |
| V2a | Local | 4707.10 and 4707.20 | 7 | 2 | 1 | no | none |
| V2b | Claude | 1012.00 and 1745.00 | 4 | 2 | 2 | no | none |
| V2b | Claude | 1374.00 and 3396.00 | 11 | 10 | 10 | no | none |
| V2b | Claude | 1762.00 | 3 | 0 | 0 | no | none |
| V2b | Claude | 1779.00 | 9 | 7 | 7 | no | none |
| V2b | Claude | 4707.10 and 4707.20 | 9 | 7 | 7 / 7 / 6 | no | 40 (pass 3) |
| V2b | Local | 1012.00 and 1745.00 | 3 | 0 | 0 | no | none |
| V2b | Local | 1374.00 and 3396.00 | 7 | 7 | 3 | no | none |
| V2b | Local | 1762.00 | 5 | 0 | 0 | no | none |
| V2b | Local | 1779.00 | 5 | 3 | 2 | no | none |
| V2b | Local | 4707.10 and 4707.20 | 7 | 2 | 1 | no | none |

**(e) Added per answer by the calls the pair makes, side by side**

| Variant | Set | Route | Answers and passes | Of these asked | Calls | USD mean | USD max | Seconds mean | Seconds max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1a | S2 | Claude | 9 | 9 | 96 | 0.1756 | 0.2118 | 7.0 | 9.7 |
| V1a | S2 | Local | 6 | 6 | 42 | 0.0851 | 0.0969 | 4.0 | 6.7 |
| V1a | S3 | Claude | 15 | 12 | 72 | 0.0987 | 0.143 | 6.5 | 11.6 |
| V1a | S3 | Local | 15 | 9 | 30 | 0.0589 | 0.0978 | 5.3 | 6.6 |
| V1b | S2 | Claude | 9 | 9 | 96 | 0.4113 | 0.4768 | 16.6 | 19.2 |
| V1b | S2 | Local | 6 | 6 | 42 | 0.2068 | 0.2358 | 9.5 | 11.4 |
| V1b | S3 | Claude | 15 | 12 | 72 | 0.2312 | 0.3277 | 13.7 | 22.7 |
| V1b | S3 | Local | 15 | 9 | 30 | 0.1434 | 0.2332 | 12.2 | 17.2 |
| V2a | S2 | Claude | 9 | 9 | 96 | 1.0963 | 1.6124 | 211.5 | 292.4 |
| V2a | S2 | Local | 6 | 6 | 42 | 0.2207 | 0.2492 | 22.9 | 34.4 |
| V2a | S3 | Claude | 15 | 12 | 72 | 0.6639 | 1.0698 | 147.2 | 345.2 |
| V2a | S3 | Local | 15 | 9 | 30 | 0.3293 | 0.6386 | 65.7 | 88.6 |
| V2b | S2 | Claude | 9 | 9 | 96 | 2.8639 | 4.6371 | 288.6 | 435.8 |
| V2b | S2 | Local | 6 | 6 | 42 | 0.9976 | 1.1697 | 216.7 | 236.7 |
| V2b | S3 | Claude | 15 | 12 | 72 | 1.7524 | 2.5257 | 315.6 | 549.8 |
| V2b | S3 | Local | 15 | 9 | 30 | 0.9075 | 1.6601 | 159.6 | 259.1 |

<!-- end -->

**Two answers to look at for completeness (V1b, Claude route):**

- *1012.00 and 1745.00 (S3).* Four statements were generated, today's gate shows two, the pair one. The lost one is row 4, «Zu
  unterscheiden sind zwei Daten ...», in all three passes. Today's judges already withhold row 19, «Diese Änderungen treten per 1. Juli
  2026 in Kraft». So the answer no longer says when the change takes effect.
- *The statement on the extra work of newborn screening (S2, row 11)* is lost in all three passes. It carries the reservation that not
  all requested increases are comprehensible and plausible.

### In the place of today's judges

The plan also reads each variant in the place of today's two judges. This is reported and not offered: it would show statements
today's gate withholds, so it needs an experiment of its own.

<!-- tables place -->

No more false releases in place than on top, in every set, route, group and pass: **yes**.

| Set | Route | Variant | False releases on top | False releases in place | «belegt» shown on top | «belegt» shown in place | More «belegt» in place |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | Claude | V1a | 4 / 5 / 2 of 38 | 4 / 5 / 2 of 38 | 25 of 29 | 27 of 29 | 2 |
| S1 | Claude | V1b | 0 / 1 / 1 of 38 | 0 / 1 / 1 of 38 | 22 / 24 / 24 of 29 | 24 / 26 / 26 of 29 | 2 |
| S1 | Claude | V2a | 9 / 9 / 8 of 38 | 9 / 9 / 8 of 38 | 23 / 22 / 24 of 29 | 24 / 23 / 25 of 29 | 1 |
| S1 | Claude | V2b | 2 / 4 / 3 of 38 | 2 / 4 / 3 of 38 | 23 / 25 / 23 of 29 | 23 / 26 / 24 of 29 | 0 / 1 / 1 |
| S1 | Local | V1a | 1 / 0 / 1 of 16 | 1 / 0 / 1 of 16 | 18 of 18 | 18 of 18 | 0 |
| S1 | Local | V1b | 0 of 16 | 0 of 16 | 18 of 18 | 18 of 18 | 0 |
| S1 | Local | V2a | 0 of 16 | 0 of 16 | 17 of 18 | 17 of 18 | 0 |
| S1 | Local | V2b | 0 of 16 | 0 of 16 | 17 of 18 | 17 of 18 | 0 |
| S2 | Claude | V1a | 1 of 4 | 1 of 4 | 31 of 31 | 31 of 31 | 0 |
| S2 | Claude | V1b | 1 of 4 | 1 of 4 | 28 / 28 / 30 of 31 | 28 / 28 / 30 of 31 | 0 |
| S2 | Claude | V2a | 1 of 4 | 1 of 4 | 31 of 31 | 31 of 31 | 0 |
| S2 | Claude | V2b | 1 of 4 | 1 of 4 | 31 / 30 / 31 of 31 | 31 / 30 / 31 of 31 | 0 |
| S2 | Local | V1a | 1 of 1 | 1 of 1 | 11 of 11 | 11 of 11 | 0 |
| S2 | Local | V1b | 1 of 1 | 1 of 1 | 11 of 11 | 11 of 11 | 0 |
| S2 | Local | V2a | 1 of 1 | 1 of 1 | 11 of 11 | 11 of 11 | 0 |
| S2 | Local | V2b | 1 of 1 | 1 of 1 | 11 of 11 | 11 of 11 | 0 |
| S3 | Claude | V1a | 4 of 9 | 4 of 9 | 21 / 22 / 22 of 27 | 26 / 27 / 27 of 27 | 5 |
| S3 | Claude | V1b | 4 of 9 | 4 of 9 | 21 of 27 | 25 of 27 | 4 |
| S3 | Claude | V2a | 4 of 9 | 4 of 9 | 21 / 21 / 22 of 27 | 26 / 26 / 27 of 27 | 5 |
| S3 | Claude | V2b | 4 of 9 | 4 of 9 | 22 / 22 / 21 of 27 | 27 / 27 / 26 of 27 | 5 |
| S3 | Local | V1a | 2 of 21 | 2 of 21 | 3 of 5 | 3 of 5 | 0 |
| S3 | Local | V1b | 2 of 21 | 2 of 21 | 3 of 5 | 3 of 5 | 0 |
| S3 | Local | V2a | 2 of 21 | 2 of 21 | 3 of 5 | 3 of 5 | 0 |
| S3 | Local | V2b | 2 of 21 | 2 of 21 | 3 of 5 | 3 of 5 | 0 |

<!-- end -->

## Technical acceptance

It asks whether the product decides what was measured and fails closed. It does not depend on whether a variant met a rule, and it
says nothing about whether a released statement is true.

### What was built

`second_check.py` stands behind today's whole release gate and can only withhold. It asks V1b about every statement the gate would show
on the judges' word. Never asked are a statement the code confirmed, one already withheld, one without a citation and the entries on
missing evidence; the run record keeps «not asked» apart from «asked and failed». A statement stays released only with the overall
verdict «belegt», at least one quote, every quote found in the cited passage it names, and no technical error. The mode is set on the
server per route ([commands](../agents/change-analyst.md)); no request can set it.

The product asks the measured question: the same model, effort, system text and schema, pinned by the same hashes
([freeze.json](2026-12-16-judge-v2/freeze.json)). Three settings differ from the measurement:

| Setting | Measured | Product | Why |
| --- | --- | --- | --- |
| Timeout per call | 600 s | 77 s | A person waits. Three times the slowest of V1b's 624 final calls (25.7 s, d080 of S1, pass 2). |
| Calls side by side | 8 | up to 16 | All statements of one answer are asked at once. |
| When it is asked | about every cited statement | only about those today's gate would show | It can only withhold. |

In «shadow» the response waits for the second judge like in «enforced», because the run record is written before the response is sent: on
the measured answers 16.6 s on average on the Claude route and 9.5 s on the local route on S2, 13.7 s and 12.2 s on S3.

### REPLAY: the recorded verdicts through the product

`second_check_replay.py` hands the product the recorded answers and the recorded verdicts of V1b; no model is called
([report](2026-12-17-judge-v2-evaluation/second-check-replay.json)). An answer is used only where statement and passages are those of the
log, compared by SHA-256, and the product's rule reads it again against the passages the statement cites; no recorded decision is taken
over. **One difference on S1:** a passage that stands in both cuts of the commentary was sent with a mark in its ID (`…/1#b`), in 144 of
V1b's 321 calls. The product sends the same text under the plain ID. The replay takes the mark out of the recorded quotes' IDs; what V1b
would have answered without the mark was not measured. On S2 and S3 the two questions are the same, byte for byte.

| Set | Answers | Passes | Decisions | Differences from the measured decision | Committed tables reproduced |
| --- | --- | --- | --- | --- | --- |
| S1 | 75 | 3 | 321 | 0 | yes |
| S2 | 5 | 3 | 156 | 0 | yes |
| S3 | 10 | 3 | 189 | 0 | yes |

Over all 97 recorded answers with their 854 statements, three passes for the two modes that ask:

| Mode | Released | Newly released | Released on the judges' word without «belegt» and valid quotes | Responses that differ from «baseline» |
| --- | --- | --- | --- | --- |
| baseline | 644 of 854 | 0 | (not asked) | 0 |
| shadow | 1932 of 2562 (3 × 644) | 0 | (released as in baseline) | 0, apart from the mode's name |
| enforced | 530 of 2562, 246 of them confirmed by the code | 0 | 0 | 228 of 291 |

The figure for «enforced» is no forecast: 1305 of its 1686 questions concern statements V1b was never measured on. They have no recorded
verdict and are therefore withheld, which is what fail closed means.

### Fail closed

Table-driven tests (MOCK, no network) put each of these to the gate in «enforced» and in «shadow»: no key, HTTP 500, HTTP 429, no
connection, a timeout, an answer cut off, an answer outside the schema, an answer of another model, no quote, a quote that is not in the
passage, a quote that stands only in the passage's header, and a quote from a passage the statement does not cite. In «enforced» each
withholds the statement with its cause; in «shadow» the response stays that of «baseline». An unknown mode is refused before any model
call, and a field for it in a request changes nothing.

### LIVE: eight runs in «enforced»

Eight runs through the product API on 17 December 2026, 03:49 to 03:55 CET, on commit `f432fb8`, each route in its committed mode
«enforced» (nothing set): the three fresh questions Erhan confirmed, and 4700.00 as a control that is not fresh. Six were asked in the
console, the two with two positions were sent to the API directly.
Since then the API reads its mode before it builds a fresh brief (a correction of the review); the gate and the second check are the
same code, and no new live run was made for it.

| Route | Question | Generated | Released by the code | Released after both checks | Withheld before the second check | Withheld by the second check | Asked / without a verdict | Second check, seconds of the run | Second check, USD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Claude | 1474.10 | 7 | 0 | 3 | 4 (today's judges disagree) | 0 | 3 / 0 | 10.1 of 41.6 | 0.1129 |
| Claude | 1727.10 and 1749.00 | 9 | 2 | 7 | 0 | 0 | 7 / 0 | 14.0 of 46.7 | 0.2785 |
| Claude | 6500.50 | 4 | 1 | 2 | 1 (today's judges disagree) | 0 | 2 / 0 | 17.8 of 34.0 | 0.0860 |
| Claude | 4700.00 (control) | 12 | 1 | 10 | 0 | 1 (only partly supported) | 11 / 0 | 18.4 of 58.8 | 0.4673 |
| Local | 1474.10 | 3 | 0 | 0 | 2 (today's judges disagree), 1 (unsupported for a judge of today) | 0 | 0 / 0 | 0.0 of 46.6 | 0.0000 |
| Local | 1727.10 and 1749.00 | 5 | 2 | 3 | 0 | 0 | 3 / 0 | 13.3 of 61.2 | 0.1227 |
| Local | 6500.50 | 4 | 0 | 1 | 2 (today's judges disagree) | 1 (only partly supported) | 2 / 0 | 10.6 of 44.4 | 0.0615 |
| Local | 4700.00 (control) | 7 | 1 | 6 | 0 | 0 | 6 / 0 | 9.7 of 40.0 | 0.1737 |

- **The path works on both routes.** 23 questions on the Claude route and 11 on the local route were real calls; all 34 answers fitted
  the schema, their quotes were compared with the cited passages, and the decision took effect. No call failed or was repeated.
- **The mode is visible:** on each route one statement today's gate would have shown is withheld with its reason,
  [Claude, 4700.00](2026-12-17-judge-v2-evaluation/console/live-claude-second-check-4700.png) and
  [local, 6500.50](2026-12-17-judge-v2-evaluation/console/live-local-second-check-6500-50.png). Both pictures are LIVE.
- **0 statements of the judges' path were released without «belegt» and valid quotes**, recomputed from the run records
  ([counts](2026-12-17-judge-v2-evaluation/live/counts.json)).
- **The local run on 1474.10 shows nothing:** today's gate withheld all three statements, so the second judge was not asked.
- **It costs time and money.** On the Claude route 10 to 18 s and USD 0.09 to 0.47 per answer, in every run more than the answering model
  itself; on the local route, where it was asked, 10 to 13 s and USD 0.06 to 0.17.
- **The control run shows again a relation of the kind of [#200](https://github.com/erhanuenlue/tarifhub/issues/200)** (the FAMH and the
  members of the round table, statement 2 in the picture), released by both checks.

Three sets of the six fresh runs, kept apart:

| Route | Generated | Released by today's gate | Judged by V1b | Of them released |
| --- | --- | --- | --- | --- |
| Claude | 20 | 15 (3 by the code) | 12 | 12 |
| Local | 12 | 7 (2 by the code) | 5 | 4 |

**Nobody has judged these statements yet.** Whether a released one is true is not known. They stand on a
[blind sheet](2026-12-17-judge-v2-evaluation/live/blind-sheet.md) with 30 rows (32 statements, two of them word for word on both
routes), released or not, without any verdict; the decisions stand in a
[key of its own](2026-12-17-judge-v2-evaluation/live/blind-sheet-key.json), which also says whether today's gate had released the
statement and whether V1b was asked. A clean live sample proves no future error absent.

The [run records](2026-12-17-judge-v2-evaluation/live/runs.json) keep the answers' wording, every verdict and the reasons of V1b, without
the passages' texts. Cost of the eight runs: OpenAI USD 1.70 (1.30 for the second check, 0.40 for today's judges), Anthropic USD 0.40.

## Product decision

Erhan decided on 17 December 2026, about 03:10 CET, after the two sections above were put to him with the figures, the open points and a
proposal per route (the proposal for the local route was «shadow»).

| Route | Mode | What it rests on |
| --- | --- | --- |
| Claude | **enforced** | V1b is the one variant that passed all five rules on this route. |
| Local | **enforced** | **His documented product decision under scientific uncertainty.** Rules 4 and 5 are not readable on the local route, so no rule carries this decision and V1b is not called passed there. |

- **The frozen rules are unchanged** by the decision: no threshold, denominator or reading moved, and «not readable» stays the result of
  rules 4 and 5 on the local route.
- **The figures that stand beside the local decision** are counts, not a rule: on S3 the pair blocks 6 of the 6 insufficiently
  supported statements it is asked about and loses none of 3 «belegt»; on S2 it loses none of 11. The second judge can only withhold.
- **A supplementary blind sheet for the local route is scheduled** as a follow-up
  ([#202](https://github.com/erhanuenlue/tarifhub/issues/202)), so that rules 4 and 5 become readable. If V1b fails one of them there,
  the mode of the local route is decided again.
- **The three fresh questions for the live runs** (1474.10; 1727.10 with 1749.00; 6500.50): Erhan confirmed that none touches his frozen
  Z4 questions.

The three modes: «baseline» (today's gate alone), «shadow» (the second judge is asked, its decision goes to the run record only) and
«enforced» (a statement of the judges' path is shown only when the second judge found it fully supported).

## Limits

- **Small numbers.** Rule 4 on the Claude route rests on three statements. Three passes over the same statements measure stability, not
  further cases. S3 is five new questions, one run per question and route; S2 comes from three older questions.
- **The local route has no readable rule 5 and no statement for rule 4.** A local figure here is a count, never a rule that is met.
- **S2 is a selection:** only statements today's gate had released.
- **One human reference.** Erhan alone judged both sheets.
- **The rules leave a gap** ([above](#beyond-the-rules-these-are-no-rules)), and nobody has judged the completeness of an answer.
- **V1b withholds two true statements on the Claude route in every pass**, and what they say stands nowhere else in the answer: the date
  the change takes effect for 1012.00 and 1745.00 (S3, row 4) and the qualifier on newborn screening for 4700.00 (S2, row 11).
  Proposed fix: render date and value statements from the deterministic confirmation against the brief instead of free model text
  ([#199](https://github.com/erhanuenlue/tarifhub/issues/199)). That reaches the date; the qualifier is no value of the brief and needs
  an answer of its own.
- **Rows 6 and 33 of S3 (the FAMH and the members of the round table) are accepted by every tested variant** and by today's judges. That is a
  shared weakness in checking relations between actors ([#200](https://github.com/erhanuenlue/tarifhub/issues/200)).
- **How the answer is generated was not varied.** Evidence-first generation with atomic claims is a separate experiment with four arms
  (current or evidence-first, each with V0 and with V0 and V1b), not part of this ticket
  ([#201](https://github.com/erhanuenlue/tarifhub/issues/201)).
- **The fresh live statements are unjudged.** The second check reads whether the cited passages support a statement, not whether the
  statement answers the question, and not what the answer leaves out.
- **gemini-4-carbon was cut off at its output limit** on d057 (V2b) and d061 (V2a) of S1, once each. This stays open: neither variant can
  be chosen under the rules, so this ticket does not repair it.
- **The raw logs of the first ticket repeat whole quoted texts.** Erhan's decision of 16 December: a documented limit.
- **`judge_questions.sheet` prints «keine Passage zitiert»** where a statement cites none, also when the code confirmed it on the
  amendment. The hash of the judged sheet is in its key, so that rendering stays.

## Rerun

Offline, from the repository root. In zsh, write `${=RUN}` for `$RUN`.

```bash
export UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv"
RUN="uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python"
$RUN tools/commentary_rag/judge_eval.py labels s2 --sheet docs/evidence/2026-12-16-judge-v2/erhan/facts-guard-mixed-erhan-final.md
$RUN tools/commentary_rag/judge_eval.py labels s3 --sheet docs/evidence/2026-12-16-judge-v2/erhan/blind-sheet-new-questions-erhan-v1.md
$RUN tools/commentary_rag/judge_eval.py tables s2
$RUN tools/commentary_rag/judge_eval.py tables s3
$RUN tools/commentary_rag/judge_effort.py
$RUN tools/commentary_rag/judge_decision.py
$RUN tools/commentary_rag/second_check_replay.py
$RUN tools/commentary_rag/second_check_runs.py counts
$RUN tools/commentary_rag/second_check_runs.py sheet
$RUN -m pytest tools/commentary_rag -q
```

`judge_decision.py` writes the tables of this page and [decision.json](2026-12-17-judge-v2-evaluation/decision.json), which holds every
count with its rows per pass.
