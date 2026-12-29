# The reviewed reader in the import: rule fixed before the judgement

Written on 29 December 2026, before the author had judged one of the new cases and before any model had read one of them. This file and
the two files named at its end do not change afterwards.

## Question

The import of the Change Analyst lets a small local model read the BAG commentary and link each official change to the sentences that give
its reason ([ADR-035](../../adr/035-edition-import-section-reading.md)). On 24 December the author confirmed 3 of the 8 reasons it shows for
July 2026. The [experiment of 28 December](../2026-12-28-reason-review.md) found that a larger model with a second model as its critic reads
better. May the import use these two in place of the small one?

The answer is `reviewed` or `local`. It is `reviewed` only if all conditions below hold. No condition can make up for another.

## What is measured

The reader as it is built into the import, not the experiment's own program.

- **Reader:** `claude-sonnet-5-6`, effort medium, at most 16,000 output tokens, one request for one change and one section. It answers for
  every sentence of the section. The instruction is the one written by hand for the experiment, byte for byte.
- **Critic:** the same model and settings, one request for each sentence the reader calls a reason, with the critic's instruction of the
  experiment. It can only strike a sentence. Only «bleibt» stays.
- **Code** decides which pairs of a change and a section are asked: those the import's own link rule can hold. In the section of another
  position a reason must also name this change, as today. The list of words that give a reason and the rule on foreign position numbers do
  not apply, because the critic takes their place.
- **The change** is told by code from the two official lists (`reviewed_change.py`). In the experiment a model had drafted that sentence.
- An answer that is cut, refused, no JSON of the schema, or leaves a sentence out is asked for once more. If the second one cannot be used
  either, the reading counts as unread. A request without an answer (no connection, a server error) is no answer: the run stops and goes on
  later with what is missing.

Three passes over all cases. Each answer is written once and never asked for again. No run is repeated for a nicer number.

## The three sets, counted apart

| Set | Cases | Judged | What it can show |
|---|---:|---|---|
| **N**, new | 16 changes with a section, 22 pairs | on the sheet of 29 December, after this rule | whether it shows a wrong reason |
| **U**, untouched | the 30 changes of the experiment that no instruction was written with, improved with or chosen with | 28 December, blind | whether it finds the reasons |
| **K**, known | the ten changes of July 2026 | 24 December, blind | whether the page of the product gets better |

**N** holds every pair of a machine-made change and a section that the import asks about and nobody has judged: 15 cases from the step from
1 July 2025 to 1 January 2026 and one from July 2026. Four groups with the same edit are one case. The commentary of January 2026 is not
new to the project. The search for a better instruction read it, but that search kept the instruction by hand, so nothing of it is in use
here. New are the texts of the changes, the pairs and the judgement. In section 3.1 the experiment had judged sentences written by hand about
the positions for rare genetic diseases, 6206.60 and 6604.50. Code tells more of these changes, but their subject is not new. So the five
cases of section 3.1 (N07 to N11) count as **repeated**, and N has to hold without them too.

**U** carries the finding. All sections of the commentaries that are open to us have been used, so no fresh change with a reason is left
without opening protected documents. The reader and the critic have read these 30 before, once with the critic: 19 were error-free. This is
why they are read again with the program of the import, in three passes. No pair of official lists belongs to them, so the two rules of code
(which pairs are asked, sections of another position) have nothing to act on here; none of the 30 stands in a section of another position.

**K** can only stop it. The instructions were written with these ten in view, so a good number there is worth little and is no argument for
switching on.

Three more changes of January 2026 were judged in the experiment (1583.00, 1619.00, 3489.00). They are read and reported apart. They play
no part in the decision, and neither do the other six of that edition.

## Conditions

A sentence is *wrongly shown* if the reader shows it as a reason and the author did not tick it. A case with several groups shows a sentence
if one group shows it. A reason counts as found with the share of the groups that show it: nine of ten groups count 0.9. A case is
*error-free* in a pass if every group shows exactly the ticked sentences, none included.

1. **N.** At least 12 of the 16 cases are judged and decidable, and at least 8 of the 11 that are not repeated. In every pass at most one
   of the 16 shows a wrong sentence, and so at most one of the 11.
2. **U1.** More of the 30 are error-free than with the small reader of the experiment (7 of 30), by the exact two-sided sign test with p
   below 0.05. Error-free here means in at least two of three passes, as in the experiment.
3. **U2.** Over the three passes together at most 3 sentences are wrongly shown on the 30.
4. **K.** In every pass at most 2 sentences are wrongly shown on the ten changes of July 2026 (today 5), and at least 5 of his 10 reasons are
   found, counted by the share of the groups (today 3, counted the same way).
5. **R.** At most one reading of all is unread, and none in the first pass.

If all hold, the console shows the reading of the **first pass**. It is not chosen by its result.

If one fails, the import keeps the local reader, the result is written down with the cause, and nothing is tuned and measured again on
these cases.

Reported beside it, without a part in the decision: today's local reader on N and K, once; sentences missed; sentences that describe the
change; time, tokens and cost.

## Before switching on

Three checks that are no measurement. Each stops the switch.

- The passages of the demo question (4700.00 and 1368.00) are compared under both readers. No sentence may stand as a reason that the
  author filed as earlier history or as not to be shown, and none of the passages he released may be missing.
- The approvals, the stored runs and the six prepared questions give the same answers before and after, byte for byte.
- An import without a key still runs with the local reader and says so.

## The sheet

It shows each case as the reader gets it: the change as code tells it, the positions, and every sentence of the section with the printed
page beside it. It shows no answer of a model and says nothing about earlier judgements. A reason explains why the particular change
occurred (ADR-035). A sentence that only repeats the change is no reason. A case that he marks as not decidable or does not finish is left
out and counted.

The session gets the export only after the program, the instructions and the settings are committed. From then on they do not change.

## Source

The author admitted the workbook of 1 July 2025 (SHA-256 `3bd3020c6d6a14ff5cce81b92a459eacde1de058eb057b5b350f18639c014f61`) on 29 December
2026, for this measurement only, as the state before 1 January 2026. The product does not import or show it. The commentary of July 2025 is not used.

## Limits known in advance

- One judge, who has read these commentaries for other questions.
- The new cases lie in five sections, so they hang together. They test wrong reasons far better than missing ones.
- One wrong case in 16 is compatible with a true rate of up to 26 % (one-sided, 95 %, as if the cases were independent, which they are not).
- N holds only changes of a text. No new position and no change of tax points is among them.
- The combination of reader and critic was picked after its result on the 30 was known. Three new passes correct chance in the answers, not
  this choice.
- The judge sees the section's heading and sentences as printed. The program's cut leaves the end of one heading in the first sentence of
  section 2.1 and two footnote marks in the text.
- One language, one kind of document.

## Fixed with this rule

| File | SHA-256 |
|---|---|
| `cases.json` | `d95dc768f1f9031af955220a9d2d9c4175d5439fa751e5a2ccd132c5d65df813` |
| `score.py` | `6aae12aa021276c589274ebebd9bcb970cdefaec699cad3a5f5215c71337cf04` |
