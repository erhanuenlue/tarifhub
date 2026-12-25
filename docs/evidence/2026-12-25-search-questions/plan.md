# Plan der Suchmessung, festgelegt vor der ersten Suche

Dieser Plan, beide Fragensätze, die Texte und die Skripte sind in einem Commit festgehalten, bevor eine einzige Frage an eine Suche ging.
Danach ändert sich wegen eines Ergebnisses nichts mehr an Fragen, Belegsätzen, Regeln, Zählskript oder Produkt. Zeigt der Lauf einen Fehler
eines Skripts, wird er in einem eigenen Commit behoben, der ihn nennt, und der ganze Lauf wiederholt.

- **Gemessener Stand:** `ac3781f9e005dc87d6e813b8e5a46a3a501f6077` auf `main`. Diese Messung ändert das Produkt nicht.
- **Fragen:** Satz A mit 40 Fragen ([set-a.json](set-a.json), eingefroren am 24. Dezember 2026) und Satz B mit 39 Fragen ([set-b.json](set-b.json),
  eingefroren am 25. Dezember 2026). SHA-256 des kanonischen JSON: `b1f96702e5b5c3f5ff810bfbb0defab85fd6e0cefa08cbd30ec2d28cf7cb9a8a` und
  `4c5f1a9abdc36a185cbda8851d34a0fb0a10c86a1263e7080be4c44a735f14ec`. Daneben liegen Erhans Exporte und Nachrichten im Wortlaut.
- **Texte:** die BAG-Kommentare vom 1. Juli 2022, 1. Juli 2023, 1. Juli 2024, 1. Juli 2025, 1. Januar 2026 und 1. Juli 2026. Kein anderes Dokument wird geöffnet.
- **Herkunft von Satz A:** «28 Fragen hat Claude entworfen und Erhan geprüft: 14 übernommen, 14 präzisiert. 12 Fragen sind mit KI formuliert. Die Belegsätze
  aller 40 hat Erhan markiert, bei 8 der 28 hat er den Entwurf korrigiert.»
- **Herkunft von Satz B:** «39 Fragen hat Claude am 25. Dezember 2026 entworfen und Erhan geprüft: 28 übernommen, 11 umformuliert, keine gestrichen. Die Belegsätze
  hat Erhan markiert, bei 12 Fragen hat er die vorgeschlagene Auswahl erweitert.»

Die Regeln stehen unten in drei Texten, Wort für Wort. Wo sie sich widersprechen, gilt der spätere. Was der erste S5 und S10 nennt, heisst in den
Nachträgen H auf den ersten 5 und ersten 10, und R5 ist R auf den ersten 5.

## Wie die Regeln gelesen werden

Diese Lesarten sind Teil des Plans. Sie füllen, was die Texte offen lassen.

1. **Suchtext.** Nennt die Frage eine Position: `<Frage> (Position <Nummer>, <amtliche Bezeichnung in voller Länge>)`. Sonst die Frage allein. Alle drei Arme erhalten
   denselben Text. Die «Frage allein» aus dem ersten Text ist eine eigene Zeile für H auf Satz A.
2. **Vergleich von Texten.** Beide Seiten in Unicode NFC, ohne Leerraum und ohne Bindestriche. Jede andere Abweichung ist ein Fehlen. Geprüft an den 15 Belegstellen der
   Entwicklungsfälle: Der Vergleich findet dort genau die Passagen, die die Fälle verlangen.
3. **Ort eines Belegsatzes.** Gesucht wird er nur in den Passagen seines eigenen Abschnitts, im Juli 2023 in denen, die unter «2» abgelegt sind. Braucht er zwei Passagen, zählt er
   erst mit beiden, und sein Rang ist der spätere. Stünde er zweimal in seinem Abschnitt, zählte der bessere Ort.
