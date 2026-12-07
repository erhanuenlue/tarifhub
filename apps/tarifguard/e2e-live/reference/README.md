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

The check reads the record only where it is of this check: the pinned PDF as its source, the row
below, these two file names and two different hashes. The two files are opened under these two
names alone, by the check and by its controls: no name is taken from the record. The two files must
also show two different rows. Both are read whole or not at all: a PNG that says beside its pixels
how they are to be shown (a transparent colour, a gamma, a colour profile, further frames), or that
is damaged, is refused, because a viewer would follow what the comparison would not read. So is one
that holds a part PNG does not have that way: a picture of no size, a pixel density that is
misplaced, repeated or miswritten, an end that holds bytes, or bytes after its packed pixels. A
pixel density is accepted only where it is the same in both directions: two that differ name
pixels that are not square, which a viewer would show in other proportions. The
record and the files are protected by the review of this repository, not by the check: it catches a
record that is inconsistent, not one that is wrong throughout.

## What a screenshot says

A screenshot is of one moment. The row is taken as the browser paints it: no animation is stopped
or wound on for the picture, and nothing of the page is hidden but the console's marks, for the
second screenshot. It is read three times, with the marks, without them and with them again. The
page is asked which animations are in effect before the first screenshot and after the last, and
the document is watched for changes from before the first to after the last. Where an animation is
in effect at one of those two moments, where the document changes in between, or where the third
screenshot is not the first, the page was not at rest and nothing is accepted.

What the page shows at another time, no reading says. Between two of the three screenshots the
reading knows only what the document's changes and the next screenshot tell it.

## What the check is for, and its limits

The check is for the console as committed and the installation as provisioned (tarifhub-4700), not
a page written to deceive the test and not events between two screenshots. Erhan Ünlü set this
scope on 2026-12-07 (06:15 UTC), after a review had named three ways around the reading that lie
outside it. They are limits of the check, stated here and not corrected:

1. **A page whose own stylesheet answers to the reading's.** The marks are hidden for the second
   screenshot by a stylesheet the reading appends to the document's root element, with one rule,
   for the marks. A page whose own stylesheet holds a rule keyed on that stylesheet being there
   (`html:has(> style)`, for instance) can show another row for the second screenshot alone, and
   the document records no change but the reading's own. The reading does not look for such a
   rule. The reason: it takes a page written against the test, and such a page would have to pass
   the review of this repository first.
2. **What begins and ends between two screenshots.** The animations are asked for before the first
   screenshot and after the last, not in between. An animation that begins and ends in between,
   changes no node of the document and is in none of the three screenshots is not seen. The same
   holds for anything else that changes what is painted without changing the document (an animated
   image, a canvas), and what a script does after the reading, no reading says. The reason: a
   screenshot is of one moment, and the check reads three of them. It does not film the page.
3. **Changes to the reading's own stylesheet.** A change of the document that adds or removes
   nothing but the reading's stylesheet is taken for the reading's own, wherever in the document
   it happens and however often. A page script that moves that stylesheet (from the root element
   into `head`, say) is therefore not reported, and the stylesheet stays in effect. The reason: only
   a page that handles the test's own node does that, which again is a page written against the
   test.

On the console as committed the reading stands without them: its sources hold no selector on a
`style` element and no `:has()` rule, and no script that moves a foreign stylesheet (searched in
`app/`, `components/`, `lib/` and the Tailwind configuration on 2026-12-07). A change to the
console that adds one is a change to review against this note.

### Limits of the helpers beside the reading

The journey's import step, the mocked API its controls run on and the static check of the analyst
image stand beside the reading. Their last review (2026-12-07) left eight findings open. Erhan
Ünlü had decided before it (08:12 UTC that day) that this round of corrections is the last, and
that whatever is open after its review is stated as a limit and not corrected. Two more limits
are sentences that the round itself narrowed in place of a change of code. None of the ten is in
the reading of the row.

1. **The mocked API's first comparison** (`tests/mock-analyst.mjs`). It names the import of the
   mock's fixture, and the mock's record of imports holds no job of that ID: the mock makes each
   job's ID when its start is accepted. The mocked console therefore shows «aus Import» with a job
   the record does not list. No control reads a comparison's job.
2. **The order of the mocked API's jobs.** It lists them in the order of their starts, the real
   store by creation time and ID. The two orders differ where the clock goes back between two
   starts.
3. **The control of an import beside a page that starts none**
   (`e2e/reported-comparison-control.spec.ts`). It shows that the step refuses. It does not show
   that the refusal comes from the record of imports: a step that asked for the latest import once
   more would refuse with the same words.
4. **The comment above `openAfterTheImport`** (`reported-comparison.ts`). The comparison of the
   returned import is among those the page lists only where the page's own request for its list
   succeeded. That the comparison can be opened is shown by `expectComparisonOf`, not by that
   step.
5. **The comment above `openAtRest`.** Another client's import that starts after the step found
   the installation at rest can be over before the page asks. The page is then told of another
   import at rest, not of a running one. The step refuses both.
6. **The control of a failed answer to the page.** It stages a 502 with the proxy's status and
   title. The other members of the body are not the proxy's.
7. **The image check's sentence on a stage before the last**
   (`tools/commentary_rag/test_analyst_image.py`). Its docstring says that nothing of such a stage
   is in the image, and that what its instructions say is not read. Neither holds as written: a
   RUN of the last stage can mount an earlier stage, as the committed Dockerfile does, and what a
   RUN does is not read; and a here-document in an earlier stage is refused. What the check holds
   to is what the last stage's COPY writes.
8. **The image check's control of a file from another folder.** The file it copies has the same
   bytes as the manifest. It shows that a file from another folder does not count, not that other
   bytes are told apart.
9. **A COPY with a flag** is refused by the image check in the last stage alone (narrowed, and
   asserted by a test).
10. **A link in the checkout** is refused by the image check among the paths it looks up (the
    sources of the last stage's COPY, the lock's module, the pinned manifests), not among the
    other files of a copied folder (narrowed, and asserted by a test).

The first three are a P1 and two P2 of that review. Stating them here does not make them
accepted for a merge: that is Erhan's decision, and the evidence page
(`docs/evidence/2026-12-06-change-analyst-4700-real.md`, «The limits this round leaves stated»)
holds the findings as the reviewer wrote them.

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
| System and processor | macOS, arm, 64 bits, in the browser's own words |
| Viewport | 1280 x 900 CSS pixels, 1 device pixel a CSS pixel |
| Fonts loaded by the page | Inter, JetBrains Mono |
| Page image as displayed | 726 x 1026.765625 CSS pixels, on whole pixels |
| Row | 594 x 22 pixels, from (63, 100) of the page image |

The system and the processor are what the browser says of itself (its user-agent client hints),
asked in a context of its own whose user agent is unset: a page of a test's context names the
system of the project's device descriptor, and the test process may run elsewhere than the browser.
A control asks the check about a browser it launches for that, and holds the answer against what
that browser says to the control itself (its hints, and the user agent the browser reports of
itself), while Node's `os` module is made to name another system.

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
check accepts (page 25 rendered from the pinned PDF) and, one thing changed at a time, pages, marks,
pages that are not at rest and renderers it refuses, each with the number of differing pixels and
where they lie. The controls that compare pixels need the PDF and the references' renderer, the
console's fonts included, and are skipped by name elsewhere. The comparison itself, the reading of
a PNG, forged records (one that names a file elsewhere included), the files against their record
and the curator's approved hashes, the browser build, the browser's own words for its system, a
reading refused for its fonts alone, the console without its fonts and the white placeholder run on
every machine.
