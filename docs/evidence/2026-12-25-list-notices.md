# 25 December 2026 · Where the BAG's Excel file and its PDF of the July list do not say the same

**Result.** The BAG publishes the Analysenliste of 1 July 2026 twice, as a workbook and as a PDF. The two do not say the same everywhere.

- **The tax points are equal at all 1280 positions.** All 1280 were compared.
- **The wording differs at 76 positions, in 81 cells** of the eight text columns. 30 of the 76 are among the 174 changed positions.
- **At these 30 the page `/change-analyst` now shows a notice below the answer:** both wordings, each with its place and a link to the original. TarifHub does not decide which file is right.
- **Below the list of positions stands the one general change** that belongs to no position: a reference in chapter 1 of the list, on page 4.
- **No answer changed.** All 174 answers and both pairs are what they were, in JSON and in the visible text.

Code reads and compares both files, no model. The files are in the [folder beside this page](2026-12-25-list-notices/).

## What it means for a reader

Whoever reads only one of the two files can read another condition than someone who reads the other. Three examples:

| Position | In the workbook | In the PDF |
|---|---|---|
| 3451.00, Anwendungen pro Primärprobe | cell H905: «1 pro Antibiotikum, maximal 5» | page 1282: «1 pro Antibiotikum» |
| 3517.10, Anwendungen pro Primärprobe | cell H964: «1» | page 1341: «1 pro Spezies» |
| 3403.00, Resultat | cell G854: «negativ» | page 1231: «ql» |

None of the three is a changed position, so the page has no answer and no notice for them yet. Among the 30 is 6225.60: its limitation names position 6225.56 in the workbook (cell I1084)
and 6226.56 in the PDF (page 710).

*Later on 25 December 2026: the notice now stands at the 46 other positions as well, when their number is typed into the search field ([position look-up](2026-12-25-position-lookup.md)).*

## The rule

It was fixed before any result was looked at, holds for every position alike and has no exception for one.

- **Does not count:** case, spaces and line breaks, soft hyphens, «http://» and «https://», quotation marks and punctuation. Both texts are read after Unicode NFKC.
- **Counts:** every letter and digit, a mark directly between two digits («1285.00», «1-10», also where a line breaks after the dash of a range), and the signs ± < > ≥ ≤ % / + = *.
- **Tax points** are compared as decimals.

Two readings of the rule were settled with it: a dash is a dash whatever its length, and any other symbol counts, because a notice too many is better than silence.

In the PDF each position has an entry in chapter 6 under the same labels as the workbook's columns. A position is compared only when its number, its tax points and every label were read exactly
once and in order. Anything else gives the line «Excel-Datei und PDF der Position … konnten nicht verglichen werden.», never silence.

## The counts

| Column | Cells that differ |
|---|---:|
| Bezeichnung | 22 |
| Limitationen | 20 |
| Bemerkungen | 14 |
| Anwendungen pro Primärprobe | 11 |
| Kumulierbarkeit | 8 |
| Analysentechnik | 3 |
| Resultat | 2 |
| Probenmaterial | 1 |
| **Together** | **81** |

Five positions differ in two columns. [`results.json`](2026-12-25-list-notices/results.json) names every cell and page with the words that stand in one file only.

## How it was checked

| Check | Result |
|---|---|
| Against a second opinion (`erwartet.json`), made outside this repository with another way of reading the PDF | the same 76 positions and 81 cells, the same pages, no deviation to explain |
| Every place opened as the page opens it | 81 cells with their text, 83 places of the PDF with the mark on exactly the words shown |
| Every printed text of the 1280 positions with one letter changed | 6291 of 6291 give a difference |
| The same texts with a space, a line break, a comma or a capital letter | 4 times 6291 of 6291 give none more and none less |
| The built page at 1440 and 390 px, all 174 questions and the six prepared ones | the notice at exactly the 30, at none of the six; 72 links opened with a mark; no sideways scrolling |
| The 174 answers and both pairs, recorded before the first change and at the end | equal in JSON but for time and ID, and in visible text character by character |
| Ten answers in eight shapes, with «Agent» and «Modell ordnet» as a scripted stand-in | 80 of 80 equal byte for byte |
| The list of the stored runs of 20 December 2026 and all twelve | equal byte for byte |

One position has its places on two pages: 6247.60 differs on page 760 and on page 761, and shows both. At 3349.00 the viewer could not mark two places of one page at once, so each has its own link.

