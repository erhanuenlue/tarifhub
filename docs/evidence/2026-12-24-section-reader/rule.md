# Section reader against Erhan's judgement: rule fixed before the answers

Written on 24 December 2026, before Erhan had answered a single question of the sheet. The file is
committed unchanged, before the answers and before the results.

## Question

The Change Analyst's edition import lets a local model (Qwen3-4B, prompt `section-reader-4`) read
the BAG commentary of 1 July 2026 section by section and link each official change to sentences
([ADR-035](../../adr/035-edition-import-section-reading.md)). The console shows these sentences as
«Grund (direkt)», «Beschreibt die Änderung», «Hintergrund» or «Gültigkeit». Code checks every link,
but no person has compared the roles with their own reading.

1. How many of the sentences shown as «Grund (direkt)» does Erhan also read as the reason?
2. How many of the reasons he finds does the reader show as such?

**Claim to refute:** every sentence shown as «Grund (direkt)» gives the reason for that change.
One counterexample refutes it.

## Reference

Erhan is the only judge. The definition is the one he accepted on 3 December 2026 (ADR-035): a
reason explains why the particular change occurred; a sentence may both describe the change and
give its reason; a sentence that only repeats the change is no reason.

**Part A, new judgements.** Ten changes, chosen by rule from the 24 change groups of the stored
comparison:

- The three groups with a position on the approval sheet are left out (1368.00, 4700.00, and the
  reference document of 1012.00, 1745.00 and five further positions). Part B covers them.
- Of the remaining 21 groups, those with the same official change at the same place of the
  commentary count once: the ten tariff cuts listed together in section 2.4, and the three groups
  that replace the 2014 «Bonnes Pratiques» by version 2 of January 2026.

For each change the sheet shows one section: the section that names every position of the change by
number, and where no section does, section 4.1 («Diverse Änderungen»). Every numbered sentence of
that section is shown, in order, whatever the reader did with it. Footnotes are not judged. For each
sentence Erhan ticks «nennt den Grund», «beschreibt die Änderung», both or neither, and confirms per
change that he read all sentences. He can mark a change as not decidable and can name a reason that
stands elsewhere. The sheet says nothing about the reader's answers or his earlier decisions.

| Task | Change | Positions | Section | Sentences |
|---|---|---|---|---|
| A01 | 1779.00 added | 1 | 2.1 | 14 |
| A02 | 1777.00, Kumulierbarkeit | 1 | 2.1 | 14 |
| A03 | 1474.10, Kumulierbarkeit | 1 | 2.1 | 14 |
| A04 | 1474.10, Limitation | 1 | 2.1 | 14 |
| A05 | «Bonnes Pratiques», new reference document | 132 | 2.3 | 9 |
| A06 | ten tariff cuts | 10 | 2.4 | 16 |
| A07 | 4707.10 and 4707.20, daily maximum | 2 | 2.4 | 16 |
| A08 | 1762.00, «Oui» to «Ja» | 1 | 4.1 | 7 |
| A09 | MedBG reference SR 11.11 to SR 811.11 | 25 | 4.1 | 7 |
| A10 | doubled «und» | 4 | 4.1 | 7 |

118 pairs of a sentence and a change, on 46 different sentences.

**Part B, existing decisions.** For 4700.00, 1368.00, 1012.00 and 1745.00 the current approvals
(`docs/evidence/2026-12-20-evidence-answer/approvals.json`) hold one role per sentence and position.
They were made to decide what the product answer shows, not to grade the reader. A sentence filed as
«Grund der Änderung» counts as a confirmed reason. A sentence filed under another role counts as not
confirmed. «Nicht zeigen» and blocked rows say nothing about the role and are only listed.

Parts A and B are never added up.

## What is counted

Counts with their denominators, no percentages, no significance test.

1. **Shown reasons confirmed (main result):** of the sentences the reader shows as «Grund (direkt)»
   for the ten changes, how many Erhan ticked as reason.
2. **Reasons found:** of the sentences he ticked as reason, how many the reader shows as «Grund
   (direkt)», and under which role the others stand.
3. The same two counts for «Beschreibt die Änderung».
4. **Status per change:** «Grund genannt» in the console against at least one reason ticked, as a
   two-by-two table over the changes, with the number of positions beside it.
5. **Simple rule for comparison:** the same counts for a rule without a model that calls every
   sentence of the section a reason when it contains a word that gives one
   (`change_evidence.rationale_cue`). It shows what the model adds.
6. Part B, counts 1 and 2, per position.

A change marked as not decidable is left out of 1 to 5 and named. A change without «alle Sätze
gelesen» stops the evaluation. A reason he names outside the shown section is listed in his words
and compared by hand, not counted.

## What follows from the result

Fixed now, whatever the numbers are:

- The label «Grund (direkt)» stays only if every sentence shown under it that has a judgement on
  record (part A or part B) is confirmed. Otherwise the label becomes «Grund laut Modell».
- The status «Grund genannt» stays only if Erhan found at least one reason for every change that
  carries it (part A or part B). Otherwise it becomes «Grund laut Modell genannt».
- In both cases the comparison page says how many of the shown reasons he confirmed among the ten
  changes, with the date, and only for the comparison that was measured.
- The reader, its prompt and its rules are not changed in response to these answers. They are
  development data from the only edition pair the project has, and there is no second pair to check
  a change on.
- ADR-035 and the pages that quote «172 of 174 positions documented» get the result beside it, also
  if it is poor.

## Limits known in advance

- One judge, one edition pair, one model. The result describes this comparison, no other.
- The author of this rule (a coding agent) had seen the reader's roles for all 24 groups and
  a comparison with the approvals. The rules for choosing changes and sections use only the official
  changes and the commentary's text, but they were not written blind.
- Erhan built the product and may have seen the comparison page before. The approval guide of
  20 December used one sentence of section 2.1 as its example of a reason for 1779.00.
- **The judgement is not blinded.** On 24 December 2026 at 01:36 (Swiss time), before he had seen the
  sheet, the coordinating assistant wrote to him in the project chat: «In einem ersten Vergleich
  fehlten fünf von neun Gründen, die du freigegeben hattest. Deine Produktseite ist davon nicht
  betroffen, nur die Vergleichsseite.» That was a rough first comparison with his approvals, so it
  concerns positions of part B, not the ten changes. The message named no position and no sentence.
  He knew before answering that the reader misses reasons. Whether this moved his answers, and in
  which direction, cannot be said. The sheet shows every sentence of a section and does not mark
  what the reader chose.
- Each sentence is judged once. His own consistency is not measured.
