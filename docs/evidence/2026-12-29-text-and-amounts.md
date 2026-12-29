# 29 December 2026 · Whole statements, and amounts with what the source says of them

The author judged answers of two models and named faults that a reader could meet. Each was looked for in the product as it stood on commit `f3ad6cac`,
with judges that confirm everything, so that only the code decides. Three could reach a reader of the model's draft and of the comparison page, on both
routes. Two checks in code now stop them. The valid answer of the main page was never concerned: code builds it, and no model writes in it.

Evidence label: **reproduced, then tested**. The tests ask no real model. The author's findings on his judged answers named the three faults, and the cause of
the second was found on nine of those statements. The rules were then written and tested on recorded answers of the development and on cases of the project.
One test sentence, the one with CHF 85 million, is a sentence of the commentary itself, which models copied in both.

## Limits first

- **Both checks read words and their places, not meaning.** They were written on the commentaries of 1 January and 1 July 2026 and on one section made up
  for the tests. A commentary with other words needs another look.
- **Amounts are francs and tax points.** The amount check skips percentages. A true sentence can still name another
  position («Bei rund der Hälfte der abgerechneten Auftragstaxen ...» in an answer on 3333.00) without answering
  the question.
- **A statement that is right in substance can go.** One that puts a passage number into its text is withheld whole, because no text is changed after it was
  checked. So is one that repeats another position's amount without naming that position: «Bisher wurden für Mikroskopie und Kultur bei negativem Resultat
  78.3 TP verrechnet» in an answer on 3489.00 tells of 3417.00, and by its words the code cannot tell it from «Bisher wurden 78.3 TP verrechnet», which
  would give 3489.00 a tariff it never had.
- **This is no measured gain.** Nobody counted on new answers how many false statements remain.

## What was wrong and what holds now

| Fault | On `f3ad6cac`, every judge confirming | Now | Tests |
|---|---|---|---|
| A text that breaks off or holds a mark of the prompt («... zu kürzen (`<passage id=`») | shown | withheld: «Der Text der Aussage ist abgebrochen oder enthält technische Zeichen» | `test_statement_text.py`; on both routes `test_a_broken_text_reaches_no_reader_on_either_route` |
| Another position's amount. «Mit dieser Massnahme sollen jährlich rund CHF 85 Millionen eingespart werden» behind the cut of 1245.00; the source says it of the Auftragstaxe | shown | withheld: «Die Prüfung konnte die Aussage keiner Position sicher zuordnen» | `test_amount_context.py` |
| A proposal told as the decision. «Die Auftragstaxe wird um CHF 10.- reduziert»; recommended were CHF 10.-, decided CHF 5.- | shown | withheld: «Die Quelle nennt diesen Betrag nur als Vorschlag, die Aussage sagt das nicht» | `test_amount_context.py` |

Why the older checks let them through: the judges read a statement beside its passage, and every word of these stands there. The attribution asks which position
a section is about by its heading, and section 2.4 of July 2026 treats the Auftragstaxe and ten other positions under a heading that names none.

## What the checks cost on the recorded statements

[`count.py`](2026-12-29-text-and-amounts/count.py) puts the 1375 statements of 189 recorded answers of the development through both checks as if every one had been
released. It names 19 ([`counts.json`](2026-12-29-text-and-amounts/counts.json)).

- 5 give another position's amount to the position asked about, and 6 tell the proposal as the decision. All 11 were read; none was right as it stood.
- 8 have broken text. Six statements from 15 December contain a passage number. Two copy a table without its ending. These counts say nothing about factual accuracy. Since 16 December the
  model is told to write no passage number, and no answer recorded since has one.

Then they were run over the 176 statements of the two models that the product showed for July 2026 among the author's judged answers ([what the
product showed, by his verdicts](2026-12-29-judge-more-answers/position/README.md)): they withhold 5, all five among the nine that did not concern the asked position, and all five repeat the CHF 85
million the second rule was built on. Of the other four, two name the Auftragstaxe themselves and two tell of earlier cuts. This describes the repair. It is
no measurement: nobody knows from it how often the faults come up in new answers. Those answers describe the product before the two checks: the product of
29 December 2026 at `6925c886`; the gate decides the same at `f3ad6cac`, because the third check is off.

## A second reading, and what it changed

A second reader, another Claude session, then wrote 26 right statements about the two commentaries, on purpose close to the rules and without a statement of the judged answers. The
checks withheld 16 of them. Three causes were repaired: a proposal set against the decision or told as an aim («Statt um CHF 10.- wird der Tarif der Auftragstaxe
nur um CHF 5.- gesenkt»), and an amount of the asked position itself («Der Tarif steigt um 5 TP», «Pro Analyse werden insgesamt CHF 81.- vergütet» on
1368.00). The third was the end of a quotation. Wrong statements with the same words were put beside them and are withheld as before: «Die Auftragstaxe wird um CHF
10.- statt um CHF 5.- gesenkt», «Der Tarif sinkt um 5 TP». The tests hold both kinds. Of the 26, 6 stay withheld: four repeat an amount of another position
without naming it, two give a sum of their own that the source prints only as the proposal. The counts above were taken again after the repair and are the same.

## Independent checks on the two commentaries

A further reading used new statements with judges that always agree. The two API routes were also exercised with scripted
answers. These are regression tests. They do not measure how often a model makes these mistakes.

- With an unfinished statement about the Auftragstaxe removed first, «Die gesamte Vergütung bleibt gleich.» could pass
  where the earlier attribution had refused it. Attribution now runs first. Each further pass can only remove statements.
- A position named in a statement takes precedence over the question. In the January comparison, 78.3 TP belongs to
  3417.00. Writing 3489.00 next to the amount does not make it that position's tariff.
- «Der Runde Tisch riet dazu» introduces a proposal. The expected savings can follow in a later sentence. A decision
  in a separate sentence or on the other side of «statt» cannot borrow that introduction. The upper end of a fee range
  gives no evidence for a tariff cut of that size.
- An ellipsis after an unfinished clause such as «dass die Vergütung ...» now withholds the statement. The check does
  not parse German grammar.

The follow-up review found a case where removing a false cut left «Diese Reduktion ...» next to another
position. The product now withholds that reference even when it contains no amount. It also separates the direction
of a change from its purpose, a tariff from a fee mentioned alongside it, and a conditional warning from a decision.
The export keeps the two new causes under their own names. The recorded groups stay unchanged.

Three true examples were already refused by the section check with the recorded settings. Two use «dafür» in the
January comparison of diagnostic methods. One gives the recommendation on the Auftragstaxe from the July section on
screening. The product keeps these vetoes. The development count above was reproduced with the same 19 statements.

## What did not change

The comparison page lists the checks that can withhold a model statement. A statement confirmed against the official brief skips the final text and amount checks.
The replays of recorded decisions name the older checks only (`answer_gate.RECORDED`), so every committed count stays as it was, and the page of a stored run
does not name the new ones. No prompt, no threshold, no
official value and no frozen file changes, and no paid call was made.
