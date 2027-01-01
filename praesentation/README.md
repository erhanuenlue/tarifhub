# Final presentation

The slides of the final presentation, with everything needed to check and rebuild them. Slides, script and question list are in German.

| File | What it is |
|---|---|
| [`4_Uenlue_Erhan_Praesentation.pdf`](4_Uenlue_Erhan_Praesentation.pdf) | the slides: 26 pages: 11 for the talk, then the appendix A1 to A9 on 15 pages, which is not shown; its last page holds the tools and sources. The talk takes 11:45 minutes and keeps 15 seconds in reserve |
| [`folien.html`](folien.html), [`folien.css`](folien.css) | their source: one `<section class="slide">` per page, 1280 x 720 CSS px. The drawings are SVG inside the page: what code does is filled, a language model is dashed and named |
| [`schriften.css`](schriften.css), [`OFL-inter.txt`](OFL-inter.txt), [`OFL-jetbrainsmono.txt`](OFL-jetbrainsmono.txt) | the two fonts and their licences |
| [`bilder/`](bilder/) | `antwort.png` on page A1 and two more steps of the same stored run of the demo question, taken on 29 December 2026, `pruefung.png` again on 30 December, and `aufnahmen.mjs`, the script that takes them from a running console. `original.png` on page A1 is a part of page 6 of the official commentary of 1 July 2026 (SHA-256 `fe1856df9f7d…`), drawn with `pdftocairo -png -transp -singlefile -r 360 -f 6 -l 6 -x 390 -y 3200 -W 2340 -H 430`; the slide marks the sentence |
| [`drehbuch.md`](drehbuch.md) | the speaker script: times, spoken text, the click path of the demo, what to do when something fails |
| [`fragenliste.md`](fragenliste.md) | 71 questions for the discussion, each with a short answer and its source |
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

The export renews the generated parts of `folien.html`, runs `check.py`, stops if it finds anything, refuses a slide whose content runs over its page and a drawing whose text leaves the page or lies on another text, and writes the PDF. It changes only `folien.html` and the PDF.

**What you need.** Python 3.10 or newer (standard library only), poppler (`pdftotext`, `pdftoppm`), and for the export Node.js 22 with Playwright and Chromium from the console's packages:

```bash
(cd apps/tarifguard && npm ci && npx playwright install chromium)
```

**Look and fonts.** Colours, type and wordmark follow the TarifHub brand (`docs/brand/README.md`, only on GitHub) of the inherited base, commit 530f850. The fonts are Inter and JetBrains Mono, both under the SIL Open Font License. `schriften.css` holds them as fixed weights, cut from the variable files in `docs/pitch/fonts/`, so the slides look the same on every system and the PDF embeds them.

**What `check.py` refuses:** quoted words that are not at their line; a number on a slide, in the spoken text or in an answer that no entry covers; a code excerpt that is not what the file says; a bar, a line, a point or a span between two values that does not sit where its values say, or a point that sits in the row of another label; a group of marks whose filled, new or whole count, or whose places, differ from the ledger; the marks and lines of a stored run that are not what the run records (which passage, which statement, what was held back); a picture that is not the one its entry was read from; a number in the foot line, in the description of a drawing or in the instructions of the script that nothing covers; a reference to a slide that does not exist; times that do not add up to 11:45; a word the copy tool forbids. A quoted number counts only as a whole: 521 is not found in 5210. When a source file changed but the quoted words still stand at their line, it says so and passes. Its tests:

```bash
uvx pytest -q praesentation/test_check.py
```

| Option | What it does |
|---|---|
| `--reanchor` | looks for the exact words of every entry in its file and writes the new line and SHA-256 where they stand exactly once. It lists every entry it cannot place and never changes the words, a figure or a slide |
| `--final` | stricter: it also fails when a chapter of the architecture documentation or `docs/journey.md` has no file behind its link or no heading with the anchor the link names, when the last page, A9, does not agree with the declaration in the root `README.md`, or when a place for the amount of the costs is still open |
| `--pages <older PDF>` | renders both PDFs and prints the numbers of the pages whose picture differs |
| `--renew` | renews the generated parts of `folien.html`; the export calls it |

## After a change of the declaration

The last page, A9, is generated from the declaration at the top of the root `README.md`. After a change there:

```bash
cp praesentation/4_Uenlue_Erhan_Praesentation.pdf "${TMPDIR:-/tmp}/before.pdf"
python3 praesentation/check.py --reanchor
node praesentation/export.mjs
python3 praesentation/check.py --final
python3 praesentation/check.py --pages "${TMPDIR:-/tmp}/before.pdf"
```

The last command names the last page only. Look at it. If `--reanchor` lists an entry, read its source and correct the entry, and the slide with it if the value changed. The German words for a tool stand in `TOOLS` in `check.py`; a tool that has none there appears with its name alone.

The links to the chapters, the link to `docs/journey.md`, the line numbers of the code excerpts and the groups of dots in a grid are generated in the same step. A link leads to the section a slide takes its figures from: `data-arc42` takes an anchor behind the number, such as `10#lora-experiment`. The dots of the three rounds are counted from the exports in `docs/evidence/2026-12-26-product-answers/`; the passages and curves of slide 4 are checked against the stored run V02 and the order of passages in `tools/drawings/pipeline.py`.
