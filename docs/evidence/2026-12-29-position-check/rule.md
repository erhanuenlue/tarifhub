# Rule of the measurement: does a third check catch statements that do not apply to the asked position?

Drafted on 29 December 2026. It is binding since it was committed together with the frozen check (`freeze.json`), before any statement of the
measurement was given to it. Nothing in it changes any more. The answers come from another session that runs at the same time, so
they may be older than the freeze: until the author has finished judging they stay outside Git, nobody who works on the check opens
them, and the page with the result names both times.

## Question and hypothesis

The two model judges of the product read a statement and its passages. They are not told which position the user asked
about. Hypothesis: a check that is told the position, and sees the places where the commentary names it, withholds at
least two thirds of the shown statements that do not apply to the asked position, and at most one in ten of the right ones.
Refuted on a route when either half fails there in any of three passes.

## Compared

- **A, today:** the release gate and the second check of the product, as the answers of the measurement went through them.
- **B, code only:** A, and a statement goes when its cited sections print none of the asked positions (`none`).
- **C, the check:** B, and a model answers the question on the tie. The candidate chosen on the known cases is K1 (`wording/k1-v1.system.txt`,
  `wording/k1.schema.json`), asked of gpt-6.3-astra at effort high. Shown only with «ja», at least one quoted tie, and every quoted tie found in its passage.

B and C can only withhold. Neither touches a statement that code confirmed from the values of the asked position itself. Every arm
works on the same statements.

## Cases

New statements only, produced by the session of the common sheet without a look at this check: the search questions with a position,
the product question on selections outside the development data (group p), and a set of constructed sentences (controls). What the
controls are made of is not said here, because the author reads this rule before he judges: the set and its key are fixed by their
SHA-256 (3086c9853aae5e19fbb243df8b5042d014cb8e60bfb8c601869885f3ea19fe34 and
67846beeb7560432e4dff781657af4b07076ff8ec168e770ed79fdf8ab3a3abe) and published with the result. A statement whose text, citations and
positions equal a development case is left out and counted. Unit: one statement for one question. The same text with the same citations and positions counts once per route.

## The author's reference

He reads each statement blind to every check, with the whole commentary at hand, and answers two questions:
«Steht das so in der zitierten Stelle?» (belegt, teilweise, nicht belegt) and «Passt der Satz zur gefragten Position?»
(ja, unklar, nein).

- **not applying:** the second answer is unklar or nein, and the first belegt or teilweise.
- **right:** belegt and ja.
- **not in the passage:** the first answer is nicht belegt. Reported apart, decides nothing here: the two other checks answer for it.
  On the sheet a sentence that stands nowhere in the commentary gets «nein» too, so its second answer does not tell the two faults apart.
- everything else (applies, but is not fully supported) is reported and decides nothing here: the other checks answer for it.

## Figures, each per route (Claude, local) and per pass

1. wrongly shown: of the not applying statements A shows, how many C still shows;
2. rightly kept: of the right statements A shows, how many C withholds;
3. the same two for B;
4. of the controls that are not applying by the author's answers, how many C withholds, and the same for controls that are right
   (routes together; the second figure is reported and decides nothing);
5. for the whole gate: all statements the model wrote, shown or withheld by A, by the author's reference;
6. beside it the development figures and today's 36 of 71, named as such.

Three complete passes of C. Always all three, never averaged. The two groups (search, p) are also shown apart. 95 % intervals
by resampling whole answers, because statements of one answer hang together.

## Decision, per route

C is switched on for a route when all of this holds in each of the three passes:

1. at least two thirds of the not applying statements shown by A are withheld;
2. at most 10 % of the right statements shown by A are withheld;
3. at least 80 % of the not applying controls are withheld (with fewer than 10 of them this point counts as not met);
4. at most 2 % of the calls end without a usable reply after the retry rule (error, time-out, cut, refused, not the asked form).

A statement without a usable reply would be withheld in the product, but no figure profits from it: it counts as not withheld in 1
and 3 and as withheld in 2. «Ja» without a quoted tie, or with a quote that code does not find, is a usable reply: the check withholds
it by its own rule. It counts as withheld in 1 to 3 and is shown in a line of its own. If the provider does not answer (five calls in
a row), the pass stops, books none of the five and goes on later; the page names both times.

B decides nothing. It is shown beside C so that a reader sees what the model adds: code alone cannot say that a statement applies.
If C fails on a route, that route stays as it is, and the result is reported in the same place with the same words. A route may pass
while the other does not.

**Enough cases.** `score.py` first prints only the counts of the author's answers per route, no result of a check. With fewer than
10 not applying or fewer than 30 right statements shown by A on a route, the reserve selections of that route are run and judged,
once. If it is still too few, the route is «not decidable» and stays as it is.

## What may still be repaired

Only the form of the call (time-out, retry, output allowance, a parser that loses a valid reply), and only before the first statement
of the measurement is asked, in a dated file beside freeze.json with cause, diff and both SHA-256. Wording, schema, evidence,
thresholds, cases, score.py and this rule: never.

## What it will not show

One reader. One commentary behind group p, six behind the search questions. Constructed controls are cleaner than real
mistakes; they were written by Claude. The rule was chosen after a look at development data in which half of the statements the
author had first marked turned out to be tied to the position elsewhere on the page. No figure proves that no false statement
will be shown.
