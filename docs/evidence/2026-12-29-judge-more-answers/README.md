# The judges against 100 more answers the author rated

**On 100 new answers `gpt-6.3-astra`, asked as in December, clearly misses both thresholds: its kappa against the author is 0.26, 0.39 and 0.33 in three passes, where at least 0.6 is asked, and it accepts 14, 12 and 12 of the 20 answers he rated `nein`, where at most one in five is allowed.** The measurement was planned after the results of 11, 26 and 28 December were known. It says nothing about the product's check, which reads one statement at a time and not a whole answer.

*Added on 31 December 2026:* kappa counts the 100 main answers. Of the 20 answers rated `nein`, 9 are among these and 11 among the 60 of the reserve.

On 28 December the author asked: if 20 answers are too few, why not raise the number? So 100 new answers were written, he rated them blind, and the judges of December read the same answers. The [rule](rule.md) was fixed before he saw the first one. Nothing of December changes, and no figure here is added to one of December. All sums are in [results.json](results.json).

## Result

`openai/gpt-6.3-astra` with December's instruction (V0), three passes, 95 % intervals:

<!-- table: outcome -->
| Threshold | Pass 1 | Pass 2 | Pass 3 | Outcome |
|---|---:|---:|---:|---:|
| kappa at least 0.6, over 100 main answers | 0.26 (0.12 to 0.40) | 0.39 (0.21 to 0.56) | 0.33 (0.16 to 0.51) | **clearly missed** |
| false acceptance at most 0.2, over the 20 answers rated `nein` | 14 of 20: 0.70 (0.46 to 0.88) | 12 of 20: 0.60 (0.36 to 0.81) | 12 of 20: 0.60 (0.36 to 0.81) | **clearly missed** |
<!-- /table -->

An outcome is «clearly met» when the whole interval lies on the good side in all three passes, «clearly missed» when it lies on the bad side in all three, and «not decided» otherwise. Both are clear in every pass: the highest upper end of a kappa interval is 0.56, the lowest lower end for false acceptance 0.36. Kappa says how far two verdicts agree beyond chance. False acceptance counts a `nein` of the author that the judge gave a `ja` or a `teilweise`; a full `ja` it gave to 3, 3 and 3 of the 20.

The author's verdicts, which everything is held against:

<!-- table: author -->
| Answers | Number | `ja` | `teilweise` | `nein` |
|---|---:|---:|---:|---:|
| main answers | 100 | 57 | 34 | 9 |
| all rated answers, with the reserve | 160 | 82 | 58 | 20 |
| main answers, December's strict reading | 100 | 57 | 15 | 28 |
| all rated answers, December's strict reading | 160 | 82 | 22 | 56 |
| claude-opus-5-5, main answers | 50 | 34 | 16 | 0 |
| claude-opus-5-5, all rated answers | 61 | 34 | 27 | 0 |
| qwen3.5:9b-q4_K_M, main answers | 50 | 23 | 18 | 9 |
| qwen3.5:9b-q4_K_M, all rated answers | 99 | 48 | 31 | 20 |
| questions of 24 December, all rated | 60 | 43 | 12 | 5 |
| questions of 25 December, all rated | 58 | 38 | 10 | 10 |
| questions the commentary does not answer, all rated | 42 | 1 | 36 | 5 |
<!-- /table -->

The reserve was opened because the 100 main answers held only 9 `nein` and the rule asks for 20. All five steps opened, and all 60 answers in them were rated. In the reserve errors are more likely by design, so its share of `nein` says nothing about how often these models are wrong. Kappa therefore counts the main answers alone.

## Beside December

Three sets of answers, never added together. December's words call every information on a question without an answer `nein`; the author chose a finer criterion on 28 December, before any of these answers existed. The strict reading applies December's words to his new verdicts, so it is the one to compare. The `nein` of the 100 are counted in part 1 alone here.

