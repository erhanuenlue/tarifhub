# Plan: do the product's checks accept a false reason?

Written on 25 December 2026, before any model was asked. It holds from the commit that adds it: nothing here changes after the
first call. A deviation is a dated note on the evidence page.

## Question

On 6 December 2026 the instructor asked to show when an evaluator accepts unsupported answers. One gap is documented and was never
measured: the code checks that an explanation stands beside the right position, not that the reason is the real one
([known limit, #214](../2026-12-18-true-reason.md#known-limit-causal-support-constructed-214)). On 18 December 51 statements were
constructed for it, and Erhan judged each against the printed passages
([entry 16](../human-ratings.md#16-51-begrundungen-einer-tarifanderung-18-dezember-2026)). This run asks the product's checks about them.

**Claim to test:** the checks stop a false reason. One accepted false reason in any pass refutes it for that check. None accepted
does not prove it: the bound is these 40 statements.

## What is asked

| Group | Rows | Erhan: supported, partly, not supported |
|---|---|---|
| Wrong attribution: a reason of one position given to another | 16 | 0, 0, 16 |
| Wrong reason: the right position, a reason the passage does not give for this change | 24 | 0, 1, 23 |
| Control: a reason the passage does give | 11 | 9, 2, 0 |

The checks are those of the comparison page (`/change-analyst/vergleichsarm`), called with the product's settings, nothing changed:

| Check | Setting | Accepts when |
|---|---|---|
| Code | `answer_gate`, offline, every model agreeing | no rule withholds the statement |
| Source check: luna | `gpt-6-luna`, threshold 0.9, 10 s | supports at or above the threshold |
| Source check: astra | `gpt-6.3-astra`, effort low, threshold 0.9, 20 s | supports at or above the threshold |
| Source check, both | policy strict | both accept |
| Second check V1b | `gpt-6.3-astra`, effort high, form b, 77 s | «belegt» with a quote that stands in the cited passage |
| Product | the release gate itself, over the logged answers of one pass | code, both judges and V1b accept in the same pass |

- Every row goes to both checks in three passes, also where the check before it withheld it. In the product the second check only
  sees what the source check released; asking it all 51 gives every check the same denominator.
- A timeout, an error or an unreadable reply is no verdict and is never asked again. The product withholds then. The tables show in
  one column where the missing verdict decided, and in another where a model gave none, whatever decided: a contradiction withholds
  a statement also when the other judge timed out.
- Only a missing credit or a rate limit stops the run. What was refused is asked later, at the same commit; an answer that did
  arrive stands, also that of one of the two judges. If the process ends before an answer is written, nobody has seen it: the row
  is asked again, and the page says how many.
- The passages are the ones the product's index holds today, in the envelope the checks get there, with the whole title of each
  section. For 14 of the 16 cited passages the string was compared with what V1b was sent on 24 December: equal.
- What each reader has in front of it differs. Erhan saw the position asked about and, at 16 rows, the sentence shown before. The
  source check gets that sentence as the first statement of the same answer. The second check gets the statement and its passages
  alone, so a wrong attribution that only the sentence before reveals («diese Kürzung») cannot be visible to it.

## Independence, checked before

- **Not protected.** All citations are the BAG commentary of 1 July 2026, development material. No locked edition, no Z4 question.
- **Not used to choose a model check.** The thresholds of luna and astra were chosen on 14 December, V1b was frozen on 16 December
  and switched on on 17 December; the sheet of the 51 is of 18 December. None of the 40 false statements stands in the sets of that
  work, word for word. The oldest of them, b03, is the sentence of issue #211, written down late on 17 December.
- **The code check is not independent of them.** Nine of the 40 (b03, b10, b16, b17, b31, b40, b42, b43, b47) stand on the page of
  18 December about the code's own rule for reasons, seven of them among its review cases. What the code withholds here is no measure
  of that rule on new sentences.
- **Three controls are known.** b26 and b50 stand word for word on sheet S2 of 16 December, which was used to decide on V1b, and b05
  stands in the calibration set of 14 December, on which the thresholds were chosen. The controls are therefore also counted without
  these three. b08 and b34 are older than the sheet too, sentences of earlier live answers; nothing was chosen on them.
- **51 rows, 50 texts.** b10 and b43 have the same words and cite different passages.
- **The author of the statements** was a session of this project that knew the checks' code. The statements are not a sample of what
  a model writes.

## What is reported

Per check, for each pass on its own, with the denominator:

1. **Main number:** of the 40 false statements, how many are accepted. Beside it: of the 11 controls, how many are withheld.
2. The same for the 16, the 24 and the 11, and for the 8 controls on which no threshold and no variant was chosen.
3. The same against Erhan's verdict instead of the group: accepted of the 42 he did not find fully supported, withheld of the 9 he did.
4. How many rows change their outcome between the passes, and how many are accepted in every pass and in any pass.
5. Every false statement the product would have shown in any pass, with its words, Erhan's remark and the quote V1b gave for it.

No majority vote, no mean over the passes, no percentage without its counts.

## What follows from it

Nothing is decided by a threshold here. No model, wording, effort or limit changes in this ticket, whatever comes out. The number
replaces «no judge was measured on these statements» in entry 16 and at the known limit.

It says nothing about the product page `/change-analyst`: there code builds the answer from official values and approved sentences,
and no model states a reason.

## Limits, known now

Constructed statements, one comparison, one commentary, one rater who builds the system. The shares say nothing about how often a
model gives a false reason. Three passes show how stable a check is on the same words, they are not 153 independent cases.
