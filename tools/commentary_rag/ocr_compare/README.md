# OCR comparison for the Z1 intake (development pages only)

A measured comparison of three ways to read a BAG Analysenliste amendment page: the analyst's
current native path (poppler's `pdftotext -layout` and `-bbox`, with the P14 geometry rule as a
labelled reference), Docling's standard pipeline (RapidOCR with the PP-OCRv6 German recogniser on
onnxruntime, TableFormer, on the CPU) and PaddleOCR-VL-1.6. It decides the parser routing of
ADR-032 (draft: `docs/adr/032-intake-parser-routing.md`). Nothing here is imported by the pilot,
the analyst or a service, and no existing parser changes.

## What it runs

`pages.json` names the development pages (the mandate's OCR acceptance fixtures) with their gold:
the position code and its old and new tax points as printed strings, and where the gold comes from.
The driver refuses any document of the sealed 2027 pre-publication before anything runs, and runs
no page that is not in the file. Every page runs in two labelled conditions:

- `native`: the original PDF page, text layer included;
- `raster200`: an image-only copy at 200 dpi (`pdftoppm`, wrapped into a one-page PDF by
  `raster.py`). This is a control for OCR on a clean render, never a genuine scan.

PaddleOCR-VL reads pixels only, so it runs on the 200 dpi image (the same input for both conditions).

| File | Role |
|---|---|
| `pages.json` | page specs: document, SHA-256, page, gold and its source |
| `ocr_driver.py` | runs every tool on every page and condition, each parser in its own environment under `/usr/bin/time`; writes the comparison JSON |
| `run_docling.py`, `run_paddle_vl.py` | adapters, run inside their own scratch environments |
| `ocr_normalize.py` | reduces each tool's output to lines, table rows, struck strings and boxes |
| `ocr_scoring.py` | scores a normalised output against the gold (pure, standard library only) |
| `raster.py` | wraps a page image into an image-only PDF |
| `test_ocr_*.py` | offline tests of the scorer, the normalisers and the driver's spec checks |

## Metrics (per page, condition and tool)

- **Code found**: the gold code among the position codes (`NNNN.NN`) the tool returned.
- **TP exact**: the old and the new value each found as the exact printed string ("9.0" is not "9",
  "21,6" is not "21.6").
- **Same row**: code and both values in one table row (`table`, only where the tool returns table
  structure) or one text line (`line`).
- **Strike detected**: the output marks the old value as struck through or deleted (Docling's
  strikethrough formatting, `~~x~~`, `<s>`, `<del>`, `<strike>`) and not the new one. Reading order
  is never detection: two values in old-then-new order without a mark score `order-only`.
- **CER on gold tokens**: for the code and each value, the smallest edit distance to any substring
  of everything the tool returned, over the token's length; mean of the three (the definition is
  also written into the comparison JSON). There is no gold transcription of whole lines, so no line
  CER is reported.
- **Citation box**: the smallest box the tool returns around the code, its level (`word`, `cell`,
  `block`, `table`) and whether it overlaps the code's box in the native text layer.
- **Needs review**: any of code missing, value missing, values outside the code's row, strike not
  marked, no citation box or a box off the code. Nothing is filled from the workbook.
- **Resources**: wall time and peak resident memory of the parser process (`/usr/bin/time -l`),
  the adapter's own split into import, model load, first conversion (cold) and a second conversion
  of the same page in the same process (warm), and the install footprint of each environment.

## How to run it (from the repository root)

The parsers are not dependencies of this repository; each gets its own scratch environment:

```bash
uv venv $TMPDIR/ocr-docling-venv --python 3.12
uv pip install --python $TMPDIR/ocr-docling-venv/bin/python \
    docling==2.156.0 rapidocr==3.10.0 onnxruntime==1.23.2
$TMPDIR/ocr-docling-venv/bin/docling-tools models download layout tableformer rapidocr \
    --rapidocr-backend-lang onnxruntime:german --rapidocr-model-size small \
    -o $TMPDIR/ocr-docling-artifacts
uv venv $TMPDIR/ocr-paddle-venv --python 3.12
uv pip install --python $TMPDIR/ocr-paddle-venv/bin/python \
    'paddleocr[doc-parser]==3.7.0' paddlepaddle==3.3.1
```