4. **Vollständig** auf den ersten 5 oder 10: Alle markierten Sätze haben höchstens Rang 5 oder 10. Die Reihenfolge ist die der Suche. Gleiche Punkte löst das Produkt nach der
   Kennung der Passage auf, das Zählskript ordnet nichts neu.
5. **Abschnitt.** Massgebend ist das Feld `section`, also der Abschnitt, wie das BAG ihn druckt, auch im Juli 2023. Gerechnet wird mit Brüchen, darum ist ein Ausgleich genau null.
6. **Vorzeichentest.** p = 2 mal die Wahrscheinlichkeit von höchstens min(gewonnen, verloren) bei n = gewonnen + verloren und 1/2, höchstens 1. Unterscheidet sich kein Abschnitt,
   ist p = 1. Unterscheiden sich weniger als sechs, kann p nicht unter 0.05 fallen, und die Seite sagt es. Nach Holm braucht der erste Schritt mindestens sieben.
7. **Intervall.** Je Zug 39 Abschnitte (Satz A: 29) mit Zurücklegen, aus `random.Random(<Startwert>)`. Beide Vergleiche beginnen mit demselben Startwert. Grenzen sind der 250. und der
   9750. von 10 000 geordneten Werten, in Fragen und in Prozentpunkten der gezogenen Fragen.
8. **Regel 4 (c)** zählt Fragen: gewonnen ist eine, die nur der Arm auf den ersten 5 vollständig findet, verloren eine, die nur H so findet. Satz B heisst dort die 36 Fragen.
9. **Regel vom 2. Dezember.** Recall@5 einer Frage ist der Anteil ihrer markierten Sätze, die auf den ersten 5 ganz da sind. Verglichen werden die Mittel über die 76 Fragen.
   Zur zeitlichen Fehlerrate zählt das Skript Passagen einer anderen Ausgabe auf den ersten 5.
10. **Nachschlagen (N).** `section_reader.sections` und die Regel `product_evidence.names`: die Nummer, oder eine Bezeichnung von 6 bis 40 Zeichen. Zum Text gehören die
    Überschrift des Kapitels (einmal je Kapitel), die des Abschnitts und alle Sätze mit den Fussnoten. Für G und ohne Treffer ist es der ganze Kommentar.
11. **Überschuss.** Wörter sind durch Leerraum getrennt. Bei den Suchwegen zählt der Text der Passagen, bei N und G der Text nach Punkt 10. Der Anteil ist die Summe der Wörter
    gefundener Belegsätze durch die Summe aller Wörter. Ein ganzer Satz ist einer aus `section_reader.sections`, der nach Punkt 3 vollständig dabei ist.
12. **Genannt nur mit der Bezeichnung oder gar nicht** folgt derselben Regel über alle Abschnitte des Kommentars der Frage.
13. **Wortüberschneidung.** Anteil der verschiedenen Wörter einer Frage, die auch in ihren Belegsätzen stehen, als Mittel über die Fragen: einmal alle Wörter, einmal ab fünf
    Buchstaben. Wörter wie in der Stichwortsuche, ohne Nummer und Bezeichnung.
14. **Sekunden** je Suche von der Frage bis zur Rangliste, nach einer Suche zum Aufwärmen je Arm und einem ungezählten Vektor je Frage. Der Index des Produkts berechnet
    den Vektor der Frage in jedem Arm, auch für K. Eine reine Stichwortsuche wäre darum schneller als K hier. Die Zeiten entscheiden nichts.

## Was vor der ersten Suche feststand

Gezählt ohne Suche ([checks.json](checks.json), [texts.json](texts.json)), mit `pdftotext` 26.02.0:

