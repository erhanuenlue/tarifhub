# The rule of this measurement, written before the first run

Written on 30 December 2026, on main `35653bc`. Clarified on 31 December before part B, on the branch from `c4c682f`.
Nothing in this file changes after the first run of part B. What turns
out to be wrong gets a dated note at the end.

## The question

Before a language model writes a draft answer, code hands it at most five passages of the commentary. For a question on
4700.00 alone, none of the four sentences the author approved as a reason for that change stands in them. Section 2.4
gives the reasons for 4700.00. The start holds section 2.5, whose heading names position 1368.00, because the section
reader of the import linked three of its sentences to 4700.00 as well.

For one position in a stored comparison, the change puts passages whose heading names only other positions last among
the candidates from the section reading and the brief. The rules for dates, continuations and searches stay the same.
Two questions follow. Does it change the start only where it should? And is the draft better for it?

The valid answer on the page is built by code from approved sentences and does not depend on this. Only the draft does.

## What was known when this was written

- The author approved four reasons for 4700.00: `Z37`, `Z38` (page 4), `Z02` (page 4), `Z04` (page 5).
- Part A was counted once, without a model, on a rebuilt copy of the comparison. Of the 174 changed positions the task given
  to the model changed for one, 4700.00. Its start went from 0 to 4 of the four reasons.
- Nine drafts on 4700.00 alone are stored from 14 and 15 December. They started mostly from section 2.5 too, but held one
  passage of section 2.4 (`p4/s2.4/1`), which today's start does not. All five drafts of Claude name all four reasons,
  because Claude searched further. All four drafts of the local model of that time name none of them and give a reason that
  section 2.5 states for another position. That local model has been replaced since.