Then, with `--root` naming a checkout that holds the git-ignored originals under `data/raw/bag/al`:

```bash
HF_HUB_OFFLINE=1 PADDLE_PDX_CACHE_HOME=$TMPDIR/ocr-paddle-cache \
PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True \
python tools/commentary_rag/ocr_compare/ocr_driver.py --root <checkout> --work <scratch> \
    --out <scratch>/comparison.json --tools baseline,geometry,docling,paddle_vl \
    --docling-python $TMPDIR/ocr-docling-venv/bin/python \
    --docling-artifacts $TMPDIR/ocr-docling-artifacts \
    --paddle-python $TMPDIR/ocr-paddle-venv/bin/python --paddle-backend native \
    --geometry-script <P14 geometrie.py> \
    --geometry-sha256 9e9c665858187850d27ab30080575a876413c55628ac51de4ef945b80219adea
```

The geometry rule is P14's `geometrie.py`, run unchanged from the feasibility folder after its
SHA-256 is checked (it is not copied here: the repository's lint rules would flag it, and changing
it would make it another rule). It compares canonical floats (`format(float(v), "g")`), not printed
strings. PaddleOCR-VL's first run downloads its two models (about 1.9 GiB) from Hugging Face into
`PADDLE_PDX_CACHE_HOME`. Both heavy parsers need a lock on a shared machine: PaddleOCR-VL peaked
near 12 GiB of resident memory.

The tests run in the pilot's suite (`python -m pytest tools/commentary_rag`, see AGENTS.md) and need
none of the parsers.

## Result on 2026-12-02 (Apple M1 Pro, 32 GB, macOS 15.8.3; parsers configured for four threads)

All four pages ran: the two July 2026 pages in one run (16:04 to 16:16 UTC), the November 2023 and
August 2022 pages in a second (16:34 to 16:47 UTC), after their originals were fetched from
bag.admin.ch and pinned in `pages.json`. Gold for the July 2026 pages was checked against the
official workbooks of 1 January and 1 July 2026; for 1734.01 it is the mandate's; for 6203.60 the
values are P14's (workbook diff) and their printed form (2900.0, 2610.0) was read off the page image.