- Jeder markierte Satz steht in den Passagen seines eigenen Abschnitts: 143 von 143, davon 70 in Satz A und 68 in den 36 Fragen von Satz B.
- 76 Fragen in 39 Abschnitten, 17 mit zwei, 12 mit einer und 10 mit drei Fragen. In 31 Abschnitten können sich die ersten 10 überhaupt unterscheiden.
- Mehrere Sätze haben 21 der 40 und 23 der 36 Fragen. Diese Zahlen stimmen mit dem zweiten Nachtrag überein.
- **Eine Liste weicht ab.** Der zweite Nachtrag zählte mit `pdftotext` 24.02.0 zehn Fragen, deren Sätze in zwei Passagen liegen. Mit 26.02.0 sind es elf: q01, q03, q06, q17,
  q28, q40, n03, n14, n21, n34 und n35. In 65 Fragen liegt alles in einer Passage. Bei n03 folgen die zwei Passagen nicht aufeinander, dazwischen liegt eine dritte. Ein einziger
  Satz ist selbst geteilt: die Tabelle in n34 (S7).
- Dieselben Worte in einem anderen Abschnitt gibt es bei q36, q40, n36 und n29, wie im Nachtrag.
- Kein Suchtext und kein Paar aus Suchtext und gemessener Passage ist länger als die Grenze der Modelle (512 Token).
- Die sechs Entwicklungsfälle geben die Werte vom 23. Dezember 2026, je Fall und Rangliste ([dev-check.json](dev-check.json)): Recall@5 0.875 für K, 0.833 für H, 1.000 für R.
  Diese Prüfung lief, bevor die Fragen geöffnet wurden.

## Eine Abweichung vom Auftrag, und eine Gegenprobe

Gemessen werden die Passagen des Messindex (`run_index_eval.py`): 17, 8, 20, 10, 11 und 29 je Ausgabe. Auf ihnen beruhen die Regeltexte und die Entwicklungsfälle. Das
Produkt schneidet drei der sechs Ausgaben anders, weil es jede Fussnote zu einer eigenen Passage macht (`product_passages.py`): Juli 2025 mit 12, Januar 2026 mit 12, Juli 2026
mit 31 Passagen. H ist also die Rangfolge des Produkts, aber in diesen drei Ausgaben nicht genau seine Suche.

Darum laufen alle drei Arme zusätzlich auf dem Schnitt des Produkts, mit denselben Fragen und demselben Zählskript. Diese Gegenprobe steht nicht in den Regeltexten. Sie
entscheidet nichts. Kommt sie zu einem anderen Ergebnis, steht das neben dem Entscheid. Die Ziffern der Fussnotenzeichen nimmt das Produkt aus dem Text; für den einen
Satz, den das betrifft (q28 S8), lässt der Vergleich sie auf beiden Seiten weg. Wo beide Schnitte gleich sind, gilt die gemessene Rangliste. Die Fussnote 1 vom Juli 2026
ist im Schnitt des Produkts länger als die Grenze des Rerankers, er liest von ihr nur den Anfang.

## Dateien

| Datei | Aufgabe |
|---|---|
| `scripts/rank.py` | Entwicklungsfälle, Texte, Kontrollen und der Messlauf |
| `scripts/count.py` | jede Zahl, aus den Dateien dieses Ordners, ohne Modell und ohne BAG-Dateien |
| `scripts/test_count.py` | der Test des Zählskripts an erfundenen Ranglisten |

Der Messlauf hält die Prüfsummen von Plan, Fragen, Texten und Skripten fest, und das Zählskript verweigert andere. Ein weiteres Skript setzt die gezählten Werte nach dem
Lauf in die Seite ein. Es rechnet nichts Neues.

## Regeltext vom 24. Dezember 2026

