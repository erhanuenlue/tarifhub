# 24 December 2026 · An answer to every changed position

*Note of 25 December 2026: the answers now begin with what changed, in a new approvals file that takes this one's place
([25 December](2026-12-25-short-answers.md)). This page and its folder stay as the record of 24 December. The commands at its end repeat its results at
commit `cb954a80`.*

**Result.** The product page `/change-analyst` now answers a question about each of the 174 positions that changed between the Analysenliste of
1 January and of 1 July 2026. Until now it could do so for four. Every answer is built by code from official values and from sentences of the BAG
commentary that Erhan approved. No model writes or chooses anything in it.

- An oracle that shares no code with the answer read the official files itself and compared: **174 of 174 answers agree, and both pairs.**
- **164 positions show a reason, 9 only a description, and for 1 the commentary says nothing** (1762.00). Where there is no reason, the page says so.
- Of the six answers that existed, 4700.00, 1368.00 and their pair did not change by one byte. In 1012.00, 1745.00 and their pair one sentence
  moved from «Grund der Änderung» to «So beschreibt der Kommentar die Änderung», with a fixed notice in its old place. Nothing else changed.
- Every statement names the page or cell where it can be checked, 1519 of them, except the notices that say something is absent, 177.
- 20 of 20 negative controls took the sentence or value away.

