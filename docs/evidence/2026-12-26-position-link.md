# Where does the cited section name the position that was asked about?

**Below each statement of a model that cites a passage, the comparison page now says in one line where the cited section of the BAG commentary
names the position, or that the code does not find it there. The line is about the source, never about the statement.** 39 of the 40 false
statements of the [measurement of reversed meanings](2026-12-26-reversed-meaning.md) would carry a line that names a link, as 31 of its 32 true
ones do (counted on the rows that landed with #274). So the line confirms nothing.

| | |
|---|---|
| Page | `/change-analyst/vergleichsarm`, below the mark and the source buttons of each statement shown |
| Written by | Code (`tools/commentary_rag/position_link.py`), from the cited passages, the positions asked about and the whole commentary. It is never given the statement's text |
| Why | The judges read a statement beside its passages and are not told which position was asked about. Of the 35 statements that Erhan did not judge «belegt» in [entry 14](human-ratings.md#14--71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026), 33 have a remark on that tie |
| What stays | The release gate, its thresholds, the judges, the 174 answers of the product page and every stored run. The line is made after the gate, from what the gate released |

## What the line says

Every line begins with «Zur Quelle, nicht zur Aussage: ». One real case of each kind, from stored statements of the product's models:

| Kind | Asked, passage | The line, after its first words |
|---|---|---|
| number | 1368.00, page 6 | Abschnitt 2.5 (S. 6) nennt 1368.00 an der zitierten Stelle. |
| name | 4700.00, page 5 | Abschnitt 2.4 (S. 5) nennt 4700.00 an der zitierten Stelle, mit dem Namen «Auftragstaxe». |
| heading | 1779.00, page 3 | Abschnitt 2.1 nennt 1779.00 im Titel, nicht an der zitierten Stelle (S. 3). |
| footnote | 6203.56, page 4 | Abschnitt 2.3 nennt 6203.56 in Fussnote 1 (S. 4), nicht an der zitierten Stelle (S. 4). |
| section | 1006.00, page 4 | Abschnitt 2.4 nennt 1006.00 an einer anderen Stelle (S. 5), nicht an der zitierten (S. 4). |
| other heading | 1474.10, page 3 | Abschnitt 2.1 nennt 1474.10 an einer anderen Stelle (S. 3), nicht an der zitierten (S. 3). Der Titel nennt 1779.00, nicht 1474.10. |
| correction | 6107.35, page 8 | Die zitierte Stelle in Abschnitt 4.1 (S. 8) nennt 6107.35 nicht, beschreibt aber die Korrektur von «11.11» zu «811.11», die in der Spalte «Limitationen» von 6107.35 steht. |
| none | 1006.00, page 6 | In Abschnitt 2.5 (S. 6) findet der Code 1006.00 nicht. |

Of several cited passages the nearest link counts, in the order of this table. A cited section that names none of the positions gets a line
of its own. A number counts only as a position's number: not as an amount («1368.00 TP») and not inside a longer number. A name counts only
where the commentary itself ties it to the number. The name in the workbook does not count: 6234.56 is called «Adrenogenitales Syndrom», and
section 2.5 means the disease.

**What it does not say:** whether the statement is true, or whether it holds for this position. A note below the statements says so once.

## The counts

Two scripts read the stored statements of earlier evidence again. No model was asked. `scripts/shown.py` counts statements by what their lines say and compares this table
with the data. The rows of 24 December hold only statements that were shown. The row of 15 to 20 December also holds statements that were withheld, and the last two rows hold the test statements
of the measurement of reversed meanings:

| Statements | Count | A line names a link | Only «findet der Code … nicht» | No line: no passage beside it |
|---|---:|---:|---:|---:|
| Approved commentary sentences on the product page | 1117 | 1117 | 0 | 0 |
| Entry 14, judged «belegt» | 36 | 36 | 0 | 0 |
| Entry 14, judged «teilweise» | 31 | 30 | 0 | 1 |
| Entry 14, judged «nicht belegt» | 4 | 1 | 3 | 0 |
| 24 December, today's local model, shown | 100 | 87 | 0 | 13 |
| 24 December, the local model before it, shown | 122 | 83 | 17 | 22 |
| Runs of 15 to 20 December, with a passage | 671 | 654 | 17 | 0 |
| Reversed meaning, false | 40 | 39 | 1 | 0 |
| Reversed meaning, true | 32 | 31 | 1 | 0 |

- **The approved sentences are one control:** a person tied each of them to its position, and the code finds a link for all of them.
- **The 17 shown statements of the earlier local model are the other:** none of their cited sections names the position, and all 17 say so.
- **The line cannot stand in for a judgement:** 31 of the 35 statements that Erhan did not judge «belegt» have a line that names a link.
- **No line:** a statement that the code confirmed at the amendment can stand there without a passage of the commentary.
- The 671 are combinations of question, wording and cited passages, each counted once. They hold 629 different wordings.

`scripts/recount.py` counts statements too and, under `lines`, each position asked about separately. For the runs of 24 December it takes the passages the model itself cited and
counts the withheld statements in rows of their own (`results.json`).

## A second reading

`scripts/recount.py` also reads the BAG's PDF a second time without the stored passages and without `position_link.py`: it takes the words as `pdftotext`
26.02.0 prints them, cuts them at the section headings and notes each number of a position's form (`sections.json`). Made again from the
original, the file is the same. Each of the 174 changed positions was then put beside each of the 31 passages, 5394 pairs.

- **Wherever a number decides, both readings agree**, in these pairs and in all statements the script reads.
- They differ in 33 of the 5394 pairs. In 8 the code finds the name «Auftragstaxe» in section 2.4, which prints no 4700.00. In 25 it finds the
  correction of section 4.1, which names none of the 25 positions.

## Twenty statements read by the session

After the code was committed, `scripts/draw.py` drew 20 of the 671 statements with the seed 20261226, and drew again until at least five had a
line «findet der Code … nicht» (draw 34, seven statements). The session that built this, a model and not Erhan, held each of the 27 lines against the
text of the whole section in the BAG's PDF. **All 27 are right.**

| Nr. | Asked | Cites | Line | What the section prints |
|---:|---|---|---|---|
| 1 | 4700.00, 1006.00 | 2.5, S. 7 | other heading; none for 1006.00 | 4700.00 on page 6 only; of the ten analyses it says how many, not which |
| 2 | 1779.00 | 2.1, S. 3 | number | «Die Position 1779.00 ist nicht kumulierbar mit der Position 1777.00» |
| 3 | 4700.00 | 2.5, S. 6 | name | «die Auftragstaxe um CHF 10.- zu reduzieren» |
| 4 | 4700.00 | 2.4, S. 4 | name | «den Tarif der Auftragstaxe zu überprüfen» |
| 5 | 6203.56 | 2.3, S. 4 | footnote | the first number of footnote 1, none in the text |
| 6 | 1012.00, 1745.00 | 2.2, S. 3 | number | both, in the title and in the sentence |
| 7 | 4700.00, 1368.00 | 2.4, S. 5 | name; none for 1368.00 | «der abgerechneten Auftragstaxen»; no 1368.00 and no screening in 2.4 |
| 8 | 4700.00, 1368.00 | 2.4, S. 5 | name; none for 1368.00 | the same passage; the statement is about its other reasons |
| 9 | 4700.00 | 2.5, S. 7 | other heading | 4700.00 on page 6 only, title 1368.00 |
| 10 | 1762.00 | 2.6, S. 7 | none | the handbook, no number at all |
| 11 | 4700.00 | 2.5, S. 6 and 7 | number | «21.6 TP für 4700.00» on page 6 |
| 12 | 4700.00 | 2.4, S. 4 | name | as 4 |
| 13 | 4700.00, 1006.00 | 2.4, S. 4 | name; section for 1006.00 | 1006.00 in the table on page 5 |
| 14 | 4700.00, 1368.00 | 2.4, S. 5 | section; none for 1368.00 | the passage on transAL-2 names neither; «Auftragstaxe» on page 4 |
| 15 | 4700.00 | 2.4, S. 5 | section | as 14 |
| 16 | 4700.00, 1368.00 | 2.4, S. 5 | section; none for 1368.00 | as 14 |
| 17 | 4707.10, 4707.20 | 2.4, S. 4 | section | both further down on page 4 |
| 18 | 1012.00, 1745.00 | 2.2, S. 3 and 4 | number | both on page 3 |
| 19 | 1368.00 | 2.5, S. 6 | number | «der Tarif für die Position 1368.00 von 59.4 TP auf 64.4 TP» |
| 20 | 4700.00, 1368.00 | 2.4, S. 5 | section; none for 1368.00 | as 14 |

Number 8 shows the limit best: the passage does name the Auftragstaxe, and the statement speaks of something else in it.

## How it reads on the page

The session looked at the built page at 1440, 390 and 320 px: a run with eleven statements, a pair, a statement with «findet der Code … nicht», a
false statement above the true one it was made from, a stored run and an answer with nothing released. Nothing runs over the edge. The stored
run and the empty answer show no line. The line is small grey print without a tick or a colour of its own, and its first words deny what a hurried reader might
take it for. That reader is more likely to skip it than to take it for a confirmation. This is the session's impression, no test with readers.

## Limits

- The judges are still not told the position.

    *Added on 26 December 2026: this stays a reasoned limit.* No model checks whether a statement holds for the position asked about. The line leaves that to the reader, who can open the page. Why the
    judges are not simply told:

    - The wording of both checks would change. Their thresholds and the choice of V1b were set with today's wording, and all rates reported for the two checks come from judges that were not told a position.
    - The verdicts behind V1b ([entries 12, 13 and 31](human-ratings.md), 150 statements) weigh a statement against its passages alone. They could not serve as reference for the new question.
    - Code finds where a section names a position, not whether «Diese Änderung» means it.

    As an outlook, not as a plan: a check of its own for this question, which sees the statement, its passages, their section and the position. It would have to be measured on verdicts made for it before it
    withholds anything.
- «Findet der Code … nicht» does not mean that the statement is wrong. The other lines do not mean that it is right.
- «Diese Änderung» can stand in a passage that names two positions. The line cannot say which is meant.
- Of several cited passages only the nearest is named.
- The name of 1368.00 is also part of the name of a laboratory. One passage of section 2.5 on page 6 holds only «Neugeborenen-Screening Labor», and
  the line counts that as the name. The title of the section names 1368.00.
- Stored runs have no lines.
- Only the commentary of 1 July 2026 was read.
- Whether the line helps a reader was not measured.

## Run it again

Offline, without a key or a model, in under a minute:

```bash
scripts/analyst python docs/evidence/2026-12-26-position-link/scripts/recount.py --check
scripts/analyst python docs/evidence/2026-12-26-position-link/scripts/shown.py --check
scripts/analyst python docs/evidence/2026-12-26-position-link/scripts/draw.py
scripts/analyst python -m pytest tools/commentary_rag/test_position_link.py -q
```

With the BAG's original at hand, `scripts/recount.py sections --pdf <file>` writes `sections.json` anew; the script checks the file's SHA-256 first.
The counts stand in `results.json` and `shown.json` of `docs/evidence/2026-12-26-position-link/`.
