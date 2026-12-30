# 29 December 2026 · Whole statements, and amounts with what the source says of them

The author found three faults in model text. They could reach readers at «Entwurf» and «Prüfung» on the main page
and on the comparison page. Code builds the valid answer on the main page separately. These checks apply to the
model text on both routes. They skip statements confirmed against the brief, even though the comparison page
introduces the list with «bei jeder Aussage».

**Evidence from development, 29 and 30 December 2026.** Supporting test judges let the code decide each case.
The author's examples helped identify the faults. The development answers helped choose the rules. There is
no estimate here of how often a new answer will be right.

## What was wrong and what holds now

| Fault | On `f3ad6cac`, every judge confirming | Now | Tests |
|---|---|---|---|
| A text that breaks off or holds a mark of the prompt («... zu kürzen (`<passage id=`») | shown | withheld: «Der Text der Aussage ist abgebrochen oder enthält technische Zeichen» | `test_statement_text.py`; on both routes `test_a_broken_text_reaches_no_reader_on_either_route` |
| Another position's amount. «Mit dieser Massnahme sollen jährlich rund CHF 85 Millionen eingespart werden» behind the cut of 1245.00; the source says it of the Auftragstaxe | shown | withheld: «Die Prüfung konnte die Aussage keiner Position sicher zuordnen» | `test_amount_context.py` |
| A proposal told as the decision. «Die Auftragstaxe wird um CHF 10.- reduziert»; recommended were CHF 10.-, decided CHF 5.- | shown | withheld: «Die Quelle nennt diesen Betrag nur als Vorschlag, die Aussage sagt das nicht eindeutig» | `test_amount_context.py` |

Why the older checks let them through: the judges read a statement beside its passage, and every word of these stands there. The attribution asks which position
a section is about by its heading, and section 2.4 of July 2026 treats the Auftragstaxe and ten other positions under a heading that names none.

## Why the rule changed

Two rounds of finer word rules failed. Each repair opened the other direction. A forecast beside a decision
could make the decision look like a proposal. Splitting a tariff change at a comma could lose the verb that
gave its direction. The product now starts from the amounts in the cited commentary and accepts a few known
forms. An unfamiliar form can withhold a correct statement. This is a deliberate cost.

- The test table in `test_amount_context.py` records who owns each amount in the two 2026 commentaries.
  The 10 TP in section 2.5 belong to the Auftragstaxe. The 18 and 13 TP in section 2.4 belong to both
  supplements. The range CHF 8 to 10 for a fee supplies no separate decision for CHF 10.
- The check reads the named subject of each part of the sentence. Without a name it looks to the left,
  then to the rest of the sentence, the earlier sentence and finally the question together with the last
  named subject. A tariff step from the brief needs one clear direction. A total needs a word for the total
  and either all its positions or no individual subject. An unnamed group needs a plural.
- When every cited occurrence only proposes the amount, the statement needs a report with a finite verb,
  a condition in the subjunctive or a forecast directly after the report or its next forecast. The report and
  forecast use a closed vocabulary and words of the source. A separate statement cannot supply the recommendation.
  A later assertion of implementation needs a decided amount of its own.
- The gate preserves earlier attribution decisions first. Removing a broken subject cannot undo a veto on
  the next sentence. After either product check removes a statement, the text check follows references such
  as «Mit dieser Reduktion» in the first sentence of each following statement until the chain ends.
  Each pass can only remove statements. The export keeps the new causes under their own names.

## What the choice cost

A prototype withheld **49 of 1375** development statements for the two amount causes together. The previous
version at `9c4f99d4` withheld 11. Some additional refusals caught errors such as «auf CHF 10.- reduziert».
A separate session tried the prototype on the 176 July statements shown by the earlier product and judged
by the author. It withheld 10. Six belonged to the nine statements that missed the asked position. The author
had judged four right. A stricter rule that removed every following statement without its own named position
withheld 19 of 176 and about 20 more of the 1375. That cost led to the narrower check for references.
These figures describe the choice of rule. They are prototype results on data used for that choice and give
no independent measurement. The original product results in chapter 10 belong to `6925c886`, before this change.

For the code here, [count.py](2026-12-29-text-and-amounts/count.py) starts with every statement visible and
applies the two product checks until nothing more disappears. It uses 189 recorded development answers about
1 January and 1 July 2026. [counts.json](2026-12-29-text-and-amounts/counts.json) lists the statements.

| Cause | Statements out of 1375 |
|---|---:|
| `broken_text` | 8 |
| `unclear_subject`, including references after a removal | 34 |
| `amount_proposed` | 35 |

The two latter causes account for 69 statements. The eight broken texts include six with passage numbers
and two unfinished copies of a table. No count here says how many of the withheld statements are false.

## Independent checks

On `9c4f99d4`, the gate showed 51 of 99 wrong examples and withheld 3 of 13 right examples. In 25 more
examples written before reading the prototype vocabulary, it showed 9 of 20 wrong examples and all 5 right
ones. The current gate with supporting judges withholds all 119 wrong examples and shows all 18 right ones.
The examples include the cases that led to repairs. The tests also keep a separate list of 38 correct
wordings withheld on purpose, among them «Der Runde Tisch riet dazu» and a contrast with «Statt um CHF 10.-».
These examples test behaviour on the two commentaries. They cannot establish performance on other texts.

## What did not change

The amount check reads digits in francs and tax points. It does not assess percentages, amounts written out
in words or whether a figure is a level or a change. The text check does not parse German grammar.
The default `answer_gate.RECORDED` keeps the earlier checks for a replay. A stored run lists only the checks
that ran at the time. The gate version stays `answer-gate/7`. Official values, prompts, thresholds and
recorded answers stay unchanged. The product tests use scripted providers.
