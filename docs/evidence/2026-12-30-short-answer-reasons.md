# The short answer on the main page says why

**On `/change-analyst` the step «Antwort» shows why a position changed. A headline based on a reason, description or link between positions keeps its page cut-out. Otherwise, lists of reasons with a point naming the position come first. The excerpt keeps their introductions and the whole matching points. History and the other points remain in the whole answer.**

| | |
|---|---|
| Found | on 30 December 2026, on main `35653bca`. For 4700.00, 1012.00, 1745.00 and the pair 1012.00 with 1745.00, only the date of entry into force appeared beside the values |
| Cause | `excerptOf` in `apps/tarifguard/lib/ai-answer.ts` took the headline and, as its evidence, the first commentary sentence behind that headline. It never looked at the role a sentence was approved in. A headline that begins «Ab dem 1. Juli 2026» rests on the sentence of entry into force, so that sentence was the only one shown |
| Not the cause | the approvals, the search, the answer itself: the whole answer under «Ganze Antwort mit allen Belegen» held every missing sentence |
| Change | the console alone. No approval, no recorded answer, no text of the service and no measurement changed |

## Why the order changed

The first version (`55caba9a`) showed all four reasons for 4700.00 in commentary order, with two statements of history between them. The reason for cutting the tariff by CHF 5 stood last, after the earlier recommendation of CHF 10. It was the first point of a list on page 5. The other two points concern ten other analyses. On 31 December 2026 the excerpt changed to put the point about the position beside the tariff.

## The rule

1. If the headline itself rests on a sentence approved as «Grund», as «Beschreibung» or as the link between two positions, nothing is added. That holds for 4700.00 with 1368.00 and for 1368.00: both look as before.
2. Otherwise the excerpt includes every approved reason for each position. Lists with a point naming that position come first. The remaining reasons follow. Both groups keep the order of the whole answer. Where there is no approved reason, the excerpt shows the approved descriptions.
3. Split a list at each ` • `. For a bridge of kind `a` for the position, look for the position number in each point. For kind `c`, look for the bridge text with surrounding whitespace removed. The introduction and other bridge kinds do not count. If any points match, keep the introduction and every matching point verbatim. If all or none match, keep the entire list. Only a list with a match moves to the front.
4. History stays in the whole answer. The evidence for the headline, usually the sentence of entry into force, follows the reasons or descriptions. This keeps the date from which a document is valid separate from the date from which the change applies.
5. Select points separately for each position before combining quotations. Two approvals share a quotation only if the role, displayed words and all source locations agree. A heading names the position if the quotation applies to just one position of a pair.
6. Without an approved explanation the short answer says so in the words of the answer.

The original marker still covers the whole approved list. A complete list keeps its usual notice. Where points are omitted, the line below the list reads «Aus einer Aufzählung des Kommentars: Hier steht nur der Teil zu dieser Position. Die übrigen Punkte stehen in der ganzen Antwort.»

The headings come from the whole answer. Each quoted part opens its marked place on the page of the BAG. If two parts are on the same page, the links distinguish the markers by part or footnote number.

| Question | Before | Now |
|---|---|---|
| 4700.00 | date of entry into force (page 5) | introduction and first point on the CHF 5 cut (page 5), three further reasons (page 4), then entry into force (page 5) |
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
| with a list of reasons in which at least one point names the position (4700.00) | 1 |

Compared with `55caba9a` on the same 174 single answers and both pairs, only the excerpt for 4700.00 changed.

## Limits

- For 4700.00 the four quotations under «Grund der Änderung» total 1394 characters, down from 2262 including the history. These counts exclude headings, notices and links. At 1280 x 720 it is the only one of the six that has to be scrolled. The first quotation fits in the window without scrolling.
- One reason on page 4 refers to «den Vorschlag». The recommendation it refers to appears only in the whole answer.
- For 4700.00 with 1368.00 the headline explains the link between the positions. The cut-out shows the same passage as the first reason for the increase to 1368.00. The other two reasons and the four reasons for the cut to 4700.00 remain in the whole answer. For 1368.00 alone the headline explains the increase and the same two further reasons remain in the whole answer.
- Some other positions need an official text, table, note or column heading alongside a quotation. The main page would have to show those parts before offering such a position. A test checks every commentary card in the six recorded answers, including the pair cards and those outside the excerpt, for those dependencies and attached footnotes.
- The checks cover selection and attribution. They do not measure whether readers find the answers complete or useful. Added on 31 December 2026: the author judged the six short answers himself, in three rounds ([record](2026-12-30-short-answers-judged.md)); he knows the answers.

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

In a checkout with the first version in its Git history, compare the two versions on the same file. Run from the repository root after the preceding command.

```bash
old=$(mktemp -d)
git show 55caba9a:apps/tarifguard/lib/ai-answer.ts > "$old/previous.ts"
node --experimental-strip-types --input-type=module - "$old/previous.ts" <<'JS'
import { readFileSync } from "node:fs";
import { isDeepStrictEqual } from "node:util";
import { excerptOf } from "./apps/tarifguard/lib/ai-answer.ts";
const previous = await import(process.argv[2]);
const answers = JSON.parse(readFileSync("/tmp/all-answers.json", "utf8"));
for (const [id, answer] of Object.entries(answers)) {
  const before = previous.excerptOf(answer, answer.question.positions);
  const after = excerptOf(answer, answer.question.positions);
  if (isDeepStrictEqual(before, after)) continue;
  const length = (e) => e.sentences.filter((c) => ["grund", "vorgeschichte"].includes(c.role)).map((c) => c.text).join("").length;
  console.log(id, length(before), length(after));
}
JS
```

## Tests

Use the answers built above. The browser tests use the recorded answers.

```bash
cd apps/tarifguard && ALL_ANSWERS=/tmp/all-answers.json npx vitest run tests/unit/ai-answer.test.ts tests/unit/ai-answer-stage.test.tsx tests/unit/ai-answer-roles.test.tsx
npx playwright test e2e/ai-answer.spec.ts e2e/ai-views.spec.ts e2e/ai-page.spec.ts
```
