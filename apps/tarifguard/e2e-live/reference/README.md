# Reference screenshots: the row of 4700.00 on page 25

Two screenshots of the row of 4700.00 «Auftragstaxe» on page 25 of the BAG's amendment of 1 July
2026, as the Change Analyst's source drawer displays it: the tax points 21.6 (struck through) and
16.6, the designation and «CHIGM».

| File | Shows | SHA-256 |
|---|---|---|
| `page-25-row-4700-marks-shown.png` | the row with the console's three marks, as a person sees it | `ac22e69e9aab2c0874c2d0c1a2814cd48b86eda9044c521c768a6b1e0b92521d` |
| `page-25-row-4700-marks-hidden.png` | the same row with the marks hidden | `17e9644286add6d1bfff896e00865c1f43d25a7b54ce9fd4b4b4ca88e61bc8e1` |
| `page-25-row-4700.json` | their record: the source, both hashes, the renderer, the displayed size, the row | |

The live 4700.00 journey (`../change-analyst-4700.live.spec.ts`, helper `../original-page.ts`)
accepts the displayed row only when both of its screenshots equal these files in every channel of
every pixel. Nothing is scored and nothing is tolerated.

## Source

| | |
|---|---|
| Document | `Anhang 3 KLV AL Änderungen_01.07.2026.pdf` (210 pages, A4), public, BAG |
| Source URL | <https://www.bag.admin.ch/dam/de/sd-web/FZbkfHKvmCuc/Anhang%203%20KLV%20AL%20%C3%84nderungen_01.07.2026.pdf> |
| SHA-256 of the PDF | `ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441` (the pin of `data/manifests/bag-al.json`) |

The PDF is not committed. Only these two crops of one row are, as test fixtures.

## The renderer

A screenshot equals a reference only where the same renderer drew it. The record names the one the
references were made with, and the check compares no pixel on any other: it fails with a message
that says so.

| | |
|---|---|
| Browser | Chromium 149.0.7827.55 (the build Playwright 1.61.1 pins) |
| Viewport | 1280 x 900 CSS pixels, 1 device pixel a CSS pixel |
| Machine | darwin, arm64 |
| Fonts loaded by the page | Inter, JetBrains Mono |
| Page image as displayed | 726 x 1026.765625 CSS pixels, on whole pixels |
| Row | 594 x 22 pixels, from (63, 100) of the page image |

The live journey therefore passes on such a machine alone and is refused everywhere else. It is run
by hand and is not part of CI. The record does not tell a headless browser from a headed one: the
references were made headless, as Playwright runs by default, and a headed run was not tried. It
would be judged by its pixels like any other.

## How the references are made

Making them is a curator's step. A run with `ANALYST_E2E_CANDIDATES` writes the row as it is
displayed to a folder of candidates and then fails by design, because it has compared nothing:

```bash
ANALYST_E2E_URL=http://127.0.0.1:3301 ANALYST_E2E_CANDIDATES=/tmp/candidates \
  npx playwright test -c playwright.analyst.config.ts e2e-live/change-analyst-4700.live.spec.ts
```

The curator compares the two candidates with page 25 of the pinned PDF and approves them. Only then
are they moved here and committed. A candidate is never written over a file: the old references are
removed by a person first.

Erhan Ünlü approved both as curator on 2026-12-06, each compared with page 25 of the pinned PDF: the
row without the marks at 21:40 UTC, and the row with the marks at 22:15 UTC, after the marks' frames
had become square (see below; the first screenshot with the marks, approved at 21:40 UTC with
rounded frames, was replaced by it).

## When they must be remade

- A new browser build. `e2e/original-page-control.spec.ts` holds a control that runs in CI and fails
  when the installed Chromium is not the one of the record: a Playwright update needs new references
  on the same day.
- A change to what the drawer draws on the row or to how wide it displays the page: the marks'
  colours or frames, the drawer's layout, the console's fonts.
- Another machine, viewport or device pixel ratio for the run.

## What the console has to keep

Everything the console draws on the row has straight edges. A browser smooths a curve differently
when it repaints a part of a page than when it paints the page first: with frames rounded by 2
pixels around the marks, two pixels of one corner changed after 31 of 32 repaints (2026-12-06). With
square frames the row was the reference after all 32. The journey and the controls repeat those 32
repaints (`expectSameAfterRepaints`), so a curve on the row fails them.

## Controls

`e2e/original-page-control.spec.ts`, on the console with the mocked Analyst API: the one page the
check accepts (page 25 rendered from the pinned PDF) and, one thing changed at a time, pages, marks
and renderers it refuses, each with the number of differing pixels and where they lie. The controls
that compare pixels need the PDF and the references' renderer and are skipped by name elsewhere.
The comparison itself, the files against their record, the browser build and the white placeholder
run on every machine.