```text
Evaluation 3: the search questions

`search_questions` holds 40 questions with 70 marked evidence sentences, frozen on 24 December 2026 before any search ran on them. The sha256 of
json.dumps(search_questions, ensure_ascii=False, sort_keys=True, separators=(",", ":")) in UTF-8 is
b1f96702e5b5c3f5ff810bfbb0defab85fd6e0cefa08cbd30ec2d28cf7cb9a8a. If yours differs, stop. Commit the set and the plan with the rules below before the
first search, and change neither a question nor a sentence nor a rule after you saw a result.
Origin, said the same way everywhere (page, human-ratings.md, PR): «28 Fragen hat Claude entworfen und Erhan geprüft: 14 übernommen, 14 präzisiert. 12
Fragen sind mit KI formuliert. Die Belegsätze aller 40 hat Erhan markiert, bei 8 der 28 hat er den Entwurf korrigiert.» Never write that he
wrote the twelve, and ask him nothing about it. The field `group` holds «prepared» (28) or «added» (12).
`section` is the section as the BAG prints it. The 40 questions lie in 29 sections: the 28 in 27, the 12 in 12, ten of which the 28 use as well.
Questions of one section are not independent of each other. For July 2023 section_reader returns the printed 2.1 to 2.3 as one section «2».
Before the first search check that every evidence text stands in section_reader.sections of its edition (compare source_sha256 first). White space and
hyphenation belong to the comparison of texts; any other difference stops this evaluation.

Question of the measurement: does the text handed on hold the complete evidence? Ways, all within the question's edition, without a model that
writes:
  S5, S10  today's search (hybrid of keywords and e5), first 5 and first 10 passages. The query is the question with number and designation,
           so that both sides know the same. The question alone is a second, separate line (q26 names its number in the question itself).
  N        the lookup: every whole section that names the position by number or official designation, with its chapter heading; the whole
           commentary when no section names it. Reuse section_reader.sections and the naming rule of product_evidence.
  G        the whole commentary, for the size only. It holds the evidence by construction.
  R5       the first 5 of S after BAAI/bge-reranker-v2-m3 over the first 20, if the model is in the local cache or can be loaded. The rule of
           2 December (docs/evidence/2026-12-03-z1-passage-index.md) waits for a set like this one; apply it with the numbers you get:
           Recall@5 up by at least 0.05 and the temporal error rate not up. run_index_eval.py has the reranker and the metric. If it cannot
           be loaded, say so and leave the rule open.
Rules, fixed on 24 December before any result; copy them into the plan:
  1. Complete: a question is complete when every marked sentence is in the returned text as a whole; pieces of one sentence in several returned
     passages count together. Fix the comparison of texts in the plan and test it on the old development cases. Report the complete questions and the
     marked sentences found. Print every missing sentence word for word beside its question: a missing condition makes an answer incomplete even
     when the rest is there.
  2. Surplus is a second result and never offset against the first: words handed on (median, largest), the share of them that belongs to marked sentences,
     and the number of whole sentences handed on that are not marked. Unmarked means not needed for this question, not wrong.
  3. The two groups stand side by side with their own denominators, 28 and 12, the total of 40 beside them. No test per group. Also count apart: the 6
     questions on refused applications, and the positions the commentary names only by designation or not at all.
  4. Main comparison, one only: N against S10 on complete questions, and the unit is the section, not the question. Per section take the share of its
     questions complete under N minus the share under S10: above zero the section is won, below lost, else tied. Exact two-sided sign test over the
     won and lost sections, the tied ones reported. «Deutlich besser» only below 0.05 and only if in neither group more questions are lost than won. If fewer than six
     sections differ, no result can fall below 0.05: write that the set does not decide it. Beside it the difference in complete questions with a
     95 % interval from resampling whole sections (10,000 draws, seed 20261224).
  5. Recommended input: the way with the fewest words (median) that is complete for at least 38 of the 40 questions. It is a finding; the product does not
     change in this ticket.
  6. Positions with several sections, as cases of their own, in words and without a number of their own: 1368.00 in July 2024 (section 2.1, q13; refused
     application in 3.2, q16) and 1619.00 in July 2025 (section 2.2, q19; refused application in 3.1, q20 and q35). For each of the five questions: which
     sections every way handed on, at which rank the evidence stands, what came along from the other section, and what a reader who has only the right
     number would miss or mix up. List the other questions whose position N finds in more than one section.
Limits for the page: all 40 questions began as text of a model; Claude drafted the 28 and also proposed the lookup; every question comes from a section on
its own position, which favours the lookup, so the result says nothing about questions whose answer stands elsewhere; one judge marked the
evidence; another sentence that says the same counts as a miss; sections of one commentary are not fully independent either; only the finding of evidence
and not the writing; only editions that are open for development; no comparison with the protected questions.
```