| Page | Condition | Tool | Code | Old, new exact | Same row | Strike marked | CER | Citation box | Process s | Peak GiB | Warm s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 4700.00 (2026-07, p. 25) | native | pdftotext -layout | yes | yes, yes | line | no (order-only) | 0 | none | 0.02 | | |
| 4700.00 (2026-07, p. 25) | native | pdftotext -bbox | yes | yes, yes | line | no (order-only) | 0 | word, on the code | 0.02 | | |
| 4700.00 (2026-07, p. 25) | native | geometry rule (P14) | correct | correct | cell | yes (by geometry) | | | 0.8 | 0.06 | |
| 4700.00 (2026-07, p. 25) | native | Docling | yes | yes, yes | table | no (order-only) | 0 | cell, on the code | 13.2 | 2.47 | 2.8 |
| 4700.00 (2026-07, p. 25) | raster200 | pdftotext | no | no | | | 1 | none | 0.01 | | |
| 4700.00 (2026-07, p. 25) | raster200 | geometry rule (P14) | fails (no text layer) | | | | | | 0.1 | 0.05 | |
| 4700.00 (2026-07, p. 25) | raster200 | Docling (49 OCR cells) | yes | yes, yes | table | no (order-only) | 0 | cell, on the code | 13.8 | 2.63 | 4.1 |
| 4700.00 (2026-07, p. 25) | raster200 | PaddleOCR-VL-1.6 | yes | yes, yes | table | no (order-only) | 0 | table (whole page form) | 393.6 | 11.97 | 184.0 |
| 1368.00 (2026-07, p. 11) | native | pdftotext -layout | yes | yes, yes | line | no (order-only) | 0 | none | 0.02 | | |
| 1368.00 (2026-07, p. 11) | native | pdftotext -bbox | yes | yes, yes | line | no (order-only) | 0 | word, on the code | 0.02 | | |
| 1368.00 (2026-07, p. 11) | native | geometry rule (P14) | correct | correct | cell | yes (by geometry) | | | 0.7 | 0.06 | |
| 1368.00 (2026-07, p. 11) | native | Docling | yes | yes, yes | table | no (order-only) | 0 | cell, on the code | 15.6 | 2.65 | 3.8 |
| 1368.00 (2026-07, p. 11) | raster200 | pdftotext | no | no | | | 1 | none | 0.01 | | |
| 1368.00 (2026-07, p. 11) | raster200 | geometry rule (P14) | fails (no text layer) | | | | | | 0.1 | 0.05 | |
| 1368.00 (2026-07, p. 11) | raster200 | Docling (51 OCR cells) | yes | yes, yes | table | no (order-only) | 0 | cell, on the code | 14.3 | 2.90 | 4.5 |
| 1368.00 (2026-07, p. 11) | raster200 | PaddleOCR-VL-1.6 | yes | yes, yes | table | no (order-only) | 0 | table (header and row) | 227.1 | 9.19 | 101.5 |
| 1734.01 (2023-11, p. 2) | native | pdftotext -layout | yes | yes, yes | line | no (order-only) | 0 | none | 0.02 | | |
| 1734.01 (2023-11, p. 2) | native | pdftotext -bbox | yes | yes, yes | line | no (order-only) | 0 | word, on the code | 0.02 | | |
| 1734.01 (2023-11, p. 2) | native | geometry rule (P14) | fails: no cell found | | | | | | 0.4 | 0.06 | |
| 1734.01 (2023-11, p. 2) | native | Docling | yes | yes, yes | table | no (order-only) | 0 | cell, on the code | 15.9 | 2.32 | 4.1 |
| 1734.01 (2023-11, p. 2) | raster200 | pdftotext | no | no | | | 1 | none | 0.01 | | |
| 1734.01 (2023-11, p. 2) | raster200 | geometry rule (P14) | fails (no text layer) | | | | | | 0.1 | 0.06 | |
| 1734.01 (2023-11, p. 2) | raster200 | Docling (64 OCR cells) | yes | yes, yes | table | no (order-only) | 0 | cell, on the code | 15.2 | 2.93 | 5.0 |
| 1734.01 (2023-11, p. 2) | raster200 | PaddleOCR-VL-1.6 | yes | yes, yes | table | no (order-only) | 0 | table | 356.7 | 10.55 | 166.8 |
| 6203.60 (2022-08, p. 57) | native | pdftotext -layout | yes | no, no (glued: "2900.0261", "0.0") | no | no | 0.11 | none | 0.02 | | |
| 6203.60 (2022-08, p. 57) | native | pdftotext -bbox | yes | no, no (glued) | no | no | 0.11 | word, on the code | 0.02 | | |
| 6203.60 (2022-08, p. 57) | native | geometry rule (P14) | correct | correct | cell | yes (by geometry) | | | 0.3 | 0.05 | |
| 6203.60 (2022-08, p. 57) | native | Docling | yes | no, no (cell "2900.0261 0.0") | no | no | 0.06 | cell, on the code | 15.1 | 3.06 | 4.0 |
| 6203.60 (2022-08, p. 57) | raster200 | pdftotext | no | no | | | 1 | none | 0.02 | | |
| 6203.60 (2022-08, p. 57) | raster200 | geometry rule (P14) | fails (no text layer) | | | | | | 0.1 | 0.05 | |
| 6203.60 (2022-08, p. 57) | raster200 | Docling (61 OCR cells) | yes | no, no (cell "2900.0261 0.0") | no | no | 0.06 | cell, on the code | 14.9 | 3.15 | 4.8 |
| 6203.60 (2022-08, p. 57) | raster200 | PaddleOCR-VL-1.6 | yes | no, no (cell "2900.0261", "0.0") | no | no | 0.11 | table | 353.8 | 9.40 | 170.5 |

