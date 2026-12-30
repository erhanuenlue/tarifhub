# The reviewed reader with two added rules, tried once and still switched off

**Both wordings dropped the earlier history at the two demo positions, but both lost a required reason too often and showed more wrong reasons elsewhere. The small local model still reads the commentary at import on both routes.**

| | |
|---|---|
| Question | On [29 December](2026-12-29-reviewed-reader.md) the larger reader and its critic met the five measurement conditions. The demo passage check stopped the switch. Can they leave out the earlier history without losing reasons elsewhere? |
| Change | The reader and the critic each get two added rules. A sentence about another change can explain this one if the text connects them. A request or recommendation can be earlier history even when it concerns the right position. The two wordings differ on how to recognise that history. |
| State | `decision` in `tools/commentary_rag/import_reader.json` is still `local`. Neither wording is in use. |
| Reference | The [approval sheet of 20 to 23 December](2026-12-20-evidence-answer/approval-sheet.md) supplies the excluded sentences and the required reason for 1368.00. The author marked the other reasons on [24 December](2026-12-24-section-reader.md) and [28 December](2026-12-28-reason-review.md). Nobody judged anything new. |
| Rule | [One round](2026-12-30-reader-history/rule.md), committed at `48d0085f` before the first answer. Only a wording that met all four points could go on. |

## What this can show

The [measurement of 29 December](2026-12-29-reviewed-reader.md#the-result) stands. In that first run the larger reader was error-free in at least two passes on 19 of 30 changes, the small reader on 7. The paired test gave p = 0.00049. Counting the changes of a section together gave [9 sections in favour and 0 against](2026-12-29-logic-check.md), p = 0.0039.

The planned repetition on the same 46 cases would have checked for a loss on previously read cases. **No wording qualified.** There is no repetition result by case or by section, and none of the four checks before switching on ran. The comparison page, the approvals and the stored runs are unchanged.

The original demo check also rejected a reader when a passage approved in another role lost its place among the first five. That flaw came to light after the result was known. In the [counter-check](2026-12-30-reader-history/counter-check.json) even a reader with exactly the approved reasons had five such findings. The corrected check still rejects the reading of 29 December on four grounds and the local reading on six. It still requires every previously selected passage with an approved reason to stay and forbids earlier history or excluded sentences as reasons.

## The trial (development)

On 30 December 2026 each instruction ran for three passes. Each development pass covered 24 July pairs of a change and a section and 26 changes used for learning and selection in the earlier experiment. None of the 46 cases reserved for the repetition was in the trial. The first instruction ran alongside A and B as the development baseline. The [table](2026-12-30-reader-history/trial/table.json) follows from the stored answers.

| Development trial, all three passes | First instruction | A | B |
|---|---:|---:|---:|
| 1 · Of 12 excluded sentences for 4700.00, those shown as reasons (passes) | 2.4/S3 (3), 2.5/S8 (3) | None | None |
| 1 · Of 15 excluded sentences for 1368.00, those shown as reasons (passes) | 2.5/S9 (2), 2.5/S12 (3) | None | None |
| 2 · Required reason 1368.00, 2.5/S16 (passes) | 0/3 | 3/3 | 3/3 |
| 2 · Required reason c045, S4 (passes) | 3/3 | 0/3 | 1/3 |
| 2 · Required reason c045, S6 (passes) | 3/3 | 3/3 | 3/3 |
| 3 · Wrong sentences on the 36 judged cases | 10 | 21 | 22 |
| 3 · Reasons found on those cases, of 162 | 126.6 | 135.9 | 143.5 |
| 4 · Unread pairs or changes | 0 | 0 | 0 |

**Why both stopped in development.** Each required reason had to survive at least two passes. In c045 the reader with A never proposed S4. With B it proposed S4 every time, but the critic struck it in [pass 2](2026-12-30-reader-history/trial/answers/B-2.jsonl) and [pass 3](2026-12-30-reader-history/trial/answers/B-3.jsonl).

The [development example](../../experiments/reason-review/data/cases.json) puts the instruction and the reference in tension. In section 2.1 of July 2025, S4 gives the funding shortfall and the first request. S5 says the department refused that request. S6 describes the renewed request that succeeded. The author marked both S4 and S6 as reasons. The critic in B's third development pass called S4 the first, rejected request. It may have treated the entire sentence as history, including the shortfall. The fixed rule still requires S4. Even setting this example aside, both wordings failed point 3 independently.

The development rule also allowed no increase in wrong sentences and a loss of at most three reasons. Both wordings found more reasons, but both exceeded the limit on wrong sentences. A wrong sentence counts once per case per pass if any group shows it. A marked reason earns the fraction of groups that show it. Neither gain can offset a failed point.

## Limits

- These cases helped develop the instructions. They cannot establish how either wording would do on a fresh commentary.
- One person judged reasons in one language and one kind of document. The added rules address two positions in a single commentary.
- In the first measurement the 16 new cases covered ten distinct changes in five sections. In four cases the import did not offer the section the author identified as giving the reason. No reader can select a sentence it never receives.

## Files and commands

The [rule](2026-12-30-reader-history/rule.md) links the reader and critic instructions for A and B. [trial.py](2026-12-30-reader-history/trial.py) asks and counts. [demo_passages.py](2026-12-30-reader-history/demo_passages.py) identifies the excluded sentences. [repeat.py](2026-12-30-reader-history/repeat.py) supplies the instruction and storage helpers. The programs for the first-pass load and the import were not needed.

Before the first development answer, a test with invented readings showed that a failed reading could count as error-free when the author marked no reason. The table now preserves the reading status. This count does not decide which wording goes on.

The development run in `trial/answers/` (commit `2eb0e1d7`) took about 25.7 minutes from the first request to the last answer. Every answer named `claude-sonnet-5-6` and ended with `end_turn` on the first attempt. The 450 reader calls and 1,012 critic calls used 3,622,267 input and 764,557 output tokens. The recorded costs sum to USD 14.890104. The run needed no restart.

To reproduce the development table offline from the saved answers, run

```bash
scripts/analyst python docs/evidence/2026-12-30-reader-history/trial.py count
```