## Erster Nachtrag, 25. Dezember 2026

```text
Addendum to Evaluation 3, dated 25 December 2026, written before any search with either set.

Question: does another ranking find the marked evidence more often than today's search? Three arms over the same passages, the product's roles
(commentary only) and always the question's edition: K keywords only (method bm25), H today's hybrid (the product's standard), R the hybrid with
BAAI/bge-reranker-v2-m3 over the first 20. Same index, same query for all three: the question with number and official designation when it names a
position, the question alone when it does not.
Sets: A = the 40 questions of 24 December (28 prepared, 12 added), B = the questions of 25 December. Both frozen by checksum before the first search.

1. Outcome per question: complete when every marked sentence is in the first 5 passages as a whole (rule 1 of 24 December). The same for the first 10.
2. Unit: the section as the BAG prints it, over both sets together. Per section the mean of complete(arm) − complete(H) over its questions. Above zero
   won, below lost, zero tied.
3. Two comparisons, K against H and R against H, on the first 5. Exact two-sided sign test over won and lost sections, Holm over the two at 0.05.
   Beside each the difference in complete questions with a 95 % interval from resampling whole sections (10,000 draws, seed 20261225).
4. An arm is clearly better only if (a) its Holm-adjusted p is below 0.05 with more sections won than lost, (b) in the first 10 it has at least as many
   complete questions as H, and (c) in neither set A nor set B it loses more questions than it wins on the first 5.
   Clearly worse: the adjusted p is below 0.05 with more sections lost.
5. Decision. No arm clearly better: «Kein klarer Unterschied, darum bleibt der heutige Standard.» That is a valid decision. Print the interval beside it
   and write what it leaves open; never write that the arms are equally good. One arm clearly better: that arm is the recommendation. Both: the one
   with more complete questions on the first 5, on a tie the simpler (K before R). The product does not change in this ticket. A clear winner is
   reported with what a change would touch (stored runs, approvals, the live demo), and Erhan decides.
6. The rule of 2 December for the reranker is answered separately with its own numbers: mean Recall@5 of R against H up by at least 0.05, and the
   temporal error rate not up. With the edition filter no passage of another edition can appear, so say that this half holds by construction. If the
   two rules disagree, rule 5 decides about the standard, and the page says so.
7. Shown apart with their own denominators, without a test: set A and set B; by origin 28 (drafted by Claude, checked by Erhan), 12 (formulated with
   AI), B (drafted by Claude on 25 December, checked by Erhan); in B the questions without and with a position; the 31 sections where the first 10
   can differ at all. For every question the rank of each marked sentence in the three arms, and every missing sentence word for word.
8. Word overlap between question and marked sentences per set, as a description: keyword search gains from overlap.
9. N against S10 on set A stays the separate comparison of 24 December with its own test. On set B it is described only: without a position the lookup
   returns the whole commentary.
10. Seconds per search for each arm on this Mac, for information, not for the decision.

Check before anything else, at the very start of the session and without any of the questions: load BAAI/bge-reranker-v2-m3 offline from the cache,
print its revision (on record: 953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e, last run on this Mac on 23 December 2026) and score one neutral pair. Then
reproduce the six development cases of docs/evidence/2026-12-23-search-library.md with the edition filter: Recall@5 0.875 for K, 0.833 for H, 1.000
for R. If the model does not load, download that revision; if a number differs, stop before the frozen questions and report.

Limits for the page: 39 sections are all that the open editions offer, so a difference of about 20 points can be found and a small one cannot; all
questions began as text of a model; one judge; some sections treat the same position in several editions and resemble each other; only the finding of
evidence is measured, not the written answer; another sentence that says the same counts as a miss.
```

