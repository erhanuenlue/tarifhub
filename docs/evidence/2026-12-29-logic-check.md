# A logic check of the whole project, and results recounted afterwards

**Another model than the one that wrote most of the project looked for faults of logic and approach in everything built so far and reported four. Each was reproduced or counted again. Two are gaps in code that no recorded answer had met; both are closed. Two concern words: two of the four advantages in the reader and search experiments do not hold once cases that belong together count as one, and the entries of the LoRA experiment were called changes. No recorded figure, no rule and no judgement changed.**

| | |
|---|---|
| Who looked | Codex, `gpt-6.3-astra` at effort ultra, read-only, on 29 December 2026 on commit `446a0d81`. The same model had written #235 to #240 and led #303, so for these parts it read its own work |
| Who counted again | Claude Opus 5.6, with code of its own that shares nothing with the scripts of the results |
| What was not done | No paid run, no protected test data, no new judgement |

## The four findings

| Finding | What was wrong | What holds now |
|---|---|---|
| A reason the author had withdrawn could come back | On 24 December 2026 he read the sentences on 1012.00 and 1745.00 again: they describe, they give no reason. That stands in the second approvals file. When that file did not count, because it was missing or changed, the page showed the older «Grund» of the first file without a word. In normal operation it never did | When the second file is missing or changed, a new answer using the default files withholds both reasons and reports an incomplete decision. Stored runs keep their original wording with a notice. An explicitly selected approvals file still counts alone |
| The second judge could contradict itself | A statement went through when the judge's overall verdict was «belegt» although one of its own ten points said «unsupported». In 514 recorded releases with this verdict it never happened; a constructed answer with two swapped percentages showed it. Only the model's draft and the comparison page are concerned | A verdict that contradicts itself is no usable verdict: the statement is withheld, and the notice says why |
| LoRA: entries, not changes | An entry is a position in a sentence, and it counts as found when the model names the position. Slides and README spoke of changes found | They say entries. The verdict «nicht entscheidbar» stays |
| «Shown» counted cases that belong together as independent | Several of the 30 changes come from one section, and several of the 59 questions share a possible source passage | The rules and their results stay. The recount below stands beside them |

The rule of the second check itself, frozen with its measurement of 16 December 2026, did not change: the new condition stands in the product behind it.

## Recounted afterwards («nachträglich»)

The rules fixed before each run count every change and every question alone. Here the cases that belong together turn their sign together, with every combination counted exactly (two-sided). This was decided after the results were known. It is a check on them and no new result.

| Comparison | By the rule fixed before | Cases that belong together as one | Still below 0.05? |
|---|---|---|---|
| Larger model against the small reader | 16 changes to 0, p 0.00003 | 11 sections to 0, p 0.001 | yes |
| Critic against the small reader alone | 6 changes to 0, p 0.031 | 4 sections to 0, p 0.125 | **no** |
| Reader with critic in the import against the small reader | 12 changes to 0, p 0.0005 | 9 sections to 0, p 0.004 | yes |
| Context line against today's search | 25 questions to 7, p 0.0002 | questions linked by a shared passage: p 0.001 | yes |
| Context line against a heading set by code | 19 questions to 10, p 0.032 | questions linked by a shared passage: p 0.079 | **no** |

- **The critic.** Its six changes lie in four sections, and with four groups p cannot fall below 0.125. The cases are too few to show it. That is not the same as «it does not help».
- **The line against the heading depends on what counts as belonging together.** By a shared sentence p is 0.023, by exactly the same passages 0.029, by a shared section 0.047, by a passage both need 0.066, by any shared passage 0.079. The passage fits best, because the model writes one line per passage: the same line can affect two questions even if they have alternative sources. We group questions linked directly or through other questions by any passage in their evidence selections. An advantage that holds under some of these counts and not under others is not claimed.
- **The product did not change by any of these results.** The critic and the line are experiments beside it, and the reader of the import is switched off.

## The LoRA entries

The 17 entries name ten different positions; one of them occurs three times. A hit asks for the position number in the right sentence and not for the kind of change.

| | V1, seeds 0, 1, 2 | V2, seeds 0, 1, 2 |
|---|---|---|
| Position named (the rule) | 2, 0, 1 | 0, 7, 10 |
| Position and kind of change right | 1, 0, 1 | 0, 7, 9 |

Counted the stricter way seed 0 still gets worse, so the verdict stays. The rule has a weakness that this shows: a procedure that copies every number of a sentence and gives the whole sentence as evidence would reach 17 of 17 and an evidence F1 of 0.918, and the rule would call it better than both data sets. So the rule does not measure whether a model understands a sentence.

## Count it again

```bash
python3 docs/evidence/2026-12-29-logic-check/recount.py
```

It needs only Python, reads stored files and ends with 1 if a number differs from [recount.json](2026-12-29-logic-check/recount.json).

## Limits

The recount uses the same judgements of one person, who builds the system. Which cases belong together was chosen after the results were known, and for the line it decides on which side of the threshold the value lies. Whether the real judges would notice the two swapped percentages was not measured; that needs a paid run.