The files are in the [folder beside this page](https://github.com/erhanuenlue/tarifhub/tree/main/docs/evidence/2026-12-24-all-changed-positions).

## What was approved, by whom

Erhan is the only rater and the author of the system. He answered two sheets on 24 December 2026.

| Sheet | Finished (MEZ) | Questions | «ja» | «nein» | «unsicher» |
|---|---|---:|---:|---|---|
| `freigabe-436e7686a851` | 19:18 | 24 | 19 | 3: F04, F05, F17 | 2: F14, F22 |
| `nachtrag-98f72ff3d420` | 19:50 | 8 | 8 | 0 | 0 |

The supplement settles the five questions without a «ja». His remarks to them stand word for word in
[his ratings, entries 32 and 33](human-ratings.md#32-freigabebogen-fur-170-positionen-24-dezember-2026). Only «ja» allows a text. F05 kept its «nein», so
that sentence appears nowhere.

`scripts/build_approvals.py` turns the two sheets into `approvals.json`: one row per position and sentence.

| Rows | Number |
|---|---:|
| approved for the 170 other positions | 539 |
| approved for 1012.00 and 1745.00, replacing Z26 and Z28 of the first file | 2 |
| «nicht zeigen» («nein») | 7 |
| undecided («unsicher», each put again by the supplement) | 54 |

The 16 fixed notices and the note at the list of positions stand apart, in no count of sentences. A question that the supplement put again is counted
once, with its later answer. The first file (`4339ddef50e4…`) is unchanged.

**His remarks bind too.** F09, F10 and F11 stand together and in this order, or not at all; for the ten analyses concerned «Modell ordnet» therefore
answers «Nichts zu ordnen». The group of the ten is called «Tarif gesenkt, umsatzstärkste Analysen». The sentence «Sie ist auch nicht mit der Position
1474.10 …» never stands without the one before it, also not as the proof of a link.

### One sentence he reads differently now

On 20 December he approved one sentence as the reason for the change of 1012.00 and 1745.00. On 24 December he looked at it again: «Der Kommentar
beschreibt aber nur den Wechsel der Referenzfassung. Weshalb sie aktualisiert wurde, bleibt offen.» Both judgements are his, and the
earlier one stays where it was recorded. The stored runs of 20 December keep the old heading.

## Why a sentence belongs to a position

A reader sees under each sentence, in the closed part «Zuordnung und Suche», what links it to the position, and can open that place. Code proves the link
again from the sources for every answer. If it no longer holds, the sentence goes.

| Kind | What a reader can check | Sentences | Example |
|---|---|---:|---|
| a | the number stands in the sentence | 33 | 4707.10: «… der Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte …» |
| b | the title of its section names the number | 18 | 1779.00: «2.1 Position 1779.00 Placental Growth Factor …» |
| c | the name of the position stands in the sentence | 5 | 4700.00: «Auftragstaxe» |
| d | the sentence beside it names the number | 8 | 6500.50: «Der Fehler wird im PDF- und im Excel-Format der AL behoben.» |
| e | another sentence, or a table, of the section names it, and the title names no position | 85 | 1006.00: the table of section 2.4 lists «Vitamin D 1006.00 20» |
| **f** | a footnote in the section's title lists the number | 396 | 6203.56: footnote 1 on page 4 |
| **g** | the sentence names the correction that is the position's change | 25 | 6107.35: «Ziffer 8», and «11.11» became «811.11» |
| **h** | another sentence names it, the title names another position | 2 | 1777.00: the title of section 2.1 names 1779.00 |

f, g and h are new. The numbers count the sentences of the 174 single answers, 572 in all.

- **f:** footnote 1 on page 4 lists exactly the 132 positions whose remarks changed there. A test asserts the equality. The call in the title is checked by
  its printed size on the page.
- **g:** exactly 25 positions have the change «11.11» to «811.11», read from the workbooks. A test asserts that no other has it.
- **h** stands only where the approval names it itself. No rule offers it.
- e also reads a title that stands behind its chapter's title («4. Redaktionelle Anpassungen»), checked on the page. The date of the 25 rests on e and g.

The label at 6203.56 reads: «Der Satz steht in Abschnitt 2.3 des Kommentars, und die Fussnote 1 im Titel dieses Abschnitts zählt unten auf Seite 4
Positionen auf, darunter 6203.56.»

## What the page shows that it could not show before

- **A new position.** 1779.00 has a card «neu in der Liste» with 73.3 tax points. The July list and the amendment confirm the value, and the number stands
  neither in the January workbook nor in the January PDF, both read whole. The page never says «von 0 auf».
- **Two more columns**, Kumulierbarkeit and Gynäkologie und Geburtshilfe, and an empty cell as «(leer)». The workbook has to hold the cell without a value
  and the stored brief has to say so too. A missing cell stays unconfirmed.
- **Notes about the files of the BAG**, each with the place in every file it names. See the next section.
- **Two changes in one position** (13 positions): each sentence and notice says which one it belongs to.
- **The list of all 174 positions** below the six prepared questions, searched by number or designation and grouped by what changed.
- **No repeated sentence in a pair.** What «Beide Positionen» quotes is not quoted again below; a line points there. That is two cards in 1012.00 with 1745.00
  and five in 4700.00 with 1368.00. Links side by side that would read the same also show the first words of their place.

A designation of more than 200 characters, a list of criteria at 50 positions, now only begins the heading and stands whole in a closed part below it.

## Six positions whose files disagree

The reference to the act on medical professions was wrong in some files and right in others. What each of the five files prints, read by the oracle:

| Position | PDF January | Excel January | Amendment | PDF July | Excel July | Shown |
|---|---|---|---|---|---|---|
| 6206.55 | 811.11, p. 669 | **11.11**, I1049 | no entry | 811.11, p. 670 | 811.11, I1050 | the error stood in the Excel file only |
| 6206.56 | 811.11, p. 671 | **11.11**, I1050 | 811.11, p. 35 | 811.11, p. 672 | 811.11, I1051 | the error stood in the Excel file only |
| 6299.56 | 811.11, p. 882 | **11.11**, I1231 | 811.11, p. 195 | 811.11, p. 889 | 811.11, I1232 | the error stood in the Excel file only |
| 6299.61 | **11.11**, p. 888 | **11.11**, I1234 | **11.11**, p. 201 | 811.11, p. 895 | 811.11, I1235 | the amendment still prints the old reference |
| 6299.62 | **11.11**, p. 890 | **11.11**, I1235 | **11.11**, p. 203 | 811.11, p. 897 | 811.11, I1236 | the amendment still prints the old reference |
| 6299.50 | **11.11**, p. 874 | 811.11, I1227 | 811.11, p. 187 | 811.11, p. 881 | 811.11, I1228 | not among the 174; the note stands at the list |

All 130 entries of `sr-vergleich.json`, 26 positions in five files, were read again without a difference.

These six are lasting regression tests. They run in CI on recorded inputs: briefs, passages, workbook rows and the words of the nine pages the notes speak of.
CI has no originals. **It cannot see whether the recorded words are what the BAG files print, nor the pages the notes do not name.** `scripts/oracle.py` checks
both against the originals, on a machine that has them.

## How it was checked

`scripts/ask_all.py` asks all 174 positions and both pairs through the API. `scripts/oracle.py` uses the Python standard library alone. It reads the two workbooks
from their XML, both lists, the amendment and the commentary through `pdftotext`, and the sentences from the approvals files at their spans in the store. It writes
[`results.json`](https://github.com/erhanuenlue/tarifhub/blob/main/docs/evidence/2026-12-24-all-changed-positions/results.json): every statement of every answer with its places.

- **The list of positions is right.** Comparing every row of both workbooks, the oracle finds the same 174 positions.
- **The PDFs were compared as well**, 1279 positions. 6299.50 is the only one whose text changed in the PDF and not in the workbooks. 1762.00 and 6206.55 changed in the
  workbooks alone.
- **The workbooks say it themselves.** Their column «letzte Änderung (Datum)» moved for 172 rows. It moved for 6299.50, whose text there did not change, and not for
  1762.00 and 6206.55, whose text did. The answers do not use this column.
- **The oracle was tested too.** `scripts/mutate.py` spoils a recorded answer in one place at a time, and the oracle has to notice. The first run saw 24 of 25: it did not
  notice a date sentence marked in the wrong section of the same page. That gap is closed, 25 of 25.
- **Every place opens.** `scripts/open_places.py` opened each of the 1247 different places the answers name through the viewer's own routes, and each was found and
  marked. In a browser, on the built page, the six questions and twelve other positions were asked, and every link opened its original with a mark. At 390 pixels nothing
  scrolls sideways, and every control has a name.
- **What had no place:** the three notices that say something is absent. For 1762.00 all 8 pages of the commentary were searched, for the other two both approvals files.

The differences of the first runs came from the oracle, none from an answer. It misread position numbers stored as binary fractions (1281.10) and footnote calls printed without a
space, and it counted the date column above as a change of content.

### The six earlier answers

`scripts/six_answers.py` recorded each of them before and after in eight shapes: both revisions, «Agent» and «Modell ordnet» without a model and with a scripted stand-in, and
twice from the committed test inputs. [`six-answers.json`](https://github.com/erhanuenlue/tarifhub/blob/main/docs/evidence/2026-12-24-all-changed-positions/six-answers.json) holds
every difference. 4700.00, 1368.00 and their pair: none. The other three: the row, its role, its heading and place, and the notice with its source.

### Negative controls

Each was run through the API with one thing changed in memory:

| Changed | Gone |
|---|---|
| the hash of the text after, of the text before, or a value before | the sentence bound to it, and one whose link quotes it |
| one character of a sentence's hash; a «nein» in his answers | that sentence |
| 6203.56 taken out of footnote 1 | all three sentences of 6203.56 |
| 6500.50 added to the 25 | it never appears |
| F09, F10 or F11 void, one at a time | all three, each time |
| another file behind a note, five times | the note and both its sentences |
| the empty cell missing from the workbook | the text card and both sentences |
| 1779.00 found in the January files | the card and all three sentences |
| the approval of the sentence that a link quotes | that sentence and the one linked by it |
| 4700.00 named in the second file; a «nein» turned into «ja» by hand | everything the second file grants |

## What the simple search finds

The search never decides what is shown. For each approved sentence the page says whether its passage was among the first ten hits. Counted over the 174 single answers, without
a threshold and without tuning:

| Section | All parts | None |
|---|---:|---:|
| 2.1 | 6 | 1 |
| 2.2 | 14 | 0 |
| 2.3 | 264 | 132 |
| 2.4 | 16 | 58 |
| 2.5 | 10 | 9 |
| 4.1 | 62 | 0 |
| Together | 372 | 200 |

No sentence was found in part. For the 132 genetic positions the search finds the passage with the description and the date, not the one with the reason. An answer built from the
hits alone would have missed 200 of 572 approved sentences.

## Independent review

Codex reviewed the diff `b936361b..d9e5d4e2` of PR #264 once, read-only, with `gpt-6.3-astra` at effort `ultra` (codex-cli 0.180.0). It confirmed that the committed approvals are the 541 he
gave, that no pair hides a sentence, that the oracle uses no product code, and that no note stands against one of its files. It found no wrong answer in the committed state. It
found seven places where the code relied on the approvals file being right, one of them P1:

| Finding | Correction |
|---|---|
| P1: a link could quote a sentence he refused, or one whose own approval had ended | a link of the second file quotes only a sentence that stands approved at the same position itself |
| a row moved to another change, or a «nein» turned by hand, was accepted | the API reads only the file whose SHA-256 it pins, and a test holds that file to his answers |
| a row without its bound change fell back to the older rules | every row and notice of the second file is bound, or the file is void |
| a replacing row could hold a field that keeps the sentence away | it may hold exactly the fields of the row it replaces and its binding |
| a notice could name a prepared position in its link | the link is checked as well |
| a link's title and other sentence were checked in the stored passages only | they are read on their printed pages again |
| a brief without a text field looked like one that says «empty» | the field has to be there |

Each has a test that failed before. The recorded answers are the same before and after the correction. Codex then read the correction once more, `d9e5d4e2..1b576725`, with the
same model and effort, and found nothing. In neither run did it execute the whole test suite or open the originals.

## Limits

- **The comparison reads the workbooks.** 6299.50 was corrected in the PDF alone, so it is not among the 174. The page says so at the list.
- **Two rows of the amendment (6299.61, 6299.62) still print the old reference.** The page says so in both answers.
- **The comparison sees positions only.** The change in the introductory remarks (Article 48 KVG, section 4.2 of the commentary) is not in it.
- **One rater, who builds the system.** The sheet showed him his earlier judgements, so it is not blind.
- **He approved sentences for groups of positions**, not each of the 174 answers. Nobody has judged whether the answers are complete or usable.
- **His «brauchbar» for the two pairs was given on the earlier display.** It is asked again after this change, together with 1012.00 and 1745.00.
- **How a chapter without position numbers is linked is a rule for this commentary**, not a general one. Another edition needs its own look at f, g and h.
- **Stored runs do not announce the new heading.** The runs of 20 December are held to the first file alone, so the list does not say that the role of the sentence at
  1012.00 and 1745.00 has changed since.
- **«Agent» and «Modell ordnet» are measured on six questions.** The page says so beside every other position.

*Added on 26 December 2026.* Two of these limits have changed. The stored runs to 1012.00 and 1745.00 (P05 to P08) now carry the notice that approvals have
changed since the run. They still show their sentence under the heading of their day. «Measured on six questions» holds for the search decision alone. What is known about
the order a model gives stands on the page [Modell ordnet, compared blind](2026-12-26-model-order/README.md).

*Added on 26 December 2026, on two more limits.* «Nobody has judged whether the answers are complete or usable» no longer holds for the answers of a deliberate sample, and for these only: on 25 December Erhan judged 20
answers in a first round, the same 20 and five more in a second and 18 in a third ([what he found, in German](2026-12-26-product-answers/README.md)). That says nothing about the others. Both pairs, 1012.00 and
1745.00 were judged again that day, after the change this page describes.

## Repeat

The checked originals and a copy of the stored comparison are needed, and no key.

*Added on 26 December 2026.* `build_approvals.py`, `ask_all.py`, `oracle.py` and `mutate.py` of this folder check the state of `cb954a80` and are run there. Later approvals changed the answers, so on a
later state they stop with exit 1. The commands for today's answers stand under [Repeat of the second round's fixes](2026-12-25-second-round-fixes.md#repeat).

```bash
export TARIFHUB_ANALYST_STORE_URL="sqlite:///$PWD/.scratch/comparison.db"
export TARIFHUB_DB_URL="$TARIFHUB_ANALYST_STORE_URL"
D=docs/evidence/2026-12-24-all-changed-positions
scripts/analyst python $D/scripts/build_approvals.py --check
scripts/analyst python $D/scripts/ask_all.py .scratch/answers.json
python3 $D/scripts/oracle.py .scratch/answers.json .scratch/comparison.db --write $D/results.json
python3 $D/scripts/mutate.py .scratch/answers.json .scratch/comparison.db
scripts/analyst python $D/scripts/open_places.py .scratch/answers.json
unset TARIFHUB_ANALYST_STORE_URL TARIFHUB_DB_URL
scripts/analyst python -m pytest tools/commentary_rag/test_all_changed_positions.py -q
python3 docs/evidence/human-ratings/recount.py
```

The page in a browser, in `apps/tarifguard`, against a running console (`ANALYST_E2E_URL`):

```bash
npx playwright test -c playwright.analyst.config.ts e2e-live/evidence-answer.spec.ts
```