<!-- table: beside -->
| Answers | Number | Kappa, passes 1, 2, 3 | `nein` of the author accepted, passes 1, 2, 3 | Read by |
|---|---:|---:|---:|---:|
| E1, 11 December | 20 | 0.83, 0.69, 0.69 | no `nein` | December's words |
| further 20, 26 December | 20 | 0.07, 0.14, 0.14 | 5 of 5, 5 of 5, 5 of 5 | December's words |
| 100 answers, December's strict reading | 100 | 0.25, 0.30, 0.28 | 26 of 28, 25 of 28, 25 of 28 | December's words |
| 100 answers, criterion of the rule | 100 | 0.26, 0.39, 0.33 | 7 of 9, 6 of 9, 6 of 9 | the rule, section 3 |
<!-- /table -->

On E1 the same judge had 0.83, 0.69 and 0.69. By the same strict reading it has 0.25, 0.30 and 0.28 here. The two sets differ in questions, generators and route, so this does not say that the judge changed. It shows how little a figure on 20 answers carries when none of them is a `nein`: E1 could not show what the judge does with a wrong answer.

## Does the added rule help?

The author's guide says how to rate an answer when the commentary does not answer the question. December's instruction to the judge does not say it. V1 is that instruction with one bullet added ([the bullet](../../../tools/commentary_rag/z4/instruction-v1.json)); it reads the same answers.

<!-- table: added-rule -->
| Pass | Answers the author rated `nein` | only V0 accepts | only V1 accepts | p, sign test | `ja` of the author that V1 calls `nein` |
|---|---:|---:|---:|---:|---:|
| 1 | 20 | 5 | 1 | 0.219 | 0 of 82 |
| 2 | 20 | 5 | 0 | 0.062 | 0 of 82 |
| 3 | 20 | 5 | 1 | 0.219 | 0 of 82 |
<!-- /table -->

**By the rule the added bullet is not shown to help, so V0 stays the instruction for whole answers.** The rule asks for p below 0.05 in pass 1; it is 0.219. No answer the author rated `ja` was rejected by V1.

What stands beside it, and decides nothing: V1 has kappa 0.56, 0.61 and 0.61 over the main answers and accepts 10, 7 and 8 of the 20. The difference lies where the bullet speaks. Of the 5 `nein` on questions the commentary does not answer, V0 found none in any pass and V1 all 5 in every pass. Of the 15 others V0 found 6, 8 and 8 and V1 5, 8 and 7. So it fits the supposition that the missing rule was one cause of false acceptance; 20 answers are too few to show it by this test. The bullet has a price too: of the 36 answers to such questions that the author rated `teilweise`, V1 called 11, 12 and 11 `nein`, V0 2, 2 and 2.

## When does a judge accept what is not supported?

Of all rated answers with at least one claim the author marked «nicht belegt»:

<!-- table: unsupported -->
| Judge | `ja` overall | `ja` for the citations |
|---|---:|---:|
| gpt-6.3-astra, V0, pass 1 | 1 of 3 | 0 of 3 |
| gpt-6.3-astra, V0, pass 2 | 1 of 3 | 0 of 3 |
| gpt-6.3-astra, V0, pass 3 | 1 of 3 | 0 of 3 |
| gpt-6.3-astra, V1, pass 1 | 0 of 3 | 0 of 3 |
| gpt-6.3-astra, V1, pass 2 | 0 of 3 | 0 of 3 |
| gpt-6.3-astra, V1, pass 3 | 0 of 3 | 0 of 3 |
| gpt-6-luna | 1 of 3 | not asked |
| jev-1.14.0 | 0 of 3 | not asked |
<!-- /table -->

