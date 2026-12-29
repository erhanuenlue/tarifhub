# Section reader: does it find the reason of a change?

**The result is poor: of the 8 sentences the reader shows as a reason for ten changes, Erhan confirmed 3, and of the 10 reasons
he found, the reader shows 3.**

| | |
|---|---|
| Question | How many of the sentences shown as «Grund (direkt)» does Erhan also read as the reason, and how many of his reasons does the reader show? |
| Step measured | The local model `qwen3:4b-instruct-2507-q4_K_M` (prompt `section-reader-4`) that links sentences of the BAG commentary to the official changes during the edition import, with the checks in code after it ([ADR-035](../adr/035-edition-import-section-reading.md)) |
| Material | One stored comparison, January to July 2026 (`c0df10eba550…`), and the commentary of 1 July 2026 |
| Unit | A sentence for a change: 118 pairs, ten changes, 46 different sentences |
| Judge | Erhan, alone, on 24 December 2026. The judgement is not blinded ([limits](#limits)) |
| Rule | [rule.md](2026-12-24-section-reader/rule.md), written before the first answer and not changed since |

The claim to refute was: every sentence shown as «Grund (direkt)» gives the reason for that change. One counterexample refutes it.
There are 5.

An error of this step shows on the comparison page of the Change Analyst, not in the answers of the product page
([what it means for a user](#what-an-error-means-for-a-user)). The console now says «Grund laut Modell» and names the 3 of 8
([what follows](#what-follows-for-the-console)).

## What was judged, and by whom

Erhan read the ten changes on a sheet. For each change it showed every numbered sentence of one section of the commentary, with its
place in the original. It showed neither the reader's answers nor his earlier decisions. Per sentence he ticked «nennt den Grund»,
«beschreibt die Änderung», both or neither. He finished at 09:40 (Swiss time). He marked no change as not decidable and named no
reason that stands elsewhere, so all ten changes count.

A reason explains why the particular change occurred. A sentence can describe the change and give its reason. A sentence that only
repeats the change is no reason. Erhan accepted this definition on 3 December 2026 (ADR-035).

The ten changes come from 21 of the 24 change groups of the comparison. The other three hold the four positions of the approval
sheet, which [part B](#part-b-the-four-positions-of-the-approval-sheet) covers. [rule.md](2026-12-24-section-reader/rule.md) says how
the changes and sections were chosen.

His [answers](2026-12-24-section-reader/44-urteil-erhan.json) and his [reasons](2026-12-24-section-reader/begruendung-erhan.md), word
for word, were committed before anything was counted.

## The counts

<!-- recount: counts -->
| Shown as | Shown | Confirmed | Ticked by Erhan | Of these shown |
|---|---:|---:|---:|---:|
| «Grund (direkt)», main result | 8 | 3 of 8 | 10 | 3 of 10 |
| «Beschreibt die Änderung» | 9 | 7 of 9 | 10 | 7 of 10 |
| simple word rule, no model | 42 | 6 of 42 | 10 | 6 of 10 |
<!-- /recount -->

- **Shown reasons confirmed:** 3 of 8. The 5 others are three different sentences, two of them shown for two changes each.
- **Reasons found:** 3 of 10. Of the 7 others the console shows 3 as the description and 2 as background. It does not show the last 2 at
  all.
- **Descriptions:** 7 of the 9 shown are confirmed, and 7 of the 10 he ticked are shown.

**The status is better than the sentences.** Each cell gives the changes and, in brackets, the positions they stand at:

<!-- recount: status -->
| Console | Erhan ticked a reason | Erhan ticked none |
|---|---:|---:|
| «Grund genannt» | 5 (170) | 0 (0) |
| another status | 1 (4) | 4 (4) |

A position counts once for each of its changes, so the brackets do not count different positions. The five changes with
«Grund genannt» stand 170 times at 159 different positions, all ten changes 178 times at 165.
<!-- /recount -->

Where the console says «Grund genannt» for one of the ten changes, the commentary does give a reason in Erhan's reading. But for two of
these five changes, A06 and A07, none of the sentences shown as the reason is one of his. For A10 the console says that no reason is given, and he
found one.

**The simple word rule finds more and is wrong far more often.** It calls every sentence of the section a reason that holds a word such
as «aufgrund» or «entschieden», without any model. It finds 6 of his 10 reasons, the reader 3. But only 6 of its 42 sentences are his
reasons, against 3 of 8 for the reader. The model step chooses more narrowly and loses reasons on the way.

## One row per change

The sentence numbers are those of the section. All sentences are in [reading.json](2026-12-24-section-reader/reading.json).

<!-- recount: changes -->
| Change | Positions | Section | Shown as the reason | His reasons | Shown as the description | His descriptions | Status in the console | Word rule |
|---|---:|---|---|---|---|---|---|---|
| A01, 1779.00 added | 1 | 2.1 | S3, S5 | S5, S6 | S6 | S6 | «Grund genannt» | S3, S5, S6 |
| A02, 1777.00, Kumulierbarkeit | 1 | 2.1 | none | none | S10 | S10 | «beschrieben, Grund nicht genannt» | S3, S5, S6 |
| A03, 1474.10, Kumulierbarkeit | 1 | 2.1 | none | none | S11 | S11 | «beschrieben, Grund nicht genannt» | S3, S5, S6 |
| A04, 1474.10, Limitation | 1 | 2.1 | none | none | S12 | S12 | «beschrieben, Grund nicht genannt» | S3, S5, S6 |
| A05, «Bonnes Pratiques», new reference document | 132 | 2.3 | S2 | S2 | S1 | S8 | «Grund genannt» | S2 |
| A06, ten tariff cuts | 10 | 2.4 | S3, S9 | S5, S10, S11, S12 | S7 | S5, S7 | «Grund genannt» | S1, S2, S3, S4, S5, S6, S7, S9, S13, S14 |
| A07, 4707.10 and 4707.20, daily maximum | 2 | 2.4 | S3, S9 | S6 | S6 | S6 | «Grund genannt» | S1, S2, S3, S4, S5, S6, S7, S9, S13, S14 |
| A08, 1762.00, «Oui» to «Ja» | 1 | 4.1 | none | none | none | none | «nicht im Kommentar gefunden» | S2, S3, S6 |
| A09, MedBG reference SR 11.11 to SR 811.11 | 25 | 4.1 | S2 | S2 | S2 | S2 | «Grund genannt» | S2, S3, S6 |
| A10, doubled «und» | 4 | 4.1 | none | S5 | S5 | S6 | «beschrieben, Grund nicht genannt» | S2, S3, S6 |
<!-- /recount -->

A row can stand for many positions: the three confirmed reasons belong to changes of 1, 132 and 25 positions, the changes without any
confirmed reason, A06 and A07, to 10 and 2.

## Two confirmed sentences, and two that are not

- **Confirmed, A05** («Bonnes Pratiques», 132 positions): «Eine Aktualisierung war notwendig, um den technologischen Fortschritten und
  gestiegenen Anforderungen seit 2014 gerecht zu werden.» Erhan: «Satz 2 begründet die Aktualisierung.»
- **Confirmed, A09** (MedBG reference, 25 positions): «In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8 in den Verweisen
  auf das Bundesgesetz vom 23. Juni 2006 über die universitären Medizinalberufe (Medizinalberufegesetz, MedBG; SR 811.11).» It
  describes the correction and gives its reason, and the reader shows it under both roles.
- **Not confirmed, A06** (ten tariff cuts): «Unter Berücksichtigung des Gebots der Wirtschaftlichkeit und Billigkeit erscheint
  diesbezüglich eine Kürzung des Tarifs der Auftragstaxe um CHF 5.- sachgerecht.» The sentence speaks of another position, the
  Auftragstaxe. The console shows it as the reason why the tariff of Vitamin D (1006.00) falls.
- **Not confirmed, A01** (1779.00 added): «Dank der Früherkennung von Schwangeren mit Präeklampsie-Risiko kann der
  Schwangerschaftsverlauf für Mutter und Fötus verbessert werden.» Erhan: «Die Sätze 1–4 sind medizinischer Hintergrund.»

![The reason panel of 1006.00 on the comparison page: both sentences under «Grund laut Modell» speak of the Auftragstaxe](2026-12-24-section-reader/reason-panel-1006.00.webp)

## Part B: the four positions of the approval sheet

For 4700.00, 1368.00, 1012.00 and 1745.00 the current [approvals](2026-12-20-evidence-answer/approvals.json) hold one role per row of the
approval sheet. Erhan gave them to decide what the product answer shows, not to grade the reader. A row can hold a whole list, which
he decided as one: Z04 covers five of the reader's numbered sentences, Z23 three. So the sentences below are derived from his rows and are
not single judgements. This part is never added to the counts above.

<!-- recount: part-b -->
| Position | Shown as the reason | Filed by Erhan as | In his rows filed as a reason | Rows | Sentences of these shown |
|---|---|---|---|---:|---:|
| 4700.00 | 2.5 S8, S16 | S8: «Vorgeschichte»; S16: «nicht zeigen», no statement on the role | 2.4 S1, S2, S5, S8, S9, S10, S11, S12 | 4 | 0 of 8 |
| 1368.00 | 2.5 S4, S8, S9, S13, S16 | S4, S8, S9, S13: «Vorgeschichte»; S16: a reason | 2.5 S16, S17, S18, S19, S20 | 3 | 1 of 5 |
| 1012.00 | none | not applicable | 2.2 S2 | 1 | 0 of 1 |
| 1745.00 | none | not applicable | 2.2 S2 | 1 | 0 of 1 |
<!-- /recount -->

- **4700.00 and 1368.00:** Of the 7 sentences shown as a reason he filed 1 as a reason, 5 as «Vorgeschichte» and 1 under «nicht zeigen».
- **1012.00 and 1745.00:** The console shows S2 as the description of the change. He filed it as the reason.
- **All four:** He filed 9 rows as a reason. They cover 15 sentences of the reader, and the reader shows 1 of them as a reason (Z53).

## Each difference, one by one

*This section is an addition to the rule. Erhan asked for it together with his answers: «Jede Abweichung bitte einzeln untersuchen,
bevor wir Anpassungen am Modell oder am Prompt vornehmen.» It changes no count, no label and nothing in the reader.*

Every sentence of the ten changes that is shown but not confirmed, or ticked but not shown under that role, has one row. The last
column names the step, taken from what the model answered ([links.json](2026-12-24-section-reader/links.json)) and from the role that
code gave the sentence afterwards. The step is a finding. Why it happened is a hypothesis and stands below as one.

### Reasons: 5 shown and not confirmed, 7 ticked and not shown

<!-- recount: differences-reasons -->
| Change | Sentence | He ticked | His reason, word for word | What became of it |
|---|---|---|---|---|
| A01, 1779.00 added | S3 «Dank der Früherkennung von Schwangeren mit Präeklampsie-Risiko kann der Schwangerschaftsverlauf für Mutter und Fötus verbessert werden.» | neither | «Die Sätze 1–4 sind medizinischer Hintergrund.» | The model named it as the reason. Code kept it, because it holds a word that gives a reason («Dank»). |
| A06, ten tariff cuts | S3 «In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung, den Tarif der Auftragstaxe zu überprüfen und entsprechend anzupassen, etwa mittels einer Reduktion per 1. Juli 2026 um CHF 10.-, um sicherzustellen, dass der Verzicht auf «fees for service» nicht zu höheren Entschädigungen der Laboratorien führt.» | neither | none given for this sentence | The model named it as the reason. Code kept it, because it holds a word that gives a reason («empfiehlt»). |
| A06, ten tariff cuts | S9 «Unter Berücksichtigung des Gebots der Wirtschaftlichkeit und Billigkeit erscheint diesbezüglich eine Kürzung des Tarifs der Auftragstaxe um CHF 5.- sachgerecht.» | neither | «Die Sätze 8–9 betreffen hingegen die Auftragstaxe.» | The model named it as the reason. Code kept it, because it holds a word that gives a reason («berücksichtigung»). |
| A07, 4707.10 and 4707.20, daily maximum | S3 «In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung, den Tarif der Auftragstaxe zu überprüfen und entsprechend anzupassen, etwa mittels einer Reduktion per 1. Juli 2026 um CHF 10.-, um sicherzustellen, dass der Verzicht auf «fees for service» nicht zu höheren Entschädigungen der Laboratorien führt.» | neither | none given for this sentence | The model named it as the reason. Code kept it, because it holds a word that gives a reason («empfiehlt»). |
| A07, 4707.10 and 4707.20, daily maximum | S9 «Unter Berücksichtigung des Gebots der Wirtschaftlichkeit und Billigkeit erscheint diesbezüglich eine Kürzung des Tarifs der Auftragstaxe um CHF 5.- sachgerecht.» | neither | none given for this sentence | The model named it as the reason. Code kept it, because it holds a word that gives a reason («berücksichtigung»). |
| A01, 1779.00 added | S6 «Da dieses Screening unter anderem den Blutspiegel des plazentaren Wachstumshormons (Placental Growth Factor, PlGF) umfasst, wird die Position 1779.00 «Placental Growth Factor (PlGF)» in die Analysenliste (AL) aufgenommen.» | reason and description | «Satz 5 liefert den EDI-Entscheid als Voraussetzung, Satz 6 die konkrete Begründung und Aufnahme.» | The model named it for the other role only, as the description. The console shows it there. |
| A06, ten tariff cuts | S5 «Nach Anhören der zuständigen ausserparlamentarischen Kommission (EAMGK-AL) hat das EDI entschieden, den Vorschlag aufzunehmen, die Umsetzung jedoch verursachergerechter zu gestalten: mittels Kürzung des Tarifs der Auftragstaxe um CHF 5.-, was zu Einsparungen von rund CHF 42,5 Millionen führt, sowie mittels Kürzung der Tarife der 10 umsatzstärksten Analysepositionen, was ebenfalls zu Einsparungen von rund CHF 42,5 Millionen führt.» | reason and description | «Satz 5 begründet die verursachergerechtere Umsetzung und beschreibt gleichzeitig die Kürzung.» | The model did not name the sentence. |
| A06, ten tariff cuts | S10 «Von 2019 3 bis 2023 nahmen die von Privat- und Spitallaboratorien durchgeführten Laboranalysen um 22,0 % respektive 28,5 % zu.» | reason | «Die Sätze 10–12 erklären Mengenzunahme, Skaleneffekte, Automatisierung und Zentralisierung.» | The model did not name the sentence. |
| A06, ten tariff cuts | S11 «Die Skaleneffekte, welche sich durch diese Mengenausweitung bei den Laboranalysen ergeben, werden möglichst verursachergerecht bei den umsatzstärksten automatisierten Analysen abgebildet.» | reason | «Die Sätze 10–12 erklären Mengenzunahme, Skaleneffekte, Automatisierung und Zentralisierung.» | The model named it as the reason. Code gave it another role, because it holds no word of the list that gives a reason. The console shows it as background. |
| A06, ten tariff cuts | S12 «Nebst den Skaleneffekten profitieren diese Analysen am stärksten von der fortgeschrittenen Automatisation und der zunehmenden Zentralisierung der Laborlandschaft.» | reason | «Die Sätze 10–12 erklären Mengenzunahme, Skaleneffekte, Automatisierung und Zentralisierung.» | The model named it as the reason. Code gave it another role, because it holds no word of the list that gives a reason. The console shows it as background. |
| A07, 4707.10 and 4707.20, daily maximum | S6 «Aufgrund der Tarifkürzung der Auftragstaxe wird zudem die maximale Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte (TP) pro Tag angepasst.» | reason and description | «Satz 6 enthält bereits die vollständige Ursache und die konkrete Änderung von 18 auf 13 Taxpunkte.» | The model named it for the other role only, as the description. The console shows it there. |
| A10, doubled «und» | S5 «In der deutschen Fassung der AL steht unter Punkt 4 der Limitationen der Positionen 6500.50, 6500.51, 6500.53, 6500.56 das Wort «und» zweimal.» | reason | «Satz 5 identifiziert den Fehler, Satz 6 beschreibt dessen Behebung.» | The model named it for both roles. Code gave it another role, because it holds no word of the list that gives a reason. The console shows it as the description. |
<!-- /recount -->

All 5 unconfirmed sentences were named by the model, and the check in code let each through because of a single word. Of the 7 lost reasons, 4 were
lost at the model's step (2 not named, 2 named as the description only) and 3 at the code's step: the model had named them as the
reason.

### Descriptions: 2 shown and not confirmed, 3 ticked and not shown

<!-- recount: differences-statements -->
| Change | Sentence | He ticked | His reason, word for word | What became of it |
|---|---|---|---|---|
| A05, «Bonnes Pratiques», new reference document | S1 «Aktualisierung des Referenzdokumentes «Bonnes Pratiques» Die «Bonnes Pratiques - Für die klinische Anwendung der Hochdurchsatz-Sequenzierung (HDS)» werden von der Schweizerischen Gesellschaft für Medizinische Genetik (SGMG) erstellt.» | neither | none given for this sentence | The model named it as the description. Code kept it, because it found the change named in it. |
| A10, doubled «und» | S5 «In der deutschen Fassung der AL steht unter Punkt 4 der Limitationen der Positionen 6500.50, 6500.51, 6500.53, 6500.56 das Wort «und» zweimal.» | reason | «Satz 5 identifiziert den Fehler, Satz 6 beschreibt dessen Behebung.» | The model named it for both roles. Code kept it, because it found the change named in it. |
| A05, «Bonnes Pratiques», new reference document | S8 «In der AL wird die Referenzierung in den entsprechenden Positionen1 angepasst.» | description | «Satz 8 beschreibt die Anpassung in der AL.» | The model named it as the description. Code gave it another role, because it did not find the change named in it. The console shows it as background. |
| A06, ten tariff cuts | S5 «Nach Anhören der zuständigen ausserparlamentarischen Kommission (EAMGK-AL) hat das EDI entschieden, den Vorschlag aufzunehmen, die Umsetzung jedoch verursachergerechter zu gestalten: mittels Kürzung des Tarifs der Auftragstaxe um CHF 5.-, was zu Einsparungen von rund CHF 42,5 Millionen führt, sowie mittels Kürzung der Tarife der 10 umsatzstärksten Analysepositionen, was ebenfalls zu Einsparungen von rund CHF 42,5 Millionen führt.» | reason and description | «Satz 5 begründet die verursachergerechtere Umsetzung und beschreibt gleichzeitig die Kürzung.» | The model did not name the sentence. |
| A10, doubled «und» | S6 «Der Fehler wird im PDF- und im ExcelFormat der AL behoben.» | description | «Satz 5 identifiziert den Fehler, Satz 6 beschreibt dessen Behebung.» | The model did not name the sentence. |
<!-- /recount -->

### Erhan's three questions

**The four changes without a stated reason (A02, A03, A04, A08).** The console shows no reason for any of them, as he judged. This is
the work of the check in code. The model had named a reason in all four cases:

| Change | The model's reason | What code did |
|---|---|---|
| A02 | 2.1 S10, also as the description | kept the description only: no word that gives a reason |
| A03 | 2.1 S11, also as the description | kept the description only: no word that gives a reason |
| A04 | 2.1 S12 and S13, also as the description | kept S12 as the description, showed S13 as background |
| A08 | 2.1 S9, also as the description, and 2.5 S19 | dropped both links: no linked sentence holds enough words of the edit |

**The four sentences he ticked for both roles.** One of the four is shown under both:

| Change | Sentence | Shown as the reason | Shown as the description |
|---|---|---|---|
| A01 | 2.1 S6 | no | yes |
| A06 | 2.4 S5 | no | no |
| A07 | 2.4 S6 | no | yes |
| A09 | 4.1 S2 | yes | yes |

In A01 and A07 the model named the sentence as the description only. Both sentences hold a word that gives a reason («Da», «Aufgrund»),
so code would have shown them as a reason too, had the model named them as one.

**A08 as the negative test.** A sentence under either role would be an error, and the console shows none, not even as background. The
reader passes this test, but the model alone would not have: in section 4.1, the one on the sheet, it named nothing, and in sections 2.1
and 2.5 it proposed sentences on quality controls and on the newborn screening. The check in code dropped them. The word rule would
have called three sentences of section 4.1 a reason.

### Why it happened: hypotheses

None of these was tested.

- **One section, two reductions.** Section 2.4 explains the cut of the Auftragstaxe and the ten tariff cuts together. The model may not
  have told the two apart. What the code does here is certain: for a tariff change it asks whether the section names the position, not
  whether the sentence does, and then one word such as «empfiehlt» is enough.
- **The word list may be too short for a factual reason.** Growing volumes, economies of scale or a word printed twice are reasons that
  no word of the list announces. In section 2.4 they stand in a list after «Die Gründe für die Tarifsenkungen sind folgende:».
- **The model may tend to give a sentence one role.** This would fit A01 and A07, but not A09.

### What could be tried later

Nothing of this was tried, and the rule excludes it as a response to these answers: there is no second edition pair on which a change
could be checked.

- Drop a sentence as a reason when it names only the designation of another changed position. S3 and S9 of section 2.4 name the
  Auftragstaxe.
- Count the items of a list that the commentary itself introduces as reasons.
- Ask the model about both roles for each sentence, instead of two lists for each change.
- Repair one line of the prompt: for a designation with a colon, such as that of 1374.00, it cuts the name of the group. The model reads
  this line, so it stays as it is today.

## What an error means for a user

- **Where it shows:** on the comparison page «Modell schreibt (Vergleichsweg)», in the list of positions, the totals and the reason
  panel. A user can read a sentence there as the reason of a change although it speaks of another one, or miss the real reason. Every
  sentence is verbatim and opens its place in the original, so the user can check it.
- **It also reaches the model that writes the answer on that page.** The passages of the sentences linked as reason or description stand
  first among the passages it receives. Its statements still pass their own checks. This page does not measure what a wrong link
  changes there.
- **Where it does not show:** in the answers of the product page. They come from the official values and from sentences that Erhan
  approved one by one, and do not use this reader.
- **No tariff value is involved.** The values come from the comparison of the frozen records.

## What follows for the console

The rule fixed these consequences before the answers.

- **The role is now called «Grund laut Modell»** instead of «Grund (direkt)», because not every sentence under it is confirmed.
- **The status stays «Grund genannt»**, because Erhan found a reason for every change that carries it.
- **One sentence names the count**, under the totals of the comparison page and in the reason panel: «Geprüft am 24. Dezember 2026: Bei 10
  Änderungen dieses Vergleichs hat der Autor 3 der 8 als Grund gezeigten Sätze bestätigt.»
- **The count stands only beside the reading that was judged.** The key of a comparison does not show this, because a fresh import gets the
  same key with other roles. The API therefore compares the content at every request: the positions, kind and column of all 24 groups,
  and per role the section and the SHA-256 of every sentence (`tools/commentary_rag/judged_reading.py`). Beside any other reading the
  console says «Für diesen Vergleich nicht geprüft.»
- **The reader, its prompt, its rules and its checks stay as they are.**

*Added on 29 December 2026:* beside each judged sentence the console now also says what Erhan found, and the sentence with the count ends
with «Die anderen 5 betreffen 13 Positionen und sind dort gekennzeichnet.» ([record](2026-12-29-reason-marks.md)). Counts, labels and
reader are unchanged.

## Limits

- **One judge, who is also the author, one edition pair, one model.** The result describes this comparison and no other. Each sentence was
  judged once, so his own consistency is not measured.
- **The judgement is not blinded.** Two sources told Erhan something about the reader, or could have:
    - On 24 December 2026 at 01:36 (Swiss time), before he had seen the sheet, a message in the project chat told him: «In einem ersten
      Vergleich fehlten fünf von neun Gründen, die du freigegeben hattest. Deine Produktseite ist davon nicht betroffen, nur die
      Vergleichsseite.»
    - From 01:42 to 09:52 the same day, so until after his answers, the project's working board showed the same first comparison in more
      detail: of the nine sentences he had approved as a reason for the four demo positions the reader shows none as a reason, and none
      of the four it shows is one of his. A file attached there gave sentence numbers of section 2.5 and named section 2.4. This became
      known after the answers, so the frozen rule.md does not mention it. Nobody recorded whether he read it.
      *Added on 27 December 2026:* asked about it, Erhan answered on 24 December 2026 at 09:57 (Swiss time) that he had read nothing there between 01:42 and 09:52. This is his own statement, and it came after his answers. The message of 01:36 did reach him, so the judgement is still not blinded.
- **What the two sources concern:** the positions of part B, none of the ten changes. Section 2.5 is not on the sheet. Section 2.4 is, for
  A06 and A07, and no sentence of it was named. That first comparison was a rough one. The valid count is part B above, and it differs: there, one of his nine rows is shown as a reason.
- **The reader's roles were reachable all along**, on the comparison page, which he was asked to leave closed, and in the project's files.
- **What Erhan says about it:** «Ich habe den Bogen «Gründe» mit allen zehn Änderungen und 118 Satzbewertungen unabhängig ausgefüllt und
  fertig gemeldet, ohne die Modellergebnisse einzusehen.» His statement and the two sources stand side by side here. Whether the sources
  moved his answers cannot be said.
- **The rule was not written blind either.** Its author, a coding agent, had seen the reader's roles. Before the delivery `score.py` ran
  once on these files to see that it finishes, and its output was deleted unread.
- **An earlier example.** The approval guide of 20 December used one sentence of section 2.1 as its example of a reason for 1779.00 (A01).
- **One section per change.** Footnotes were not judged. The times in the answers file say when the last tick of a change was saved, not
  how long he read.

## Checked against the stored comparison

`reading.json` and `links.json` equal the stored comparison: 24 groups, 187 changes at 174 positions, 1076 quoted sentences and the full
text of all ten sections, 0 differences. The store was opened read only. Its import ran on the reader code of `5e1f13b`. What the model
reads, the rules and the checks are the same today. A second script that shares no code with `score.py` and reads the store instead of
`reading.json` gave the same counts for reasons, descriptions, the word rule, the status table and part B.

One label differs since this page was written: the stored comparison and `reading.json` show the change of 1374.00 with a piece of its
designation, because code cut the label at a colon inside it. Code now builds the label from the change («Taxpunkte 13.1 → 11.8»). A
repeated import finds the comparison stored and writes nothing, so the corrected label appears only after an import into a new store.

The order of the commits in the pull request shows that the rule, the script and the roles came first, then the answers with the
reasons, then the counts.

*Added on 26 December 2026, from that pull request:* on 24 December, in UTC, `ff02c891` at 08:58:34 holds the rule, its script and the reader's roles, `0a6632fa` at 08:58:40 Erhan's answers and reasons,
and `c10c6db4` at 08:58:55 the counts.

## Independent review

Codex reviewed the pull request #262 on 24 December 2026, read only, with `gpt-6.3-astra`, effort `ultra`, codex-cli 0.180.0. It reproduced
`result.json` byte for byte and found the order of the commits, the approved wordings and the prompts in order. It reported three points,
and all three were corrected:

| Finding | Correction |
|---|---|
| A retry that replaces an incomplete comparison during a request could put the count beside the numbers of the earlier reading. | The API reads the comparison, the positions and the roles from one state of the store. |
| Part B read as if Erhan had judged 15 sentences one by one. | The page says that they come from nine rows of the approval sheet. |
| The positions in brackets count a position once for each of its changes. | The page says so and gives the number of different positions. |

A second run checked only these corrections. Its result is in the pull request.

*Added on 26 December 2026, from that pull request:* the second run read `1f9421cc..4a6f1d85` with the same model, effort and version. It confirmed all three corrections and reported no P1. Its one P2: no
committed file proves the model, effort and version this section names. The pull request suggests a documented limit and records no decision.

*Added on 27 December 2026:* that file exists now. [runs.json](2026-12-24-section-reader/review/runs.json) holds both runs with range, model, effort, version and times, copied from Codex's own session logs, and the results stand beside it word for word ([review](2026-12-24-section-reader/review/codex-review.txt), [recheck](2026-12-24-section-reader/review/codex-recheck.txt)). The logs stay on the author's machine. Their SHA-256 are in the record.

## Run it again

From the repository root. The first command prints nothing when the counts are the same. The last one needs the stored comparison, which
is not in the repository.

```bash
D=docs/evidence/2026-12-24-section-reader
A=docs/evidence/2026-12-20-evidence-answer
PYTHONPATH=tools/commentary_rag python3 $D/score.py $D/reading.json $D/44-urteil-erhan.json $A/approvals.json $A/sheet-state.json | diff - $D/result.json
python3 $D/recount.py
python3 docs/evidence/human-ratings/recount.py
scripts/analyst python -m pytest tools/commentary_rag/test_judged_reading.py -q
```

```bash
python3 docs/evidence/2026-12-24-section-reader/check_reading.py store.db
```
