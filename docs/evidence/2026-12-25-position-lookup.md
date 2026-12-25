# 25 December 2026 · Any position number typed into the search field gets a proven answer, and 14 answers have a reading note

**Result.** Whoever types a number that is not among the 174 changed positions into the search field of `/change-analyst` now reads what the BAG's four files prove of it.

- **1105 positions are proven unchanged** between 1 January and 1 July 2026: the whole row of the workbook and the whole entry of the PDF, in both editions. The page says so with the tax points and opens the four places.
- **A number that stands in none of the four files is said to be in none.** A file that cannot be read never gives «unverändert» or «nicht in der Liste».
- **Below 14 answers stands a short reading note**, where a quoted sentence of the BAG points to something the answer does not show.
- **No answer changed.** All 174 answers and both pairs are what they were, in JSON byte for byte and in the visible text character by character.

Code reads and compares the files, no model. Script and results are in the [folder beside this page](https://github.com/erhanuenlue/tarifhub/tree/main/docs/evidence/2026-12-25-position-lookup).

## What the page says

| Typed | What stands below the count of hits |
|---|---|
| 1021.00 | «1021.00 Albumin: keine Änderung zwischen den Fassungen vom 1. Januar 2026 und vom 1. Juli 2026. Der Tarif beträgt in beiden 2.3 Taxpunkte.», and four links |
| 3451.00 | the same with 42.3 tax points, and the [notice](2026-12-25-list-notices.md) that workbook and PDF of July do not say the same |
| 1999.00 | «1999.00 steht in keiner der beiden Fassungen der Analysenliste (1. Januar 2026 und 1. Juli 2026). Bitte prüfe die Nummer.» |
| 6299.50 | the note that was there before, no second text |
| 4700.00, 1779.00 | the list, as before |

## What is compared

«Unverändert» needs all of it:

- the number stands in the workbook and in the PDF of both editions;
- every filled cell of the row is equal, character by character, the two date columns included;
- every word of the printed entry is equal, in its order and under the same label, from its head to the next entry. Only whitespace and line breaks do not count;
- the tax points of all four files are one number.

Whatever falls short of that is never called unchanged. A position the stored comparison holds is changed, new or removed, and its answer speaks. 6299.50 changed in the PDF alone: of its row nothing moved but the date of the last change.

## The counts

| Status | Positions |
|---|---:|
| unchanged | 1105 |
| changed | 173 |
| new (1779.00) | 1 |
| changed in the PDF alone (6299.50) | 1 |
| **Together** | **1280** |

At 46 of the 1105 the two files of July differ in their wording, and the notice stands there now as well. [`results.json`](https://github.com/erhanuenlue/tarifhub/blob/main/docs/evidence/2026-12-25-position-lookup/results.json) names them.

## How it was checked

| Check | Result |
|---|---|
| All 1280 positions against a second opinion (`erwartet.json`), made outside this repository by other code | equal: status, name, tax points and the PDF pages of both editions. No deviation to explain |
| 50 numbers that exist in no file, chosen by a fixed rule | 50 times «nicht in der Liste» |
| The 14 numbers that are only the beginning of a rounding remainder in a cell (1024.0999999999999 is stored for 1024.10) | 14 times «nicht in der Liste» |
| One thing changed in memory, 15 510 times: a character of a cell, of the printed entry, of the tax points or of a date, a missing entry, a file that cannot be read | never «unverändert»; without one of the files always «nicht prüfbar», also for a number of no file |
| Input that is no position number, digits of other scripts included | refused before any file is opened, and not repeated in the reply |
| The places of all 1280 positions in every edition that holds them, 5118 | the mark on exactly the position's number, and the cells of its tax points and name; 84 of them opened through the API |
| The built page at 1440 and 390 px: the six numbers above, the 46 with a notice, the 14 with a note, both pairs, and requests that fail | no deviation, no sideways scrolling, 49 links opened with their mark at each width |
| The 174 answers and both pairs, recorded before the first change and at the end | equal in JSON but for time and ID, and in the visible text. Of the whole page only the notes are new, at 15 questions |
| Ten answers in eight shapes, with «Agent» and «Modell ordnet» as a scripted stand-in | 80 of 80 equal byte for byte |
| The list of the stored runs and all twelve, as JSON and as pages | equal byte for byte |
| `check.py` of the [list notices](2026-12-25-list-notices.md) | its `results.json` byte for byte |

**Lasting tests** run in CI on recorded pages and rows: `test_position_lookup.py`, `test_reading_notes.py`, `number-lookup.test.tsx`, `reading-notes.test.tsx` and `position-lookup.spec.ts`. **CI cannot see** the originals: the other positions, whether
the recorded pages are what the BAG prints, and the real marks. `check.py` and `look.mjs` check that on a machine that has them.

## The reading notes

In the third round of his review, on commit `2e396729`, Erhan remarked at four answers (6500.56, 1374.00, 4707.20 and 1314.00) that «Der Fehler», «den Vorschlag» and «ebenfalls» lack what they refer to. What the four remarks ask for is the
missing reference, not another answer. He approved three texts for them on 25 December 2026, before they were built.

| Note | Text | Stands at | Rests on |
|---|---|---|---|
| «den Vorschlag» | «Mit «den Vorschlag» ist die Empfehlung des Runden Tisches zur Auftragstaxe 4700.00 gemeint. Das ist eine Empfehlung, kein Entscheid:», the quote, «Was das EDI entschieden hat, steht oben unter «Grund der Änderung».» | the ten analyses with the highest turnover: 1006.00, 1245.00, 1314.00, 1374.00, 1446.10, 1718.10, 1727.10, 1749.00, 3333.00, 3396.00 | section 2.4, page 4 |
| «nun beschlossenen Änderungen» | «Mit den «nun beschlossenen Änderungen» meint das BAG das ganze Paket aus Abschnitt 2.4 «Tarifanpassung Analysenliste aufgrund Empfehlung Runder Tisch Kostendämpfung», nicht {Nummer} allein. «Ebenfalls» verweist auf frühere Massnahmen, die der Kommentar im Satz davor nennt.» | the same ten, 4700.00, 4707.10, 4707.20, and the pair 1368.00 and 4700.00 | section 2.4, pages 4 and 5 |
| «Der Fehler» | «Mit «Der Fehler» ist das doppelte «und» unter Punkt 4 der Limitationen gemeint. Der Satz dazu steht oben unter «Grund der Änderung».» | 6500.56 | section 4.1, page 8 |

- **The quote is sentence 3 of section 2.4, and at the ten it stands only as the wording of the recommendation.** It is no reason of their change, has no heading of the answer's cards and is not counted among its sentences. Code reads it from the stored commentary; the file with the texts holds only its place and SHA-256.
- **A note stands only while the answer shows the sentence it explains**, and the stored commentary holds that sentence and every place the note rests on. One changed character in any of them takes that note away and leaves the others; the page checks it once more against the answer on screen.
- **The answers he judged are unchanged.** The notes stand below them, in a part of their own, and come with a request of their own.

## Independent review

Codex reviewed the diff `e0a12908..4ac94148` of PR #271 once, read-only, with `gpt-6.3-astra` at effort `ultra` (codex-cli 0.180.0). It found all 1280 states equal to the second opinion, no control that gives «unverändert», no invalid
input that opens a file, the answers unchanged and every reading note at its sentence. It reported no P1. Its four P2:

| Finding | What became of it |
|---|---|
| 14 numbers got no sentence, because a rounding remainder in a cell begins like them | corrected: a number counts as printed only where it stands whole |
| an open page kept the general change after one of its files was gone | corrected: every later response of the route takes it away or brings it back |
| with the January list unreadable, the notice on the two files of July was missing | corrected: it stands whatever January proves |
| the route gave no places for the 173 changed positions | corrected: it gives them for every position, in each edition that holds it |

One failing test per finding was written before the correction. No count above changed with it but the places. The recheck of the correction stands in the pull request.

## Limits

- **«Unverändert» speaks of these two editions only**, not of an earlier or a later one.
- **It speaks of the position's own entry, not of the general rules of the list.** The one change there stands on the page below the list of positions.
- **Nobody has judged the answers together with the notes.**
- **For three cases no sentence was approved, and the place stays empty.** Four numbers are no position, and yet a file prints them: 2520.00 and 2610.00 as tax points, 6225.56 and 6230.61 in the workbook's text of another position. «Steht in keiner der beiden Fassungen» would be
  wrong there. The same holds for a request that fails, and for a change in the PDF alone without an approved note, which does not occur in these files.
- **Columns without a heading are not read.** No row of either workbook holds anything in one.
- **The first look-up or answer after a start of the API reads two whole PDFs.** The answer does not wait for it, its notice does. It took about 7 seconds, the next one 0.04 seconds.

## Repeat

The checked originals and a copy of the stored comparison are needed, and no key. `check.py run` and each `look.mjs` take about a minute.

```bash
export TARIFHUB_ANALYST_STORE_URL="sqlite:///$PWD/.scratch/comparison.db"
export TARIFHUB_DB_URL="$TARIFHUB_ANALYST_STORE_URL"
N=docs/evidence/2026-12-25-position-lookup
scripts/analyst python $N/scripts/check.py run $N/results.json
scripts/analyst python -m pytest tools/commentary_rag/test_position_lookup.py tools/commentary_rag/test_reading_notes.py -q
(cd $N && shasum -a 256 -c SHA256SUMS)
```

With the API and a built console running:

```bash
(cd apps/tarifguard && node ../../$N/scripts/look.mjs http://127.0.0.1:3000 ../../.scratch/shots 1440)
(cd apps/tarifguard && node ../../$N/scripts/look.mjs http://127.0.0.1:3000 ../../.scratch/shots 390)
```

The recordings before and after are made with `ask_all.py`, `unchanged_answers.py` and `page_text.mjs` of the [short answers](2026-12-25-short-answers.md), on the commit before this change and on this one.