- The review before part B also identified earlier runs with the five passages of `before`. The
  [record of 16 December](../2026-12-16-facts-guard.md#per-question) reports 25 Claude runs on 4700.00 alone under
  two wordings. On 24 December `qwen3.5:9b-q4_K_M` wrote identical statements with identical citations on this question
  in [one comparison](../2026-12-24-local-model-switch/runs-comparison.json) and
  [one further run](../2026-12-24-local-model-switch/runs-rule.json). Neither cited any of the three passages below.
  These records give advance information about the starting condition. None enters the measurement.

So the expectation is: little or no difference with Claude, a better draft with the local model. No difference on either
route is possible too, and then the change is not taken over.

## Part A: the start, without a model

`start.py` on a copy of the demo's comparison. It has to show, for the 174 changed positions and three questions on pairs:

1. the task (question, checked facts, passages in their order) differs for 4700.00 and for nothing else;
2. the start for 4700.00 holds 0 of the four reasons before and 4 with the change;
3. no question has fewer of its approved reasons or descriptions than before.

Everything that keeps its task to the letter is the control: what the model is given there is the same.

If part A fails, the change does something else than expected, and part B is not run.

## Part B: the draft, with both routes

| | |
| --- | --- |
| Question | 4700.00 alone, 1 January to 1 July 2026, as the product asks it. It is the only question whose task changes |
| Arms | `before`: the code of main. `with_rule`: the same commit with the change |
| Routes | Claude Opus 5.5 with the checks of the product; the local model `qwen3.5:9b-q4_K_M` with the same checks. Never added together |
| Runs | Claude 10 per arm, local 5 per arm: 30 in all. Both arms fresh, in turn; odd rounds begin with `before`, even rounds with `with_rule` |
| Data | each arm its own process, its own copy of the comparison, its own books and run records |

The local route sends temperature 0 and a fixed seed. Its repeated answers may be identical: that is what a user of this route
gets, and then they are one observation, not five. The page therefore says how many different answers there were.
Answers are compared by the ordered statements and their ordered citations as written, before checks. The same reasons
means the same set of reason IDs shown, even when several sets would give the same number.

**Every run counts**, also one without an answer. A run is repeated only if it broke for a technical reason: no answer of the
interface, the outcome `provider_error` or `persistence_error`, or a checking model that failed. A repetition that breaks is
repeated too, up to five attempts; the last attempt counts, whatever it brings. After three broken attempts in a row the
program stops, so that the cause can be found. All broken attempts stay on record, and the page says how many each version had.
No other run is repeated and none is left out; an answer whose time ran out (`deadline`) is what a user gets and counts as a run
that shows nothing. Where no question was asked at all (no interface, a missing key, a cost limit reached), the program stops
and goes on after the repair. A refusal after a model call within a run counts, even if a cost limit prevents the
product from trying again after an incomplete generation. Wrong settings or a different start stop the program.
Such a reply is kept separately under `setup_errors` because it is from neither of the specified conditions for that request.

A failed check means a failure or error recorded by a source judge or a missing answer counted in `second_check.failed`.
A verdict against a statement or a quotation rejected by code is still an answer. A pause between blocks does not
clear the sequence of failures. After an interrupted request, a unique new record in that API's own directory recovers
the attempt. If the interface failed to deliver an answer, nothing was shown. Any record already saved is kept with that
technical failure. With neither a reply nor a unique record the program stops. Until the API records or books resolve
whether a call was made, the measurement is incomplete. The tables describe the attempts that count and give a separate
cost including earlier attempts. The overall cost also includes any recorded setup errors.

### What is counted

In the statements **shown** to the reader, so after all checks, how many of the four approved reasons are named: 0 to 4 per
run. A reason counts when one statement cites its passage and says its content:

| Reason | Passage | Content, as a pattern (upper and lower case alike) |
| --- | --- | --- |
| `Z37` laboratories pay doctors no «fees for service» any more | `p4/s2.4/1` | `fees? for service` and one of `geeinigt`, `vereinbart`, `verzichtet`, `verzichten`, `nicht mehr`, `entfallen`, `entfällt`, `wegfallen`, `wegfällt`, `abgeschafft`, `keine` directly before the fees, `keine … mehr` around them |
| `Z38` this removes possible false incentives | `p4/s2.4/1` | `Fehlanreiz` |
| `Z02` the EDI carries the cut out closer to its cause | `p4/s2.4/2` | `verursach` |
| `Z04` about half of the order fees held CHF 8 to 10 of it | `p5/s2.4/2` | one of `Hälfte`, `Wirtschaftlichkeit`, `Billigkeit`, `8 bis` |

`count.py` counts. On the nine stored drafts of December it finds 4, 4, 4, 4, 4 and 0, 0, 0, 0. These drafts are the
development set of the patterns and stand in no result. The sentence that the waiver of the «fees for service» must not raise
what laboratories are paid is approved as earlier history, so naming it alone counts for none of the four.
The exact expressions in `count.py` fix the patterns, including punctuation and spacing.

Beside it, without a threshold: the same count in all statements written; statements written and shown; the approved
consequence `Z14` for 1368.00, which the new start no longer holds; the model's own searches; tokens, seconds, cost; the
number of different answers.

### The author's judgement

The author reads up to six answers: for Claude the first two rounds in which both arms brought a shown statement, for the
local route the first such round. If a route has fewer, the first rounds in which `with_rule` alone brought one take their
place, with that one answer: where nothing was shown before, nothing was wrong either. A route in which `with_rule` never
brought a shown statement has nothing to judge, so it contributes no comparison to point 4. He sees the question, the
statements shown and their BAG pages, including the official amendment when cited. Drafts are shuffled, without the name
of the arm, the route or the model. For each he answers the
three questions of 30 December: correct, complete, useful. He built the system, knows the commentary and knows what the change
does, so he may guess the arm from what an answer says. This is no independent rating.

### The decision

The change is taken over if all four hold:

1. Part A is exactly as above.
2. **Benefit**: on at least one route the mean of the reasons shown is higher by at least 1.0 of 4, and an exact two-sided
   permutation test over the runs of that route gives p < 0.025 (two routes, 0.05 shared). If each version of a route
   wrote one and the same answer in all its runs, and the checks let the same reasons through every time, there is nothing
   to test: the difference alone decides, no p is given, and the page calls it one observation per version.
3. **No harm in the count**: on neither route is the mean lower by more than 0.5, and on neither route are there more than one
   additional runs without a shown statement.
4. **No harm in the judgement**: on neither route does the author find more answers not correct with the change than before. An
   answer he cannot decide counts as not correct.

If one of them fails, the code stays as it is on main, and this page with every run lands alone. No second attempt, no other
threshold, no other pattern. The decision in `result.json` is the result of applying the fixed patterns. After the author's
judgement and the count, Codex reads every shown statement against the four approved reasons and their cited passages.
It checks any further finding from the final review before landing. The evidence page lists each miscount with the
statement, run, reason and the count it would give, keeping the recorded count unchanged. The same four points are
applied to that comparison. If the decision would differ, the code stays as it was. Only agreement on taking over
the change permits it to land.

## What this cannot show

- One question. For the other 173 positions nothing changes, so nothing is gained there either. The rule is general in its
  wording and has been seen to help once.
- Two positions together keep their start. For 1012.00 with 1745.00 nothing was missing. For 4700.00 with 1368.00 the start
  holds 2 of 7 reasons, before and after. The same rule there would drop a sentence that links the two.
- The reasons counted are the author's selection, and the patterns were written with the December drafts at hand.
- At most six judgements are examples and no rate.
