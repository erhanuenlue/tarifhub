# Final presentation

The slides of the final presentation, with everything needed to check and rebuild them. Slides, script and question list are in German.

| File | What it is |
|---|---|
| [`4_Uenlue_Erhan_Praesentation.pdf`](4_Uenlue_Erhan_Praesentation.pdf) | the slides: 15 for the talk of 12:00 minutes, then the appendix A1 to A7 (some of its slides have more than one page) |
| [`folien.html`](folien.html), [`folien.css`](folien.css) | their source: one `<section class="slide">` per page, 1280 x 720 CSS px |
| [`bilder/`](bilder/) | the pictures taken for the slides on 27 December 2026, and `aufnahmen.mjs`, the script that takes them from a running console |
| [`drehbuch.md`](drehbuch.md) | the speaker script: times, spoken text, the click path of the demo, what to do when something fails |
| [`fragenliste.md`](fragenliste.md) | 61 questions for the discussion, each with a short answer and its source |
| [`belege.json`](belege.json) | the ledger: every figure with its slide, source file, line and the exact words there |
| [`check.py`](check.py), [`test_check.py`](test_check.py) | the check of the ledger, the slides, the script and the question list, and its tests |
| [`export.mjs`](export.mjs) | writes the PDF |

## Check and export

Both commands run from the repository root:

```bash
python3 praesentation/check.py
```

```bash
node praesentation/export.mjs
```

The export renews the generated parts of `folien.html`, runs `check.py`, stops if it finds anything, refuses a slide whose content runs over its page, and writes the PDF. It changes only `folien.html` and the PDF.

**What you need.** Python 3.10 or newer (standard library only), poppler (`pdftotext`, `pdftoppm`), and for the export Node.js 22 with Playwright and Chromium from the console's packages:

```bash
(cd apps/tarifguard && npm ci && npx playwright install chromium)
```

The slides use the fonts Avenir Next, Avenir Next Condensed, Charter and Menlo of macOS. Another system replaces them, and the lines then break differently. The PDF holds the fonts it shows.

**What `check.py` refuses:** quoted words that are not at their line; a number on a slide, in the spoken text or in an answer that no entry covers; a code excerpt that is not what the file says; a bar that is not as long as its value; times that do not add up to 12:00; a word the copy tool forbids. When a source file changed but the quoted words still stand at their line, it says so and passes. Its tests:

```bash
uvx pytest -q praesentation/test_check.py
```

| Option | What it does |
|---|---|
| `--reanchor` | looks for the exact words of every entry in its file and writes the new line and SHA-256 where they stand exactly once. It lists every entry it cannot place and never changes the words, a figure or a slide |
| `--final` | stricter: it also fails when a chapter of the architecture documentation or `docs/journey.md` has no file behind its link, or when slide 15 does not agree with the declaration in the root `README.md` |
| `--pages <older PDF>` | renders both PDFs and prints the numbers of the pages whose picture differs |
| `--renew` | renews the generated parts of `folien.html`; the export calls it |

## After a change of the declaration

Slide 15 is generated from the declaration at the top of the root `README.md`. After a change there:

```bash
cp praesentation/4_Uenlue_Erhan_Praesentation.pdf "${TMPDIR:-/tmp}/before.pdf"
python3 praesentation/check.py --reanchor
node praesentation/export.mjs
python3 praesentation/check.py --final
python3 praesentation/check.py --pages "${TMPDIR:-/tmp}/before.pdf"
```

The last command names page 15 only. Look at that page. If `--reanchor` lists an entry, read its source and correct the entry, and the slide with it if the value changed. The German words for a tool stand in `TOOLS` in `check.py`; a tool that has none there appears with its name alone.

The links to the chapters, the link to `docs/journey.md` and the line numbers under the code excerpts are generated in the same step.
