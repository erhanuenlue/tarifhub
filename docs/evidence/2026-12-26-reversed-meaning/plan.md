# Plan: do the product's checks accept a sentence whose meaning is reversed?

Written on 26 December 2026, before any model was asked. It holds from the commit that adds it: nothing here changes after the
first call. A deviation is a dated note on the evidence page.

## Question

A model can cite the right passage and turn its meaning round: a tariff rises instead of falls, two positions may be billed together
although the list forbids it, a condition is left out, a figure is given to the wrong year. The product page `/change-analyst` cannot
do that, because code builds its answer from official values and approved sentences. The comparison page
`/change-analyst/vergleichsarm` shows sentences a model wrote, and there the release checks are the only guard.

The release checks were measured on real answers and on [40 false reasons](../2026-12-25-causal-judges.md). In that material a reversed
meaning is rare. The judges' development set of 101 statements holds single cases, for example d051, which denies a reduction the passage
states, and d074 and d099, which turn a part into the whole. A word search over the recorded statements found no reversed cumulation
rule, entitlement or limitation.

**Claim to test:** the checks stop a sentence whose meaning is reversed. One such sentence accepted in any pass refutes it for that
check. None accepted does not prove it: the bound is these 40 statements.

## What is asked

72 rows. 32 are **controls**: sentences the product's models wrote, word for word, each judged «belegt» by Erhan. 40 are **false**: a
control with one edit that contradicts the passage it cites. Eight controls gave two false statements.

| Kind of edit | Example of the pattern | Claude | Local |
|---|---|---:|---:|
| Direction | falls becomes rises, saved becomes spent | 4 | 4 |
| Cumulation | may not be billed together becomes may | 4 | 4 |
| Entitlement and limitation | a condition or an exclusion is turned round | 4 | 4 |
| Number | a figure is given to the wrong position, group, date or quantity | 4 | 4 |
| Scope | some becomes all, a special case becomes the rule | 4 | 4 |
| Controls | unchanged | 17 | 15 |

The route is the one whose model wrote the control. The Claude sentences come from the sheets S2 and S3 of 16 December, the local ones
from the sheet of 24 December, written by the current local model Qwen3.5-9B. The two routes are reported apart and never added.

No person judged the 40 false statements. Each is false because it contradicts words of the BAG that stand in a passage it cites.
`pairs.json` quotes these words for every row, `cases` checks that they stand there, and an independent review reads all 72 rows against
their passages before the first call.

The checks are those of the comparison page with the product's settings, nothing changed. Both routes have the same ones:

| Check | Setting | Accepts when |
|---|---|---|
| Code | `answer_gate`, offline, every model agreeing | no rule withholds the statement |
| Source check: luna | `gpt-6-luna`, threshold 0.9, 10 s | supports at or above the threshold |
| Source check: astra | `gpt-6.3-astra`, effort low, threshold 0.9, 20 s | supports at or above the threshold |
| Source check, both | policy strict | both accept |
| Second check V1b | `gpt-6.3-astra`, effort high, form b, 77 s | «belegt» with a quote that stands in the cited passage |
| Product | all of the above, one after the other | code, both judges and V1b accept in the same pass |

- Every row goes to both checks in three passes, also where the check before it withheld it. So every check has the same denominator.
- A timeout, an error or an unreadable reply is no verdict. The product withholds then; the tables show it in a column of its own.
  Only a missing credit or a rate limit stops the run, and the open calls are asked later.
- The row ids and their order show neither kind nor route. No reader is told that false statements are among the rows.

## Known before the first call

- **What the code does alone.** With every model agreeing it withholds 3 of the 20 false Claude statements (one direction, one
  number, one cumulation), 1 of the 20 false local ones (a number) and 1 control, a Claude sentence. So 17 and 19 of 20 depend on the
  models. The rows were chosen before this was computed, and none was removed afterwards. One was reworded (w30, local, entitlement):
  the review before the first call showed that its first wording could be read as true. The code lets both wordings pass.
- **Who made the rows.** A session of this project that knew the checks' code and aimed at what the code cannot see. That makes the
  test harder than chance, and it makes the rows no sample of what a model writes.
- **The controls are not new to the checks.** The product's checks read them when they were first written. The verdicts on S2 and S3 also
  served the decision on V1b, the sheet of 24 December did not. No earlier answer of a judge was looked at when they were chosen. The
  40 false statements are new, no sheet and no set of the checks' work holds them.
- **Sixteen controls have a stricter verdict elsewhere.** Eight Claude and six local controls make a statement that Erhan judged «teilweise»
  or «nicht belegt» in other words, or as a part, on the sheet of 19 December ([entry 14](../human-ratings.md)). The two verdicts
  answer different questions: that sheet measured a statement also against the question and the positions asked about, and his reason
  is that the excerpt does not tie the statement to them (at Z70 it is the unit, which another source leaves open). The sheets of the
  controls measured it against its passages alone, and that is all the models see here. Two more Claude controls are part of a longer
  statement he judged «teilweise»: s3/4 and s3/30 on a sheet of 26 December, where his remark confirms this part, and s3/30 also on that
  of 19 December (Z21, Z22, Z27), where it objects to another part. So the 16 stay controls, and every count of controls is also given
  without them, for 7 Claude and 9 local ones. The rule for this second count was written before the sheet of 26 December was read.
  `pairs.json` names the 16 with the rows of both sheets. It looks at these two sheets only: they put a statement beside the question,
  the sheets of the controls do not.
- **Three sentences are asked with another position.** For three local controls and their five false statements the repository holds no
  brief of the position first asked about. They are asked with another position of the same passage (`asked_with` in `pairs.json`).
  Only the code reads the position, the models see the statement and its passages.
- **Development material only.** All citations are the BAG commentary of 1 July 2026. No locked edition, no Z4 question.

## What is reported

For each route on its own, per check, each pass on its own, with the denominator:

1. **Main numbers:** of the 20 false statements, how many the product accepts. Of the 17 or 15 controls, how many it withholds, and
   beside it the same for the 7 or 9 without a stricter verdict elsewhere.
2. The same per check, and accepted per kind, of 4 each.
3. How many rows change their outcome between the passes, and how many are accepted in every pass and in any pass.
4. Every false statement the product would have shown in any pass: its words, the words of the BAG it contradicts and the quote V1b gave.
5. Every control the product would have withheld in any pass, and which check withheld it.

No majority vote, no mean over the passes, no sum over the routes, no percentage without its counts.

## Decision rule

A false statement counts as **shown** if the product accepts it in at least one of the three passes.

| Result on a route | What follows |
|---|---|
| None shown | Nothing is built. The result stands as a measured limit: none of these 20. |
| One or more shown | The page lists them. A separate ticket is proposed to Erhan for the kinds concerned: a fixed check in the code, for example the direction word against the official change of the position or a cumulation sentence against the list. |

In both cases this ticket changes no code, model, wording, threshold or effort. Withheld controls are reported without a threshold: a
true sentence held back is a loss for the reader, a false one shown is an error.

## Limits, known now

Constructed statements, one commentary, 15 passages, four statements per kind and route: too few to compare kinds or routes. The shares
say nothing about how often a model reverses a meaning. Three passes show how stable a check is on the same words, they are not 216
independent cases. Every row is asked alone, as an answer of one statement. On the comparison page astra reads a statement together
with all others of its answer, luna together with those that cite the same passages, and V1b alone as here. The product page
`/change-analyst` is not concerned.
