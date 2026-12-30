# The short answer on the main page says why

**On `/change-analyst` the step «Antwort» showed the date of entry into force where the approved commentary gives a reason. Where the headline does not already rest on a reason, it now shows every approved reason of the position, or what the commentary describes where it names no reason, verbatim and with its page.**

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

The headings are those of the whole answer. These sentences take the place of the cut-out page, and the link behind each opens the page of the BAG with the sentence marked.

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

- The answer to 4700.00 is long: four reasons and two sentences of history with 2262 characters. At 1280 x 720 it is the only one of the six that has to be scrolled. Its first reasons stand in the window without scrolling.
- Some approved sentences of other positions belong together with an official text, a table or a line that names the column. None of the six has one, and a test fails if that changes. The short answer would have to show those parts before the main page may offer such a position.
- The checks cover selection and attribution. They do not measure whether readers find the answers complete or useful.

## Commands

```bash
scripts/analyst python docs/evidence/2026-12-30-short-answer-reasons/all_answers.py /tmp/all-answers.json
cd apps/tarifguard && ALL_ANSWERS=/tmp/all-answers.json npx vitest run tests/unit/ai-answer.test.ts tests/unit/ai-answer-stage.test.tsx tests/unit/ai-answer-roles.test.tsx
npx playwright test e2e/ai-answer.spec.ts e2e/ai-views.spec.ts e2e/ai-page.spec.ts
```
