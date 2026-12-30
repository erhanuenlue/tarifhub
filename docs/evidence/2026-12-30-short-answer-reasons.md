# The short answer on the main page says why

**On `/change-analyst` the step «Antwort» now shows the approved reasons or description where it used to show just the date of entry into force. A headline based on a reason, description or link between positions keeps its original page cut-out.**

| | |
|---|---|
| Found | on 30 December 2026, on main `35653bca`. For 4700.00, 1012.00, 1745.00 and the pair 1012.00 with 1745.00, only the date of entry into force appeared beside the values |
| Cause | `excerptOf` in `apps/tarifguard/lib/ai-answer.ts` took the headline and, as its evidence, the first commentary sentence behind that headline. It never looked at the role a sentence was approved in. A headline that begins «Ab dem 1. Juli 2026» rests on the sentence of entry into force, so that sentence was the only one shown |
| Not the cause | the approvals, the search, the answer itself: the whole answer under «Ganze Antwort mit allen Belegen» held every missing sentence |
| Change | the console alone. No approval, no recorded answer, no text of the service and no measurement changed |

## The rule

1. If the headline itself rests on a sentence approved as «Grund», as «Beschreibung» or as the link between two positions, nothing is added. That holds for 4700.00 with 1368.00 and for 1368.00: both look as before.
2. Otherwise each position asked about gets all its sentences approved as «Grund», normally in the order of the whole answer. Where there is none, it gets those approved as «Beschreibung».
3. If the commentary prints approved history between two reasons, the excerpt follows the printed order of those reasons and the intervening history. The heading «Vorgeschichte laut Kommentar, kein aktueller Entscheid» separates a proposal from the decision. History before the first reason or after the last one stays in the whole answer.
4. After them stands the sentence the headline rests on, usually the one of entry into force. So the date from which a document is valid and the date from which the change applies stand under two headings.
5. The excerpt keeps every selected sentence whole and never picks one reason from several. Two approvals share one quotation only when role, wording and the exact places of all its parts agree. The same words elsewhere keep their own page links. For a pair, the heading names the position if a quotation applies to only one of the two.
6. Without an approved explanation the short answer says so in the words of the answer.

The headings come from the whole answer. Each quoted part opens its marked place on the page of the BAG. If two parts are on the same page, the links distinguish the markers by part or footnote number.

| Question | Before | Now |
|---|---|---|
| 4700.00 | date of entry into force (page 5) | four reasons and, between them, the recommendation that one of them speaks of, marked as history (pages 4 and 5), then entry into force |
| 1012.00, 1745.00, and both together | date of entry into force (page 4) | which reference document was replaced, and that the new version has been valid since 1 February 2026 (page 3), then entry into force on 1 July 2026 (page 4) |

## More than the six questions

The main page offers six prepared questions. [all_answers.py](2026-12-30-short-answer-reasons/all_answers.py) built 170 answers offline and loaded the four recorded single answers and both pairs. The counts below cover the 174 single positions. A unit test compared the excerpts with the approved sentences in each answer. During code review, the excerpts for all nine positions with descriptions only and ten positions with reasons were also compared with their whole answers.

| Of 174 changed positions | |
|---|---:|
| with at least one approved reason | 164 |
| without a reason, with an approved description | 9 |
| with neither (1762.00): the commentary does not name the position, and the notice says so | 1 |
| headline rests on the sentence of entry into force, so the old rule left the explanation out | 172 |
| headline rests on a reason already (1368.00) | 1 |
| with approved history between two reasons (4700.00: the recommended CHF 10 and the CHF 85 million of that proposal, before the decided CHF 5) | 1 |

## Limits

- The answer to 4700.00 is long: four reasons and two sentences of history with 2262 characters. At 1280 x 720 it is the only one of the six that has to be scrolled. The first reason fits in the window without scrolling.
- For 4700.00 with 1368.00 the headline explains the link between the positions. The four reasons for the cut to 4700.00 remain in the whole answer. For 1368.00 alone the headline explains the increase, and the other two reasons remain in the whole answer.
- Some other positions need an official text, table, note or column heading alongside a quotation. The main page would have to show those parts before offering such a position. A test checks every commentary card in the six recorded answers, including the pair cards and those outside the excerpt, for those dependencies and attached footnotes.
- The checks cover selection and attribution. They do not measure whether readers find the answers complete or useful.

## How to repeat the comparison

From the repository root, build the file and print each excerpt beside its whole answer. The first nine have descriptions only. The other ten cover the different combinations of commentary sections and numbers of parts in a reason. Compare each quotation with its role, positions and source pages. For a headline with a page cut-out, compare its approvals with the commentary cards.

```bash
scripts/analyst python docs/evidence/2026-12-30-short-answer-reasons/all_answers.py /tmp/all-answers.json
node --experimental-strip-types --input-type=module <<'JS'
import { readFileSync } from "node:fs";
import { excerptOf } from "./apps/tarifguard/lib/ai-answer.ts";
const answers = JSON.parse(readFileSync("/tmp/all-answers.json", "utf8"));
const sample = [
  "1012.00", "1013.00", "1281.10", "1288.00", "1474.10", "1653.00", "1744.00", "1745.00", "1777.00",
  "1006.00", "1245.00", "1779.00", "4707.10", "6107.35", "6203.56", "6206.56", "6237.56", "4700.00", "1368.00",
];
for (const id of sample) {
  const answer = answers[id];
  console.log(JSON.stringify({ id, excerpt: excerptOf(answer, answer.question.positions), answer }, null, 2));
}
JS
```

## Commands

```bash
scripts/analyst python docs/evidence/2026-12-30-short-answer-reasons/all_answers.py /tmp/all-answers.json
cd apps/tarifguard && ALL_ANSWERS=/tmp/all-answers.json npx vitest run tests/unit/ai-answer.test.ts tests/unit/ai-answer-stage.test.tsx tests/unit/ai-answer-roles.test.tsx
npx playwright test e2e/ai-answer.spec.ts e2e/ai-views.spec.ts e2e/ai-page.spec.ts
```