The general change rests on page 4 of both PDFs and page 8 of the commentary. Every request checks the three files against their SHA-256, and what was read of those bytes is kept. The statement is
gone as soon as one of the files is missing or holds other bytes, or a page prints another sentence, or another heading above it than the one the page names. *Corrected later on 25 December 2026: until
then the three files were looked at once per start of the API, so the statement stayed when one was removed or exchanged while it ran (the open P2 of PR #270).*

**Lasting tests** run in CI on recorded pages: `test_list_check.py`, `list-notices.test.tsx` and `list-notices.spec.ts`. **CI cannot see** the originals: whether the recorded pages are what the BAG
prints, the other positions, and the real marks. `scripts/check.py` and `scripts/look.mjs` check that on a machine that has them.

## Independent review

Codex reviewed the diff `2e396729..804a0ab5` of PR #270 once, read-only, with `gpt-6.3-astra` at effort `ultra` (codex-cli 0.180.0). It compared all 1280 positions itself and found the same 76
positions, 81 cells and 30 notices, all tax points equal, also at page breaks and under two labels on one line. It found nothing of this in an answer and no P1. It did not run the test suites. Its two P2:

| Finding | What became of it |
|---|---|
| a PDF that was read once and is gone later still gave «verglichen», with a link that opens nothing | corrected: both files are checked on every request, else the line that says nothing was compared |
| the general change names section 4.2 and chapter 1, but only the sentences were checked | corrected: the page has to print the heading above its sentence |

Six new tests failed before the correction. No count on this page and no answer changed with it. The recheck of the correction stands in the pull request.

*Added on 26 December 2026, from that pull request:* the recheck read the correction alone (`804a0ab5..1bbeaeba`), with the same model and effort. It confirmed the first correction and all counts and
reported no P1. Its one P2: the general change stayed on the page when one of its three PDFs was replaced or removed while the API ran. That was corrected later the same day, as the note above says.

## Limits

- **Wording, not meaning.** The rule finds differences of wording, so most of the 76 are spelling. Nobody has judged which of them matter.
- **The yes/no columns are not compared by the product.** A script outside this repository compared them once and found one difference: at 1674.00 (PDF page 532) the workbook also says «Ja» for
  «Dermatologie und Venerologie».
- **Only the edition of July 2026.** The page compares the later edition of the stored comparison. Another edition with another layout would be «nicht verglichen» until someone looks at it.
- **Which file is right is not decided**, here or on the page.
- **Only the 174 changed positions have a page.** The other 46 positions stand in `results.json` alone. *Later on 25 December 2026: the page shows
  their notice when their number is looked up ([position look-up](2026-12-25-position-lookup.md)); they still have no answer of their own.*
- **A differing sign that stands alone** («≥») is shown in the notice, but the viewer marks words only and gives it no box, as before.

## Repeat

The checked originals and a copy of the stored comparison are needed, and no key. `check.py run` takes about half a minute, each `look.mjs` about one.

```bash
export TARIFHUB_ANALYST_STORE_URL="sqlite:///$PWD/.scratch/comparison.db"
export TARIFHUB_DB_URL="$TARIFHUB_ANALYST_STORE_URL"
N=docs/evidence/2026-12-25-list-notices
scripts/analyst python $N/scripts/check.py run $N/results.json
scripts/analyst python -m pytest tools/commentary_rag/test_list_check.py -q
(cd $N && shasum -a 256 -c SHA256SUMS)
```

With the API and a built console running:

```bash
(cd apps/tarifguard && node ../../$N/scripts/look.mjs "http://127.0.0.1:3000/change-analyst/alle-aenderungen#" ../../.scratch/shots 1440)
(cd apps/tarifguard && node ../../$N/scripts/look.mjs "http://127.0.0.1:3000/change-analyst/alle-aenderungen#" ../../.scratch/shots 390)
```

*Since 28 December 2026* the product page stands at `/change-analyst/alle-aenderungen`, and `/change-analyst` is the main page. `look.mjs` is unchanged: it
writes `/change-analyst` behind the address it is given. With the sign `#` at the end of the address the browser opens the product page and leaves the rest
aside. For a console of a commit before that day the address is `http://127.0.0.1:3000`.

The recordings before and after are made with `ask_all.py`, `unchanged_answers.py` and `page_text.mjs` of the [short answers](2026-12-25-short-answers.md), on the commit before this change and on this one.

*Note of 29 December 2026:* a differing sign that stands alone («≥») is now marked in the viewer. The words found, their order and the sources of the 83 places are the same as above
([the page of the repaired faults](2026-12-29-known-faults-repaired.md)). Since then `scripts/check.py` asks for every sign of a place, not only for its words.