## Zweiter Nachtrag, 25. Dezember 2026

```text
Second addendum to Evaluation 3, dated 25 December 2026, written after Erhan marked set B and before any search with either set. It changes the
first addendum only where it says so.

A. Main comparison. For each question of set B Erhan answered whether its marked sentences answer it wholly: yes for 36, no for n02, n09 and n29 (field
   `in_main_comparison`). Wherever the first addendum counts set B, count these 36. Together with the 40 of set A that is 76 questions in the same 39
   sections. In set A he had the same question for the 28 prepared ones and said yes to all; the 12 added ones he marked without it.
B. n02, n09 and n29 are run through the same three arms and described one by one, in words: where each marked sentence ranks, which one is missing, and in
   Erhan's words what the commentary leaves open. No rate, no sum with the others, no test. Nothing here says anything about hallucinations: the
   measurement ends at the text found and nobody writes an answer.
C. Place. A marked sentence counts only where it stands in its own section. The same words in another section do not count: «Diese Änderungen treten per
   1. Juli 2026 in Kraft.» stands in several sections and means another change each time. This concerns q36, q40, n36 and n29.
D. Several sentences. 21 of the 40 and 23 of the 36 have more than one marked sentence, and a question is complete only with all of them. In 66 of the 76 all
   marked sentences lie in one passage, in 10 (q01, q16, q28, q31, q34, q40, n03, n17, n18, n34) in two passages that follow each other. Counted without
   a search and with pdftotext 24.02.0; count again with 26.02.0 before the first search, and if a list differs, print yours. Show the complete questions
   apart for one and for several sentences, and beside them the single sentences found (70 in set A, 68 in the 36), as a description.
E. What this set can detect. Simulated before the first search with the real number of questions per section (17 sections with two, 12 with one, 10 with
   three) and a link of 0.3 to 0.6 between questions of one section. Chance to find a gain of 20 points, for a single comparison and for the stricter step of
   Holm: 78 to 86 % and 69 to 79 % if an arm loses 3 % of the questions H completes, 66 to 74 % and 54 to 64 % at 6 %, 53 to 61 % and 41 to 49 % at 10 %.
   A gain of 10 points: 38 % at best. Print this beside the decision.
F. Position in set B. n34 now names its number in the evidence, because Erhan added the table that assigns TSH to the group. Of the 36, 26 have no
   position, 9 have one that no marked sentence names, and n34 has one that is named; show n34 as a case, not as a group.
G. Origin of set B, for the page and the entry: of the 39 drafts Erhan took over 28 word for word and reworded 11 (n04, n06, n15, n17, n20, n22, n25,
   n27, n31, n35, n37), all 11 in the main comparison; he struck none. In 12 he extended the marked sentences, from 59 to 73 in all.
H. A limit of the passages, seen by Erhan while marking and checked in the parser of the index. July 2023 prints the numbers 2.1 to 2.3 in a form the
   parser does not read. Every passage of its chapter 2 is therefore filed under «2», and two of its eight passages hold the end of one subsection and the
   beginning of the next (2023-07-01/p3/s2/3 and 2023-07-01/p4/s2/2). No text is lost. Marked sentences of q11, q31, q32 and n13 lie in these two; each
   stands there whole and counts like any other. The other five editions have no such passage, so January and July 2026, which the live comparison uses,
   are clean. In n32 the list of sentences on the sheet (section_reader) cut a quoted title at its full stop; the passage and the product's answer hold it
   whole. The index and the parser stay as they are. State it as a limit with p3/s2/3 as the example, and point to
   docs/evidence/2026-11-23-phase4-older-commentaries-inventory.md, which recorded it on 23 November.
```