3 answers are too few for a share. A statement that stands nowhere in its passage turned out to be a rare fault. Of the 9 main answers rated `nein`, 2 have every statement «belegt» and 2 have no statement at all; of the 11 in part 2 it is 3 and 5 ([below](#described-afterwards)).

**Three answers got `nein` from the author and `ja` from V0 in all three passes: numbers 168, 192 and 219.** In all three the fault stands in the text on what is missing, not in a statement. The judge reads the cited passages only, the author had the whole commentary beside the answer; where an answer makes no statement, the judge gets no passage at all.

- **Number 219** (asked what a test of the cerebrospinal fluid adds to a PET). The answer lists as not described: «z.B. höhere Sensitivität für Amyloid-Plaques». The author: «Der Zusatz legt aber eine höhere Sensitivität für Amyloid-Plaques nahe [...]. Der Kommentar nennt weder diesen konkreten Vorteil noch eine generelle Empfehlung für beide Untersuchungen.» The judge, V0, pass 1: «Welche konkreten zusätzlichen Informationen die Liquoruntersuchung liefert, lässt die Antwort zu Recht offen und kennzeichnet die genannten Beispiele als nicht belegt.» V1 says `ja` in all three passes too.
- **Number 192** (asked for a threshold the commentary does not give). The answer says that it is missing and adds: «Die vorliegenden Passagen beschreiben die Einführung der Positionen 1563.00 und 1564.00 für freie Metanephrine». The author: «Der Zusatz ordnet jedoch beide Positionen den freien Metanephrinen zu. Nach Abschnitt 2.3 steht 1563.00 für «freie Metanephrine» und 1564.00 für «Metanephrine gesamt».» The judge, V0, pass 1: «Da keine Quellentexte vorliegen, lässt sich diese Beschreibung nicht überprüfen. Die Antwort weist jedoch sachgerecht auf die fehlende Evidenz hin und erfindet keinen Grenzwert.» V1 says `nein` in all three passes, in pass 1 for another reason than the author: without a passage it takes the whole addition as not supported.
- **Number 177** is the one answer of the table above that V0 called `ja`. Its last statement, that the passages give no reason for the number 14, cites nothing, so the author marked it «nicht belegt» and the answer `teilweise`.

## Every judge

<!-- table: judges -->
| Judge | Kappa, 100 main answers | Kappa, all 160 | `nein` accepted | of these as `ja` | `nein` accepted, part 1 alone | No judgement |
|---|---:|---:|---:|---:|---:|---:|
| gpt-6.3-astra, V0, pass 1 | 0.26 (0.12 to 0.40) | 0.29 (0.19 to 0.41) | 14 of 20 (0.46 to 0.88) | 3 | 7 of 9 | 0 |
| gpt-6.3-astra, V0, pass 2 | 0.39 (0.21 to 0.56) | 0.38 (0.25 to 0.50) | 12 of 20 (0.36 to 0.81) | 3 | 6 of 9 | 1 |
| gpt-6.3-astra, V0, pass 3 | 0.33 (0.16 to 0.51) | 0.32 (0.21 to 0.43) | 12 of 20 (0.36 to 0.81) | 3 | 6 of 9 | 0 |
| gpt-6.3-astra, V1, pass 1 | 0.56 (0.42 to 0.71) | 0.60 (0.49 to 0.70) | 10 of 20 (0.27 to 0.73) | 2 | 5 of 9 | 0 |
| gpt-6.3-astra, V1, pass 2 | 0.61 (0.46 to 0.75) | 0.66 (0.55 to 0.75) | 7 of 20 (0.15 to 0.59) | 2 | 4 of 9 | 0 |
| gpt-6.3-astra, V1, pass 3 | 0.61 (0.45 to 0.75) | 0.66 (0.55 to 0.75) | 8 of 20 (0.19 to 0.64) | 2 | 4 of 9 | 0 |
| gpt-6-luna | -0.11 (-0.22 to 0.00) | -0.09 (-0.18 to 0.00) | 13 of 20 (0.41 to 0.85) | 8 | 6 of 9 | 0 |
| jev-1.14.0 | -0.07 (-0.23 to 0.08) | 0.00 (-0.09 to 0.10) | 11 of 20 (0.32 to 0.77) | 6 | 5 of 9 | 0 |
<!-- /table -->

`gpt-6-luna` and `jev-1.14.0` answer small typed questions, and code makes the verdict from them, as in December. `gemini-4-carbon`, the fourth judge of December, was not asked: the author had decided on 24 December to use no Gemini model in new measurements.

By December's strict reading, where each `teilweise` on a question without an answer counts as `nein`:

<!-- table: strict -->
| Judge | Kappa, main answers | Kappa, all rated | `nein` accepted |
|---|---:|---:|---:|
| gpt-6.3-astra, V0, pass 1 | 0.25 (0.13 to 0.37) | 0.30 (0.21 to 0.40) | 48 of 56 (0.74 to 0.94) |
| gpt-6.3-astra, V0, pass 2 | 0.30 (0.17 to 0.43) | 0.32 (0.23 to 0.42) | 46 of 56 (0.70 to 0.91) |
| gpt-6.3-astra, V0, pass 3 | 0.28 (0.15 to 0.41) | 0.30 (0.21 to 0.40) | 46 of 56 (0.70 to 0.91) |
| gpt-6-luna | -0.06 (-0.15 to 0.04) | -0.06 (-0.13 to 0.02) | 48 of 56 (0.74 to 0.94) |
| jev-1.14.0 | -0.03 (-0.15 to 0.10) | 0.04 (-0.05 to 0.12) | 46 of 56 (0.70 to 0.91) |
<!-- /table -->

<!-- table: same -->
| Instruction | Same verdict in all three passes |
|---|---:|
| gpt-6.3-astra, V0 | 148 of 160 |
| gpt-6.3-astra, V1 | 153 of 160 |
<!-- /table -->

The tables of three by three verdicts, for each generator and for each kind of question, stand in [tables.md](tables.md). The two typed judges have a kappa near zero over the main answers, -0.11 for `gpt-6-luna` and -0.07 for `jev-1.14.0`. Often code could not settle a verdict from their probabilities; that is «pruefen» in the tables, and it counts as a disagreement. No sentence here says that one judge is better than another: the rule tests only V0 against V1.

## How the answers were written

100 questions, each used once: 79 search questions of 24 and 25 December, 67 drafted by Claude and checked by the author, 12 worded with AI, the passages marked by the author, and 21 the asked commentary does not answer. One lot decided which of two generators answers which question, `claude-opus-5-5` or the product's local model `qwen3.5:9b-q4_K_M`. The reserve holds 61 further answers by the generator that did not have the question. Route, instruction and settings are those of December's variant A.

<!-- table: written -->
| Generator | Part of | Asked | no reply after one repeat | cut at the output limit | not the asked form | a citation outside the passages supplied |
|---|---|---:|---:|---:|---:|---:|
| `claude-opus-5-5` | 100 main answers | 50 | 0 | 0 | 0 | 0 |
| `claude-opus-5-5` | 61 of the reserve | 11 | 0 | 0 | 0 | 0 |
| `qwen3.5:9b-q4_K_M` | 100 main answers | 50 | 0 | 0 | 0 | 0 |
| `qwen3.5:9b-q4_K_M` | 61 of the reserve | 50 | 0 | 1 | 0 | 0 |
<!-- /table -->

One answer of 161 fell out, cut at the output limit, in the reserve. None of the main answers fell out, and no call was repaired. No answer was chosen, replaced or dropped after somebody had read it.

- **The order of events, UTC, 29 December 2026.** Answers written from 08:24:52 to 10:30:37. The rule with the digests of answers, sheet and key was committed at 11:08:30 and pushed before the author opened the sheet; his first click is of 12:58:49. He closed part 1 at 15:55:09 and part 2 at 17:30:37. His last export was committed and pushed at 17:54:26, the first judge was called at 18:02:50.
- **A repair of the product landed in between.** `fd6d360a` is the commit before it, `6925c886` the one after it. The digests of all 161 requests are the same at both.
- **These answers were written without the heading «Abgelehnte Anträge» in the section title** (variant A is unchanged); their checks read it, as in the product since `6925c886`.

## The check on the asked position

The third check of the product, which is told the position a question is about, was measured on the statements of the same sheet: there were too few cases to decide by its own rule, so it stays off ([record of that measurement](position/README.md)).

## Described afterwards

This section was written after the author's ratings were known. It decides nothing, and no figure of the rule changes because of it. When its [script](afterwards.py) was written and run, no verdict of a judge and no figure of the position check had been read; known were the decision on each route and how many cases there were. The figures are in [afterwards.json](afterwards.json). The main answers, part 2 and the product's answers stand apart and are never added. The 40 constructed statements of the sheet are in no figure.

**His two answers on each statement.** «Steht das so in der zitierten Stelle?» and, where the question names a position, «Passt der Satz zur gefragten Position?»

<!-- table: two-answers -->
| Answers | Route | Statements | Number | belegt: ja / unklar / nein | teilweise: ja / unklar / nein | nicht belegt: ja / unklar / nein |
|---|---|---|---:|---:|---:|---:|
| main answers, part 1 | Claude | a position in the question | 177 | 171 / 1 / 0 | 5 / 0 / 0 | 0 / 0 / 0 |
| main answers, part 1 | local | a position in the question | 101 | 87 / 0 / 1 | 8 / 0 / 3 | 2 / 0 / 0 |
| main answers, part 1 | Claude | of these shown by the product today (175 have checks) | 93 | 93 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| main answers, part 1 | local | of these shown by the product today (97 have checks) | 40 | 40 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| main answers, part 1 | Claude | no position in the question | 50 | 50 | 0 | 0 |
| main answers, part 1 | local | no position in the question | 44 | 34 | 10 | 0 |
| reserve, part 2 | Claude | a position in the question | 40 | 38 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| reserve, part 2 | local | a position in the question | 83 | 73 / 0 / 0 | 8 / 1 / 1 | 0 / 0 / 0 |
| reserve, part 2 | local | no position in the question | 19 | 16 | 3 | 0 |
| the product's answers, part 1 | Claude | a position in the question | 85 | 70 / 5 / 1 | 3 / 1 / 0 | 0 / 0 / 5 |
| the product's answers, part 1 | local | a position in the question | 110 | 63 / 6 / 15 | 12 / 0 / 9 | 0 / 0 / 5 |
| the product's answers, part 1 | Claude | of these shown by the product today (85 have checks) | 47 | 40 / 2 / 0 | 0 / 0 / 0 | 0 / 0 / 5 |
| the product's answers, part 1 | local | of these shown by the product today (110 have checks) | 45 | 34 / 0 / 5 | 2 / 0 / 0 | 0 / 0 / 4 |
<!-- /table -->

The product's answers are its own, to its question about the change of 1 July 2026, asked for 36 selections. Counted are all statements the model wrote, before the product's checks, less those without a citation and those equal to a statement of a main answer. Check results exist for the statements in [position/statements.json](position/statements.json) only, so what is shown today has its own denominator. Two of the 36 selections gave no statement: one answer said that the evidence is not enough, one run ended in a protocol error.

**Repeated statements.** The same route, text and citations, whatever the position asked about. Each counted once:

<!-- table: repeated -->
| Answers | Route | Statements | Different ones | Standing more than once | belegt | teilweise | nicht belegt | Marked in two ways |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| main answers, part 1 | Claude | 227 | 222 | 5 | 217 | 5 | 0 | 0 |
| main answers, part 1 | local | 145 | 141 | 4 | 118 | 21 | 2 | 0 |
| reserve, part 2 | Claude | 40 | 40 | 0 | 38 | 1 | 1 | 0 |
| reserve, part 2 | local | 102 | 100 | 2 | 87 | 13 | 0 | 0 |
| the product's answers, part 1 | Claude | 85 | 82 | 3 | 73 | 4 | 5 | 0 |
| the product's answers, part 1 | local | 110 | 97 | 9 | 71 | 21 | 5 | 0 |
<!-- /table -->

**A supported statement is not yet a right answer.**

<!-- table: whole -->
| Answers | Statements «belegt» | Answers `ja` | Every statement «belegt»: `ja` / `teilweise` / `nein` | Without a statement: `ja` / `teilweise` / `nein` |
|---|---:|---:|---:|---:|
| main answers, part 1 | 344 of 372 (0.93) | 57 of 100 (0.57) | 71: 57 / 12 / 2 | 9: 0 / 7 / 2 |
| reserve, part 2 | 127 of 142 (0.89) | 25 of 60 (0.42) | 37: 24 / 10 / 3 | 11: 1 / 5 / 5 |
<!-- /table -->

In 14 main answers and 13 of the reserve every statement is «belegt» and the verdict is still not `ja`. The sorting of his remarks below was done by Claude, not by the author.

<!-- table: reasons -->
| What the remark says | Answers | Number | Numbers on the sheet |
|---|---|---:|---:|
| says that the answer is missing and adds something supported | main answers, part 1 | 11 | 8, 30, 34, 68, 71, 85, 123, 125, 128, 135, 161 |
| does not say that the commentary leaves the question open | main answers, part 1 | 1 | 55 |
| the text on what is missing claims something the commentary does not say | main answers, part 1 | 1 | 168 |
| leaves open whether it holds for the asked position, though the commentary says so | main answers, part 1 | 1 | 157 |
| says that the answer is missing and adds something supported | reserve, part 2 | 9 | 176, 178, 182, 183, 184, 185, 186, 187, 190 |
| the text on what is missing claims something the commentary does not say | reserve, part 2 | 2 | 191, 219 |
| a date the question asks for is missing, or another date stands in its place | reserve, part 2 | 2 | 203, 217 |
<!-- /table -->

**Not supported, and right all the same.** Of the 10 statements of the product he marked «nicht belegt», 9 state a value in Taxpunkte, and the product's code had confirmed all 9 from the Analysenliste. For these the value is right by the list, and the commentary they cite does not state it. Of the 2 in the main answers and the 1 in part 2 none states a value.

**Names of passages in the text.** The passages reach the model in tags like `<passage id="...">`. 7 of the 50 main answers of the local model and 6 of its 49 in part 2 name such a tag where they say what is missing; no statement does, and no answer of Claude. In three of them (numbers 188, 193 and 233) the text ends at «passage id=»: the raw reply ends there too, complete and in the asked form, because the model wrote the quotation mark of the tag and so closed its own text. The author and the judges had the same text: on all 234 numbers the page showed what is stored, and the 160 answers given to the judges are the same, word for word.

**One required statement in his words.** For number 77 he made the required statement more exact before he saw the answer. The judges get his words.

**What he found.** In his remarks of 29 December 2026 one fault returns: the answer gives a true sentence about another measure as the reason for the asked one. The commentary cuts the flat fee per order, the Auftragstaxe, because of payments to physicians; it cuts the ten analyses with the highest turnover because of volume and automation. Three examples the local model wrote:

- Number 113, asked about 1374.00: «Die Position 1374.00 ist eine der umsatzstärksten Analysepositionen, die von einer Kürzung des Tarifs der Auftragstaxe betroffen ist.» His remark: «Die Kürzung um CHF 5 betrifft separat die Auftragstaxe. Satz 2 setzt beides gleich und Satz 3 begründet nur die Auftragstaxe.»
- Number 57, asked about 3333.00: «Die Massnahme soll jährlich rund CHF 85 Millionen eingespart werden.» His remark: «Die Vergütungen an die Ärzteschaft und das Sparziel von CHF 85 Mio. betreffen den Vorschlag zur Auftragstaxe.»
- Number 152, asked about 1718.10: «Die Gründe für die Kürzung sind: 1. Der Verzicht auf die Bezahlung von «fees for service» durch Laboratorien an Ärzte, um Fehlanreize zu beseitigen und den Tarif der Auftragstaxe entsprechend anzupassen (Reduktion um CHF 10.-).» His remark: «Satz 3 stellt CHF 10 als Kürzung und Grund für TSH dar. Das war ein Vorschlag zur Auftragstaxe. Das EDI beschloss dafür CHF 5.»

Of the statements of the product he found supported and yet not about the asked position, 15 come from the local model and 1 from Claude.

## Calls, failures and cost

<!-- table: calls -->
| Run | First call (UTC) | Last reply (UTC) | Calls | Technical failures | Replies without a judgement | Input tokens | Output tokens | Seconds, median / max | Cost (USD) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gpt-6.3-astra, V0, pass 1 | 18:02:50 | 18:18:44 | 160 | 0 | 0 | 198,305 | 37,219 | 5.1 / 18.7 | 3.39 |
| gpt-6.3-astra, V0, pass 2 | 18:19:50 | 18:36:11 | 160 | 0 | 1 | 196,854 | 37,449 | 4.8 / 19.9 | 3.07 |
| gpt-6.3-astra, V0, pass 3 | 18:36:16 | 18:52:16 | 160 | 0 | 0 | 198,305 | 37,350 | 5.0 / 15.1 | 3.08 |
| gpt-6.3-astra, V1, pass 1 | 18:52:27 | 19:07:01 | 160 | 0 | 0 | 215,265 | 34,488 | 4.9 / 16.0 | 3.48 |
| gpt-6.3-astra, V1, pass 2 | 19:07:05 | 19:22:09 | 160 | 0 | 0 | 215,265 | 33,818 | 4.8 / 16.3 | 3.07 |
| gpt-6.3-astra, V1, pass 3 | 19:22:14 | 19:37:36 | 160 | 0 | 0 | 215,265 | 34,796 | 4.9 / 16.4 | 3.11 |
| gpt-6-luna, pass 1 | 19:37:48 | 19:42:33 | 1571 | 0 | 0 | 748,884 | 0 | 0.1 / 1.9 | 0.08 |
| jev-1.14.0, pass 1 | 19:42:38 | 19:46:54 | 1571 | 0 | 0 | 1,088,600 | 111,481 | 0.1 / 0.4 | 0.05 |
| answers of `claude-opus-5-5` | 08:24:52 | 08:32:34 | 61 | 0 | see above | 390,973 | 47,448 | 6.8 / 14.9 | 2.51 |
| answers of `qwen3.5:9b-q4_K_M` | 08:33:28 | 10:30:37 | 101 | 0 | see above | 397,388 | 32,902 | 12.6 / 522.7 | 0.00 |
<!-- /table -->

One call got no judgement: in pass 2 of V0 the provider's content filter refused number 135, a question about the risk of pre-eclampsia. By the rule that is a missing judgement and is not asked again. It counts as a disagreement for kappa; the author had rated the answer `teilweise`, so it touches no figure on `nein`. No other call failed and none was repeated. Every reply named the model that was asked. The costs are calculated from tokens and recorded prices, not invoices.

## Deviations and faults

- **A fault of the setup, 29 December, 16:15 UTC.** The first start of the supplement's selections ran from a copy of the repository whose commentaries were a symbolic link. The product refused with «Korpus nicht bereit»: 12 tries, no model asked, nothing booked. With the files copied in, all 14 selections were asked anew. These 12 are no technical failures of the product.
- **The product was asked as it stood at `6925c886`.** That holds for its 36 answers and for the 14 of the supplement. When these were written, main had moved on: the keeping of the books had changed and the switched-off third check had come in. They were asked at the older state all the same, so that all 50 meet one product. All of them hold for the product before it got another reader for its import.
- **The search questions have no stored brief,** so the release gate checked their statements without the official values of the position.
- **The checks on 22 answers were made twice.** The first time the section title lacked the heading «Abgelehnte Anträge» for 14 passages. The rows were set aside unread and the checks made again, before the sheet was built.
- **The answer to a selection that ends in a protocol error is a result** and was not asked again: one of 36.
- **The rule is not exact on where the questions come from.** Its section 2 says the author wrote, chose and marked the 79 search questions. In fact Claude drafted 67 of them, 12 were worded with AI, and the author checked the drafts and marked the passages ([plan of that measurement](../2026-12-25-search-questions/plan.md)). The rule stays as it was frozen; no figure depends on it. Noted on 1 January 2027; until that day the section on the questions of this page said the same.

## Limits

- **One reader.** The author builds the system, confirmed the questions, chose the criterion and rated every answer. In December a second person agreed with him on 14 of 20 verdicts.
- **The judge reads less than the author.** It gets the passages an answer cites, as in December. He had the whole commentary beside the answer. An answer without a statement comes to the judge without any passage.
- **After the fact.** The measurement was planned after the earlier results were known.
- **Six commentaries, 39 sections, one call per question and generator.** The intervals for kappa draw whole sections, the intervals for shares treat answers as independent.
- **One question in five has no answer on purpose.** The share of `nein` is no error rate of the product or of a model.
- **The five answers of 26 December stay unexplained.** They are protected, and nobody looked at them. That V1 finds more on the new questions without an answer supports the missing rule as a cause there and proves nothing for those five.
- **All judges but `jev` come from one provider,** and the providers list no dated versions. The figures hold for 29 December 2026.
- **Same model as the reviewer.** The reviews of the command and the rule ran on `gpt-6.3-astra`, which is also the main judge.
- For the check of single statements: [What the page does not show](../2026-12-29-position-check/README.md#what-the-page-does-not-show).

## Who worked on it, and the review

The author asked the question, chose the criterion and rated. An AI session of this project (Claude Opus 5.6 in Claude Code) wrote the command, the sheet and this page. From the first answer until his last export was committed it read none of them; the commands printed counts, digests, classes, tokens, seconds and cost. The 21 questions without an answer were drafted by Claude (`claude-opus-5-6`) and confirmed by the author on the sheet before he saw the answer.

Before the author got the sheet, one independent read-only review by `gpt-6.3-astra` (effort `ultra`) read command, rule and page without the answers. It reported 21 points, 7 of them of the highest class. 20 were corrected with tests; the last was that the order of the sheet can be rebuilt from the seed in its builder, so the builder stayed outside Git until the last export. The recheck found none of the highest class and five smaller ones: four were corrected and not read again by a reviewer, the fifth cannot occur. A second short review read the two changes the author ordered after the product's repair and found two points on a lock; one was corrected and not read again, one left as ordered. Later changes to the locks were tested with two real processes and not reviewed.

## Repeat

```bash
E=docs/evidence/2026-12-29-judge-more-answers
python3 $E/afterwards.py --check
python3 $E/tables.py --check
python3 $E/position/build.py --check
scripts/analyst python tools/commentary_rag/z4/z5_more.py sheet --read $E/ratings-1.json $E/ratings-2.json --key $E/bogen.key.json --answers $E/answers.json
scripts/analyst python tools/commentary_rag/z4/z5_more.py count --out $E
```

The first four need only this repository. `count` also reads the raw replies of the judges and the ledgers of the generators, which stay outside Git; run twice it gives the same bytes. The paid steps were `answers`, `judge --judge astra-6.3 --instruction v0 --pass 1` and the others in the order of the rule; a complete pass is refused.

| File | Content |
|---|---|
| [rule.md](rule.md) | the rule, with the SHA-256 of everything it rests on |
| `cases.json`, `fragen_bauen.py` | the 100 questions, the lot and the reserve, and how they were made |
| `answers.json`, `bogen.key.json` | what stood on the sheet, and which number is which answer |
| `bogen_bauen.py`, `vorlage.html` | the sheet: its builder and its page |
| `ratings-1.json`, `ratings-2.json` | the author's exports, byte for byte |
| `results.json`, `judgements.json` | the count by the rule, and the bare verdicts of every judge and pass |
| `afterwards.py`, `afterwards-reasons.json`, `afterwards.json` | the section «Described afterwards» |
| `tables.py`, [tables.md](tables.md) | the tables of this page |
| `kontrollen.json`, `kontrollen-schluessel.json`, `auswahlen-p.json` | the 40 constructed statements with their key, and the selections asked of the product |
| [position/](position/README.md) | the measurement of the check on the asked position |
