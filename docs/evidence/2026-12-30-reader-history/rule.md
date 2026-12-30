# The rule: the reviewed reader with two added rules, read again

Written on 29 December 2026 in the evening, before a model read anything with the added rules. Nothing in this folder is changed after the
freeze.

## Why there is a second run

On 29 December the reviewed reader met all five conditions of [its rule](../2026-12-29-reviewed-reader/rule.md), and the check of the demo
question stopped the switch. Three sentences stood as reasons that the author had filed as earlier history: the recommendation of the round table
(4700.00, 2.4/S3 and 2.5/S8) and the request of the screening laboratory (1368.00, 2.5/S9). Both speak of minus 10, and the department
decided on minus 5. That check had read the first pass, the one the console would show. In the other two passes a fourth sentence stood as a reason that
the author had filed as earlier history: it weighs before the decision whether more work for the laboratory is plausible (1368.00, 2.5/S12).
The cause is the instruction. It says nothing about what was recommended, requested or weighed before a decision, and the critic, asked with the
same gap, let most of it pass. One approved reason was missing as well, the decision itself (1368.00, 2.5/S16). The instruction says that a
sentence about another change never counts, and this one names the other change that 1368.00 makes up for.

That rule also says: «If one fails, the import keeps the local reader, the result is written down with the cause, and nothing is tuned and
measured again on these cases.» No condition had failed, so the sentence does not forbid what follows. Its reason still holds: cases that a
reader has already read are no fresh cases. Therefore the first run stays the measurement, with its numbers. What follows is called **the
repetition**. It can show that the added rules spoil nothing on the 46 cases. It cannot show that the reader is better than the first run said.
All other published commentaries were read before or are locked, so there are no fresh cases before the project is handed in.

## What is added

The two instructions of 28 December stay as they are. The reader gets two added rules and the critic the same two in its points 2 and 3, in two
wordings, [A](variants/A-reader.txt) and [B](variants/B-reader.txt), each with [its](variants/A-critic.txt) [critic](variants/B-critic.txt). The first
rule is the same in both: a sentence about another change is a reason where the section says that this change was made because of the other one. The
second tells what earlier history is, and there they differ:

- A: a request or a recommendation is a reason only if exactly that was decided. Compare the numbers.
- B: what was requested or recommended before is earlier history as long as the section then names a different decision with reasons of its own. If the
  decision followed the request, its reasons count.

In both, what applicants put forward and what is only weighed as plausible before the decision is earlier history as well, unless the decision rests on it.

Model, effort, limits, schemas and code stay. The wordings were written after the first run was known, for the sentences above. Whoever wrote
them knew the totals on the 46 cases. They were not derived from any of these changes, and none is named in them.

## The trial

Development, no measurement. [trial.py](trial.py) reads the 24 pairs of July 2026 without the new change N16 and the 26 learning and selection
changes of the experiment, three passes each with the first instruction, with A and with B. There is **one round**. No wording is added or
changed after it, and every answer is kept. A variant goes on if over its three passes

1. none of the sentences is shown as a reason that the author filed for 4700.00 (12) or for 1368.00 (15) as earlier history or as not to be shown. These are
   all the sentences at which the check of the demo question below stops, taken from the approval sheet by the same program;
2. three reasons are each shown in at least two passes: 1368.00, 2.5/S16, and in change c045 of the experiment S4 and S6, where the laboratory got what it
   had requested, so that its request is a reason;
3. on the 36 judged cases among them it shows no more wrong sentences than the first instruction, and at most three reasons fewer, all passes together;
4. at most one reading is unread.

If both do, the one with fewer wrong sentences goes on, then the one that shows the three reasons of point 2 more often, then the one that finds more
reasons, then A. If none does, the repetition is not run and the reader stays off.

## The repetition

Same questions, same program and same count as on 29 December (`measure.py`, `score.py`, `cases.json`, `judgement.json`), three passes with the chosen
variant after a commit that freezes it. All of these must hold:

1. **N, U1, U2, K and R**, the five conditions of the first rule, word for word. K rests on changes the trial has read.
2. **W, not worse on the 46** (the 16 new cases and the 30 untouched changes, all three passes together): at most one wrong sentence more than in the first run (0),
   and at most 6 reasons fewer than there (127 of 174, a sentence counted with the share of its groups).

**The same decision by section.** Changes of one section share its sentences, so they are no independent cases: the 16 new ones lie in 5 sections, the 30
untouched ones in 19. `repeat.py` therefore also counts with all changes of one section as one unit: how many sections show a wrong sentence, how many are free of
errors, and for U1 in how many the reader does better or worse than the small one, with an exact two-sided test in which a section's difference keeps or turns
its sign as a whole. For the first run that gives 9 sections to 0, p = 0.0039. These numbers have no vote. They stand beside the decision in every record of it,
and if p is 0.05 or more, no text calls the reader better than the small one without saying that this does not hold by section. The logic check
of the whole project found this gap in other results on the evening of 29 December, before the trial.

As before, the console shows the reading of the first pass if everything holds, whatever the other two look like.

## Before switching on

Four checks. Each of them stops the switch.

- **The demo question, corrected.** No sentence stands as a reason that the author filed as earlier history or as not to be shown, for 4700.00 and
  1368.00. And every passage with an approved reason that the agent starts from today is still among its first five.
- **The demo question, live.** 4700.00 with 1368.00 is asked three times on the Claude route. Every time it is answered with at least one statement shown, and at
  least twice the model searches further. Three times, not until it works.
- The approvals, the stored runs and the six prepared questions give the same answers before and after, byte for byte.
- An import without a key still runs with the local reader and says so.

**What was wrong with the first check.** On 29 December it also stopped the switch when a passage approved in any other role was no longer among the first five. Five
places cannot hold them all: with exactly the author's reasons in place, a reader without an error fails that check with five findings. This was found on the
evening of 29 December, **after its result was known**. The corrected check leaves out only this half. It still stops the first run, with four of the seven
findings, and today's local reader, with six. The reader without an error passes ([counter-check.json](counter-check.json)).

If a condition or a check does not hold, the reader stays off for this version of the project, and the result is written down with its cause.

## Limits known in advance

- The 46 cases have been read once before with an almost identical instruction. Passing them again says little about other commentaries.
- One judge, one language, one kind of document. The 16 new cases lie in five sections.
- The added rules were written for two positions of one commentary. Whether they help elsewhere is open. The locked commentary of January 2027 would be
  the first fresh test.
- The check of the demo question reads the first pass of the repetition and needs the passage of 1368.00, 2.5/S16, among the first five. The trial asks for
  this sentence in two passes of three. So a variant can go on and still fail there, and then the reader stays off.
- With another reading the agent starts some questions from other passages than in the recorded runs. Those runs tell what it did with the small reader.