"Process s" is the whole parser process (start, imports, model load, two conversions); "Warm s" is
the second conversion of the page in the same process. The machine was shared and under memory
pressure during the runs (at times under 100 MB free): PaddleOCR-VL used about one core (100 to
120 % CPU) despite its four-thread setting, Docling about three (280 %), so the time ratios below
were measured under that contention. On native pages Docling kept no text cell from OCR (all its
cells came from the text layer), although its OCR stage still took about 1.9 s per page, which this
comparison does not explain; on the raster controls all its cells came from OCR. The RapidOCR model
files in the offline set are `PP-OCRv6_det_small.onnx`, `PP-OCRv6_rec_small.onnx` and
`ch_ppocr_mobile_v2.0_cls_mobile.onnx`. On the first run with cold disk caches Docling needed 26.0 s
for its process (13.2 s to load its models, 2.39 GiB peak); PaddleOCR-VL's first run, its model
download included, took 458.2 s (12.06 GiB peak).

The CER on gold tokens is lenient by design: it finds "2900.0" inside the glued "2900.0261", so on
page 57 it shows that the characters were read while the exact-string and row checks show that the
values were not separated. Those two checks, the strike and the box level are what tell the tools
apart here.

Install footprint (du, binary units): poppler 26.02.0 32 MiB (its own folder, shared libraries not
counted); pdfplumber 0.11.11 environment 42 MiB; Docling environment 1.2 GiB plus models 699 MiB
(layout 164 MiB, layout ONNX 163 MiB, TableFormer 342 MiB, RapidOCR PP-OCRv6 30 MiB); PaddleOCR-VL
environment 1.0 GiB plus models 1.9 GiB (recogniser 1.8 GiB, PP-DocLayoutV3 126 MiB).

What it shows, within its limits:

- On the native pages the text layer gives code and both values exactly on three pages and glues
  them on the fourth (page 57 of August 2022, where the new value wraps inside the cell). The
  geometry rule separates the struck old value from the new one on three pages, page 57 included,
  and finds no cell on the fourth (1734.01 of November 2023). Their failures fall on different pages,
  so together they cover all four, and the official workbook decides which reading to keep.
- Docling reads the same text layer and adds table rows and cell boxes; it marks no strike and glues
  page 57 the same way.
- On the raster controls Docling and PaddleOCR-VL read code and both values exactly on the same three
  pages, both glue page 57 and neither marks a strike. PaddleOCR-VL recovered nothing Docling missed,
  at 22 to 45 times Docling's warm time per page (101.5 to 184.0 s against 4.1 to 5.0 s) and 3.0 to
  4.6 times its peak memory, and it cites table boxes only where Docling cites cells.
- Genuine scans: a check of the two fetched documents by font, image and character counts only (no
  text shown) found none. All 4 pages of the November 2023 amendment and the 139 checked pages of the
  August 2022 amendment (88, 89, 92 and 93 left out: test family) carry fonts and a text layer (at
  least 546 and 488 non-space characters) and no embedded image. Material before 2021 is unchecked.

## Limits

- Four pages, one run each; no variance estimate. The raster controls are clean renders of digital
  pages, easier than scans, and no genuine scan was available.
- The geometry rule's verdict is its own (canonical floats, `format(float(v), "g")`); on these pages
  that is equivalent to an exact string match except that it accepts "2900" for "2900.0".
- The CER on gold tokens searches the whole page output and ignores token boundaries (see above).
- Timings depend on the machine's load: it was shared with other work and short of memory during
  the runs.
- The routing predicate of ADR-032 (a page whose text layer yields no characters is a raster page)
  is not tested here: a scan carrying an OCR text layer, or a mixed page, would take the native route.
- Not measured here: a Linux ARM64 container run of the default path, and PaddleOCR-VL's
  `mlx-vlm-server` route (documented in paddleocr 3.7.0; not needed because the native route ran).
