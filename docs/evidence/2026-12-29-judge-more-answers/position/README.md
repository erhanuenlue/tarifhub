# The check on the asked position, measured on new statements

**The check was measured on new statements, there were too few cases to decide, and it stays off on both routes.** Its [rule](../../2026-12-29-position-check/rule.md) calls that «not decidable». It asks for at least 10 statements per route that the checks in use let through and that do not apply to the asked position. There were 2 on the Claude route and 7 on the local route, also after the supplement the rule allows once. What the three passes found stands below, because the rule asks for it. By the rule it decides nothing.

The check itself, its development and its limits stand on [its own page](../../2026-12-29-position-check/README.md).

## Three times

| Time (UTC, 29 December 2026) | What |
|---|---|
| 08:24:52 | the first of the answers it reads is asked for; the last one of the supplement at 16:35:15 |
| 10:14:01 | the frozen check is on main ([`freeze.json`](../../2026-12-29-position-check/freeze.json), commit `e4ff9477`) |
| 17:47:01 | the author's last export: the supplement |

So part of the answers is older than the freeze. Until the last export was committed all of them stayed outside Git, and nobody who built the check opened them. The first pass started at 17:56:58, after both exports.

## What it read

602 statements, each with the author's two answers: 272 from 64 answers to search questions that name a position, 290 from 48 answers of the product to its own question about the change of July 2026, and 40 constructed ones. Nothing was left out: every statement has a usable reply of each check of the product, no question was struck, and both routes finished their supplement.

The 40 constructed statements are true sentences of a commentary beside a question. 20 of them hold for the asked position. The other 20 hold for another position, 10 of the same section and 10 of another one. They were written by Claude before the sheet was built; the author did not know that they were there. They stand in [kontrollen.json](../kontrollen.json) with their key, [kontrollen-schluessel.json](../kontrollen-schluessel.json).

| What the product shows today, by the author's answers | Claude | local | needed |
|---|---:|---:|---:|
| does not apply to the position | 2 | 7 | 10 |
| right | 167 | 85 | 30 |
| not in the cited passage | 10 | 12 | |
| applies, but not fully supported | 0 | 2 | |

Without the supplement there were 2 and 5 that do not apply.

## What the check did

Three complete passes, never averaged. «Withheld» is what the check adds to the gate of today.

| Pass | Claude: does not apply, withheld | Claude: right, withheld | local: does not apply, withheld | local: right, withheld | constructed: does not apply, withheld | constructed: right, withheld |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 1 of 2 | 13 of 167 | 5 of 7 | 2 of 85 | 20 of 20 | 0 of 18 |
| 2 | 1 of 2 | 13 of 167 | 5 of 7 | 2 of 85 | 20 of 20 | 0 of 18 |
| 3 | 1 of 2 | 13 of 167 | 4 of 7 | 2 of 85 | 20 of 20 | 0 of 18 |

- **Constructed statements are easier than real ones.** All 20 wrong ones went in every pass, 8 of them by code alone. Of the nine real ones the check withheld 6, 6 and 5, and none by code alone.
- **What it costs.** 15 right statements were withheld in every pass, 13 of them on the Claude route.
- All 24 statements on which check and author part stand word for word in [differences.json](differences.json).
- **Not its task:** 22 shown statements do not stand in the cited passage by the author's answers. The check withheld none of them; the two other checks answer for that.

The gate of today, before this check: of the 46 statements that do not apply it shows 9, and of the 452 right ones 252.

294 calls in each pass, no technical failure; the passes overlapped, between 17:56:58 and 18:01:38. Calculated cost USD 7.86, 7.84 and 7.87.

## The supplement

14 further selections, 6 on the Claude route and 8 on the local one, written after part 1 had shown that there were too few cases. The author finished all 14 numbers. They count here and in no figure of the [main page](../README.md).

Of its 95 statements the author marked, by route ([afterwards.json](afterwards.json)):

| Route | Statements | belegt | teilweise | nicht belegt | belegt, position «ja» | belegt, position «unklar» |
|---|---:|---:|---:|---:|---:|---:|
| Claude | 51 | 43 | 3 | 5 | 43 | 0 |
| local | 44 | 26 | 9 | 9 | 24 | 2 |

None is supported and holds for another position. All 14 that are «nicht belegt» state a value in Taxpunkte. 13 of them the product's code had confirmed from the Analysenliste: the value is right by the list, and the commentary it cites does not state it.

`score.py` prints `statements_of_the_reserve: 0`, although the supplement is in: it counts what came after the first pass had begun, and here the supplement was in the file before.

## What it does not show

The limits of the rule and of the check hold here too: [What the page does not show](../../2026-12-29-position-check/README.md#what-the-page-does-not-show). Added by this measurement:

- **Two and seven cases say nothing about a rate.** The figures of the first and third column above must not be read as one.
- **All nine real cases come from the product's question about July 2026,** most of them general sentences of section 2.4 on the package of cuts. The search questions gave no shown statement that does not apply.
- The questions of the search answers have no stored brief, so the gate checked them without the official values. For the product's own answers it had them.

## Repeat

```bash
P=docs/evidence/2026-12-29-judge-more-answers/position
S=docs/evidence/2026-12-29-position-check/scripts
python3 $P/build.py --check
scripts/analyst python $S/score.py --answers $P/saetze.json --verdicts $P/urteile.json --reserve-judged --open-results
scripts/analyst python $P/differences.py --check
```

All three are offline. The paid passes were `measure.py --answers <saetze.json> --pass 1`, `2` and `3`; a complete pass is refused.

| File | Content |
|---|---|
| `statements.json`, `equal.json` | every distinct statement with the product's check results; the equal ones that are not listed twice |
| `build.py`, `saetze.json`, `urteile.json` | the input of the check and the author's verdicts, and how they were made |
| `ratings-supplement.json`, `supplement.key.json`, `supplement-answers.json` | the author's export of the supplement, its key and its statements |
| `saetze.check-pass1.jsonl` to `saetze.check-pass3.jsonl` | every raw reply |
| `score-before.txt`, `score.txt`, `saetze.check-results.json` | the count before the first pass, and the count by the rule |
| `differences.json`, `product-runs.json`, `afterwards.json` | where check and author part; what each of the 50 runs of the product wrote; the figures of the supplement |
