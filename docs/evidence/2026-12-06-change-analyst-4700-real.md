# Change Analyst, 4700.00 on a real installation: 16.6 read on the authentic page 25

Record of 2026-12-06 (Erhan's ticket of the same day): the journey of position 4700.00 «Auftragstaxe» on a
freshly provisioned standalone installation with the real Analyst API, the real BAG originals and the local
model. No mock API and no replay took part in the live run. The replay of 6 December had only proved the
navigation on mocks: its «page 25» was the mocked API's white 1 x 1 placeholder. Since 5 December the real
journey had been blocked, because the two 2026 commentaries had no intake record and the holdout lock
therefore locked every edition that lists them.

**What this shows and what it does not.** It shows that the installation provisions again after the
admission of the two commentaries, that one click imports the edition of 1 July 2026, that 4700.00 shows the
official step 21.6 → 16.6 TP from the frozen records, that the page the console displays as page 25 of the
official amendment is the authentic page with 16.6 readable in the row of 4700.00 (a tolerance-based
comparison with a crop of the hash-verified PDF), and that the drawer's link returns the pinned bytes. It
does not judge the local model's reading of the commentary (no reason status is an accuracy measurement), it
covers one position, one page, one browser (Chromium, viewport 1280 x 900), and the live test is not part of
CI: CI runs the control that needs no original. The visual check compares pictures within tolerances and
reads no characters; it is calibrated against the alterations listed below and against no others.

**Status of the independent review.** The review failed the revision of the first green run (`6603287`): the
checks passed pages they should refuse, among them one that reads 166. One fix (`0139103`) addressed its
fourteen findings, so that each case the review demonstrated is refused, and the journey passes on it. The
targeted recheck of that fix then found seven more defects in the checks (1 P1, 6 P2), five of the repairs
being incomplete themselves, and stated no verdict. They were not fixed in that step, because the ticket
allowed one fix. None of them says that the page the real installation displayed is wrong; they say what
the checks would still let through or wrongly refuse.

**The second correction and its recheck (later on 2026-12-06).** On Erhan's decision a second correction
(`27be2c3`) answered the seven findings: each was first reproduced as a control or a test that fails on
`0139103` and passes now, and the journey passes on it against the real installation. Its one targeted recheck
again stated no verdict and reported fifteen further findings (6 P1, 8 P2, 1 P3). All six P1 say that the
visual check still passes pages on which a reader could not read «16.6», four of them inside limits the
check's own note states. Nothing was corrected after it, because the decision allows no further round: the
independent review is outstanding and the findings block a merge. See
[The second correction](#the-second-correction-findings-a-to-g) and [Open](#open).

## Revision

| | |
|---|---|
| Base | `6e973c88eed3bfd491ec862b83a87e91db30f20c`, the head of draft PR #87 (`feat/change-analyst`) |
| Branch | `t4700-real-journey`, local only |
| Commits on the base | `7150e26` (test: the live journey, the visual check, the reference crop, the controls), `5dbf32f` (build: the image runs the lock at build time), `39b908a` (feat: the admission of the two commentaries), `6603287` (fix: the viewer frames a marked word instead of covering it), `0139103` (fix: the checks refuse what the independent review showed them passing, and the OCR diagnostic counts one commentary PDF once) |
| Tested revision | `013910372db1c665b30fba358c8e7b45e01ddc66` (`0139103`, the fifth commit) |
| Tag | `change-analyst-4700-real-2026-12-06` (local, annotated), on the tested revision |
| Second correction | `27be2c3c3197e77c9cd0e29ccd813c10af094246` (`27be2c3`), one commit on `9097d8c` (this page as first written) |
| Tag of the second correction | `change-analyst-4700-second-fix-2026-12-06-not-reviewed` (local, annotated), on `27be2c3`: the name and the message say that the revision is not reviewed |

These are local branch commits, named because the ticket asks for the tested revision. Nothing was pushed and
PR #87 is unchanged. When the work lands on `main`, this page cites the squash commit instead (AGENTS.md).
The tag names the tested code; this page, its pictures and the two links to it (ADR-030, arc42 chapter 7)
are committed after it.

## The admission

One `commentary_sources` manifest, `data/manifests/bag-al-commentaries-2026.json` (SHA-256
`5256f148423f9a7761d24bcd1c4d2251daf14c7318b6de920f9dfc60f6ec4342`), pinned as the third entry of
`holdout.DOCUMENTS`. Erhan approved both records as curator on 2026-12-06, in the session, after the title,
the effective date, the recomputed SHA-256 and the BAG URL of each had been shown to him.

| Effective date | Title | SHA-256 of the BAG's file (recomputed on the local file) | Source URL |
|---|---|---|---|
| 2026-01-01 | «Kommentar zu den Änderungen des Anhangs 3 KLV vom 2. Dezember 2025 per 1. Januar 2026 (AS 2025 851 vom 19. Dezember 2025)» | `0d335bd46adec0254a91e260cebe976f86fd0cfb54bb97ea8ecf98cadfd7e4fc` | <https://www.bag.admin.ch/dam/de/sd-web/0qHwQnPwQLSf/Kommentar%20zu%20den%20%C3%84nderungen%20des%20Anh.%203%20KLV%20per%2001.01.26.pdf> |
| 2026-07-01 | «Kommentar zu den Änderungen des Anhangs 3 KLV vom 9. Juni 2026 per 1. Juli 2026 (AS 2026 336 vom 24. Juni 2026)» | `fe1856df9f7d0023aac52e13dc61a0055a7105b4810f18cc8822366625af5105` | <https://www.bag.admin.ch/dam/de/sd-web/4UyRNXXha5kI/Kommentar%20zu%20den%20%C3%84nderungen%20des%20Anh.%203%20KLV%20per%2001.07.26_final.pdf> |

Each title names exactly its one effective date under the lock's own title rules. Title, date and URL are
those `bag-al.json` has listed since it was made; no text of either PDF was read to make a record. The
boundary was confirmed from the rules of `tools/commentary_rag/split/README.md` alone: rule 2 makes the 2026
commentary families `excluded`, the test role covers 2022 to 2025, and the sealed slot starts on 2027-01-01.
The split, its freeze record, the other manifests and every other source are unchanged; `holdout.py` has no
`ATTESTING` at this revision and gained none.

The lock on the tested revision: 1 January 2026 not locked, 1 July 2026 not locked; `bag-al.json` imports
both editions, `bag-al-start.json` the January edition; three pinned manifests; the sealed slot still starts
on 2027-01-01. Before the admission a dry run with the unpinned draft record had changed no other locked date
and no protected document. The two guards that expected both editions locked now expect them admitted
(`test_holdout.py`, `test_holdout_intake.py`).

**Packaging.** The Dockerfile copies each manifest by name and its build context admits each by name, so the
new manifest would not have reached the image. The admission adds both lines. The image build now runs
`holdout.lock()` once and stops when a pinned manifest is missing or is not the pinned bytes (shown on a
Dockerfile without the COPY line: `holdout.HoldoutError: pinned manifest bag-al-commentaries-2026.json:
FileNotFoundError`), and `tools/commentary_rag/test_analyst_image.py` checks the Dockerfile and the build
context against the pins without building, so the pilot suite in CI covers it. Since `0139103` that check
follows each COPY to its path in the image and applies the rules of the build context in order: before, a
manifest copied to another folder than the lock reads, or excluded again by a later rule, was reported as
present (the review, below). The image of this run holds the manifest with the pinned SHA-256. Of its 39
pilot modules 38 are byte for byte those of the tested revision; the one that differs is `liteparse_ocr.py`,
the OCR diagnostic `0139103` changed after the image was built. Nothing in the image, the Dockerfile or the
Compose file imports or runs that module (checked by search), and the image was not rebuilt.

## The installation

A second standalone installation beside the first one (`tarifhub-change-analyst` on 127.0.0.1:3300, which
was not stopped, rebuilt or retagged; its containers stayed up and its images `tarifhub-analyst:local` and
`tarifhub-console:local` kept their IDs).

| | |
|---|---|
| Machine | MacBook Pro M1 Pro, Docker Desktop (Linux ARM64 VM, 10 CPUs, 15.6 GiB), Docker 29.9.3, Compose 5.7.0 |
| Compose project | `tarifhub-4700`, **fresh volumes** and its own networks (all prefixed `tarifhub-4700_`) |
| Ports | console 127.0.0.1:3301, Phoenix 127.0.0.1:6007 |
| Images | `tarifhub-analyst:t4700` (`3b3e4775b5bb`, built from `39b908a`; of the later commits only `0139103` changes a file it holds, the unused `liteparse_ocr.py`, see Packaging) and `tarifhub-console:t4700` (`c51e2179d814` from `39b908a` for the import and the first run, `30de93d774e0` from `6603287` since; `0139103` changes only tests under `apps/tarifguard`) |
| Model | `qwen3:4b-instruct-2507-q4_K_M` (blob pinned) in Ollama, CPU only, 8192 tokens of context; provider `local` |
| Paid calls | none: the stack receives no API key and no environment name with KEY, TOKEN or SECRET |

```bash
ANALYST_CONSOLE_PORT=3301 ANALYST_PHOENIX_PORT=6007 docker compose -p tarifhub-4700 \
  -f deploy/docker-compose.analyst.yml -f compose.t4700.override.yml up --build -d
```

The override file (kept outside the repository, it only names the image tags):

```yaml
services:
  analyst-provision:
    image: tarifhub-analyst:t4700
  analyst-api:
    image: tarifhub-analyst:t4700
  analyst-console:
    image: tarifhub-console:t4700
```

The stack was up in 112 s (2026-12-06 17:07:42 to 17:09:34 UTC). Provisioning downloaded the 8 originals the
manifest pins (7 documents of the two editions and 1 supporting document), each checked against its SHA-256,
and the 9 e5 files in 44.0 s and exited with 0. The API's health then stated the SHA-256
of the committed `bag-al.json` (`7d483197eee97a18c9a6889cd07d254ed1a7ae6674efcf83d78b36b6f14ddfba`) and both
editions; the page showed «1. Januar 2026: importiert · 1279 Positionen» and «1. Juli 2026: freigegeben, nicht
importiert».

## The import (job `imp-20261206T171035Z-f9001054`)

Started by the live test with the button «Fassung 1. Juli 2026 importieren» at 17:10:35 UTC; 1005 s from the
click to «erledigt» (finished 17:27:19 UTC). Before the run Erhan was told to expect 0 paid calls, about 10
calls of the local model and about 22 minutes (the recorded import of 2 December), and gave his go. Measured:
0 paid calls, 10 local calls, 16.7 minutes.

| Step | Seconds | What it did |
|---|---|---|
| Tarife importieren | 1.4 | the normal manifest import in a child process: 1280 records of July 2026 frozen, 0 flagged, 0 parse failures |
| Fassungen vergleichen | 1.8 | 174 affected positions: 12 values changed, 1 added, 0 removed, 161 text only |
| Suchindex aktualisieren | 20.4 | revision 1: 2 documents, 40 passages, 39 embeddings |
| Briefs erstellen | 10.3 | the deterministic brief of all 174 positions |
| Kommentar abschnittsweise lesen | 959.6 | 10 of 10 sections, 10 model calls, 0 from the store, 23,476 tokens |
| Begründungen zuordnen und speichern | 0.3 | 174 briefs stored |

The job's own report: tariff records 1279 → 2559; index 0 → 2 documents, 40 passages, 39 embeddings, 1
revision; store 0 → 10 section readings, 10 model calls, 1 comparison (key `ba88b315d10f…`), 174 briefs.

![The import finished on the real installation](../img/change-analyst-4700/02-import-fertig.png)

## The journey

The live test (`apps/tarifguard/e2e-live/change-analyst-4700.live.spec.ts`) ran six times against
127.0.0.1:3301. Expected values are the BAG's own, none is taken from the code under test. Only the first
run imported; the others read the stored import of the same job, with no further model call.

| Run (UTC) | Revision | Result |
|---|---|---|
| 17:10:33 to 17:27:24 | `39b908a` | 2 passed (16.8 min, with the import). Its check of the mark was still the lenient first version (below). |
| about 17:31, the tightened check on the same console | working tree before `6603287` | journey **failed** as intended: «the console's mark hides «16.6» on the page», 0.62 (0.75 was asked then, 0.85 since); the 6107.35 control passed |
| 17:36:02 to 17:36:07 | `6603287`, console rebuilt | 2 passed (4.5 s). This is the revision the independent review then failed: the checks passed pages they should refuse (below). |
| 18:05:59 to 18:06:04 | working tree before `0139103` | journey passed with the checks the review asked for; the 6107.35 control was **skipped wrongly**: the new question to the API read the comparison's rows by `position`, and the field is `code`. A mistake in the fix, corrected before the commit; the test now also requires 4700.00 in the same list, so a list read wrongly fails instead of skipping. |
| 18:06:45 to 18:06:50 | the same, corrected | 2 passed (4.8 s) |
| 18:11:20 to 18:11:24 | `0139103` | **2 passed** (4.0 s), the final run |

```text
Running 2 tests using 1 worker

  ✓  1 [chromium] › e2e-live/change-analyst-4700.live.spec.ts:81:5 › 4700.00 on a real installation: July 2026 imported, 21.6 → 16.6 TP, 16.6 readable on the authentic page 25, the original's hash (2.9s)
  ✓  2 [chromium] › e2e-live/change-analyst-4700.live.spec.ts:179:5 › control: 6107.35, where the import shows it, stays «zu prüfen» with the sentence of section 4.1 (567ms)

  2 passed (4.0s)
```

| Acceptance check | Expected, and where it comes from | Observed in the final run | Result |
|---|---|---|---|
| A real installation | the API states the SHA-256 of the committed `bag-al.json` (the mock states none) | `7d483197…f14ddfba` | pass |
| July 2026 imported | one click, status «erledigt» or «teilweise», a job of the edition 2026-07-01; the comparison on screen is the one that job reports | `imp-20261206T171035Z-f9001054`, «erledigt», «importiert · 1280 Positionen»; comparison `ba88b315d10f…` on screen and in the job's report | pass |
| The change is visible | 4700.00 «Auftragstaxe», «Taxpunkte: 21.6 → 16.6 TP» in the frozen-value style (read by hand from the originals on 2026-12-01, probe P02) | as expected | pass |
| The page | «Amtliche Änderung 1. Juli 2026, S. 25» opens «Seite 25 von 210», three marks, no «nicht gefunden» note | as expected | pass |
| 16.6 readable on the authentic page | the visual check against the reference crop (next section) | every threshold met | pass, after two fixes: the console's mark (`6603287`), then the check itself (`0139103`) |
| The original's hash | `ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441`, read by the test from the entry of the July amendment in `data/manifests/bag-al.json` | the same, in the link and in the bytes served | pass |
| Negative controls | the visual check must fail on the white 1 x 1 page image (also while the hash passes), on page 25 without the decimal point of «16.6», under an opaque mark, and with marks that are not painted | each fails as intended, for its own reason (controls, below) | pass |
| 6107.35 stays «zu prüfen» | Erhan's control: the sentence of section 4.1, the reference corrected from «SR 11.11» to «SR 811.11» | as expected (control, below) | pass |

![4700.00 «Auftragstaxe» with the official step and its sources](../img/change-analyst-4700/03-auftragstaxe.png)

Page 25 of 210 as the drawer of the real installation shows it, header «Ausgabe vom 1. Juli 2026», the row
of 4700.00 marked:

![Page 25 of the official amendment on the real installation](../img/change-analyst-4700/04-seite-25.png)

The band the test compares, as displayed, with the console's marks hidden (606 x 92 pixels):

![The top band of page 25 as displayed](../img/change-analyst-4700/05-seite-25-zeile.png)

## The visual check: thresholds and measured scores

The test screenshots the top band of the displayed page and compares five regions with a trusted reference:
a crop of page 25 rendered at 220 dpi from the amendment PDF whose SHA-256 was recomputed before rendering
(`ea19b151…8441`). The crop, its metadata and the commands that made it are committed in
`apps/tarifguard/e2e-live/reference/` (crop SHA-256 `11646016…8d1163`). Each region of the reference is scaled
to the displayed size and the best Pearson correlation within 3 pixels, in quarter pixels, is taken.

Since `0139103` three more things are asked, each because the independent review showed a page that passed
without it. The decimal point of «16.6» is asked for by itself: its strip, placed where the word was found
and compared pixel for pixel without a search of its own, because a word's picture hardly changes when its
point goes (166 still fits «16.6» at 0.93). The words the journey reads in the row are read once more with
the console's marks shown, each in its word box as pdftotext gives it. And the mark over the value must be
painted: the mean difference between the marks shown and hidden, over the box of «16.6» and the 2 pixels
around it where the frame lies.

| What is asked | Threshold | Measured on the real installation (final run, `0139103`) |
|---|---|---|
| Row «4700.00 21.6 16.6 Auftragstaxe CHIGM», with its rules | match ≥ 0.75 | 0.849 |
| «16.6» | match ≥ 0.85 | 0.968 |
| The decimal point of «16.6», by itself | match ≥ 0.8 | 0.984 |
| «4700.00» | match ≥ 0.85 | 0.962 |
| «Auftragstaxe» | match ≥ 0.85 | 0.956 |
| Header «Ausgabe vom 1. Juli 2026» | match ≥ 0.85 | 0.965 |
| Not blank: contrast of each region | more than half the reference's | row 65.7 of 44.1, «16.6» 40.6 of 41.1, «4700.00» 52.4 of 56.6, «Auftragstaxe» 56.2 of 59.5, header 59.2 of 63.8 |
| Size | at least 1 displayed pixel per PDF point | 1.22 (image served: 910 x 1287 pixels, 110 dpi) |
| Proportions | within 1 % of the page's | 0.003 % off |
| Nothing above the image at the value | the image is the topmost element there | yes |
| The console marks the value | nearest mark within 2 points of the box of «16.6» | 0.02 points |
| «16.6» as a person sees it, marks shown, in its word box | match ≥ 0.85 and more than half the reference's contrast | 0.930, contrast 35.3 of 45.5 |
| «4700.00», marks shown | the same | 0.953, contrast 43.4 of 63.0 |
| «Auftragstaxe», marks shown (it carries no mark) | the same | 0.957, contrast 58.2 of 62.3 |
| The mark over the value is painted | marks shown against hidden differ by ≥ 2 grey levels on average | 31.6 |

The five region scores are the same in every live run and equal the calibration row «page 25 at 110 dpi»:
the API renders the page with poppler at 110 dpi, and the image's poppler (25.03.0) renders it to the same
bytes as the 26.02.0 used for the calibration. The scores of `0139103` on the real installation equal that
row in the new columns too.

**Calibration** (measured on 2026-12-06 on the mocked console, with page images rendered from the pinned PDF
and served in place of the API's; Chromium of Playwright 1.61.1, viewport 1280 x 900):

| Page image served | Row | «16.6» | Its decimal point | «4700.00» | «Auftragstaxe» | Header | Verdict |
|---|---|---|---|---|---|---|---|
| Page 25 at 110 dpi (what the API renders) | 0.849 | 0.968 | 0.984 | 0.962 | 0.956 | 0.965 | passes |
| Page 25 at 220 dpi | 0.975 | 0.985 | 0.930 | 0.973 | 0.967 | 0.977 | passes |
| Page 25 at 150 dpi | 0.832 | 0.989 | 0.945 | 0.980 | 0.980 | 0.970 | passes |
| Page 25 at 90 dpi | 0.789 | 0.888 | 0.933 | 0.915 | 0.925 | 0.952 | passes |
| Page 25 at 72 dpi | 0.708 | 0.922 | 0.772 | 0.884 | 0.915 | 0.897 | fails (row, point) |
| Page 25 at 55 dpi | 0.670 | 0.638 | 0.014 | 0.629 | 0.675 | 0.831 | fails |
| Page 25 at 40 dpi | 0.483 | 0.471 | not measured | 0.431 | 0.251 | 0.729 | fails |
| Page 11 at 110 dpi (another table page) | 0.518 | 0.412 | 0.390 | 0.740 | 0.515 | 0.965 | fails |
| Page 26 at 110 dpi | 0.661 | 0.325 | 0 | 0.694 | 0.388 | 0.965 | fails |
| White 1 x 1 PNG (the mocked API's placeholder) | 0 | 0 | 0 | 0 | 0 | 0 | fails (blank) |
| Page 25 at 110 dpi, the decimal point of «16.6» erased | 0.849 | 0.932 | 0 | 0.962 | 0.956 | 0.965 | fails (point) |
| Page 25 at 220 dpi, the decimal point of «16.6» erased | 0.975 | 0.958 | 0 | 0.973 | 0.967 | 0.977 | fails (point) |

Every page of the file carries the same header, so the header says which edition, not which page. The point
is erased with a white square over its ink and a quarter of a point around it (3 x 3 pixels at 110 dpi);
nothing else of the page changes. The cell of that page as the console displays it, enlarged four times:

![«16.6» with its decimal point erased reads 166](../img/change-analyst-4700/10-zelle-punkt-entfernt.png)

The marks, on page 25 at 110 dpi (the scores are those with the marks shown; the last column is the
difference the marks make at the value, in grey levels):

| Marks on the page | «16.6» | «4700.00» | «Auftragstaxe» (not marked) | Painted at the value | Verdict |
|---|---|---|---|---|---|
| The console's: translucent, framed around the box (since `6603287`) | 0.930 | 0.953 | 0.957 | 32 | passes |
| Translucent, a 2 pixel border inside the box (the console before) | 0.619 | 0.727 | 0.957 | 22 | fails |
| Opaque white | 0.205 | 0.232 | 0.957 | 72 | fails (too little contrast) |
| Opaque white over «4700.00» alone | 0.930 | 0.232 | 0.957 | 32 | fails |
| Not painted (`visibility: hidden`: the marks keep their place) | 0.938 | 0.957 | 0.957 | 0 | fails (nothing highlighted) |
| The frame alone, without the tint | 0.929 | 0.952 | 0.957 | 25 | passes |
| The tint alone, without the frame | 0.936 | 0.955 | 0.957 | 7 | passes |

The old value «21.6» is marked too but not asked for under its mark: its word alone fits the reference at
0.88 at 110 dpi with or without a mark, too near 0.85 to tell a mark's effect from the rendering's. The row
as a whole, which holds it, is asked with the marks hidden only.

### A defect the run found: the mark covered part of the value

The first live run passed, but the enlarged screenshot did not hold up: the viewer drew the mark of a word as
the word's box with a 2 pixel border, and a border lies inside its box. On the real page it lay on the top of
the digits and on most of the leading «1» of «16.6», the value the mark points to. The check had read the
value only inside the mark's border (0.937) and missed it.

The cell enlarged four times: the page without marks, the mark before, the mark after.

![The cell without the console's marks](../img/change-analyst-4700/07-zelle-ohne-marken.png)

![Before: the mark's border covers part of the digits](../img/change-analyst-4700/08-zelle-marke-vorher.png)

![After: the frame lies around the words](../img/change-analyst-4700/09-zelle-marke-nachher.png)

Repaired test first (`6603287`): the check was changed to read the whole box of the mark, its frame included,
and to ask for 0.85. It failed on the mocked console with the real page image and on the real installation
(0.62), then passed once the frame became an outline around the box, with the same sky tint (0.93). One class line of
`apps/tarifguard/components/analyst/SourceViewer.tsx` changed; it applies to every mark of the viewer.

As the check of `6603287` measured it, in the box of the mark (the table of the marks above is the check
of `0139103`, in the word's box):

| Mark over «16.6» | Match | Contrast (reference 46) | Verdict |
|---|---|---|---|
| Translucent, framed around the box (since `6603287`) | 0.928 | 35 | passes |
| Translucent, a 2 pixel border inside the box (before) | 0.621 | 28 | fails |
| Opaque white (the control) | 0.202 | 10 | fails (too little contrast) |

## The hash of the original

The test takes the address of the drawer's link «Original öffnen (lokal, hash-geprüft)», lets the page itself
request it (same origin, as a click would) and hashes the bytes it receives.

| | |
|---|---|
| Link | `/api/analyst/sources/ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441#page=25` |
| Answer | 200, `application/pdf`, 1,836,367 bytes |
| SHA-256 of the bytes | `ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441` |
| Pin in `data/manifests/bag-al.json` | `ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441` |

## Control: 6107.35

Erhan's addition of 2026-12-06: where the live import shows 6107.35, it must stay «zu prüfen» with the
sentence of section 4.1 (his decision of 2026-12-03). A second live test checks it on the same import. Since
`0139103` it asks the API whether the import's comparison holds the position, and not the console's search:
when it does, the row is required, and only when it does not is the control skipped by name. The comparison
of this import holds the position, the console shows its row, and the control holds:

- Official change: no compared value changed; Limitationen «SR 11.11» → «SR 811.11», asserted in this
  direction: the paragraph «vorher» ends «(Medizinalberufegesetz, MedBG, SR 11.11).», the paragraph «nachher»
  «(Medizinalberufegesetz, MedBG, SR 811.11).».
- Reason status of the deterministic brief: «zu prüfen», «Begründung zu prüfen: Abschnitt 4.1 beschreibt die
  Änderung über ihren Inhalt («811.11»), ohne 6107.35 zu nennen; ob der Satz die Änderung begründet, prüft
  der Brief nicht.»
- The sentence, shown once, from section 4.1 (page 8 of the commentary of 1 July 2026): «In einigen
  Positionen fehlte in der deutschen Fassung die Ziffer 8 in den Verweisen auf das Bundesgesetz vom 23. Juni
  2006 über die universitären Medizinalberufe (Medizinalberufegesetz, MedBG; SR 811.11).», labelled
  «beschreibt die Änderung über ihren Inhalt («811.11»), nennt die Position nicht».

![6107.35 on the real installation: «zu prüfen» with the sentence of section 4.1](../img/change-analyst-4700/06-kontrolle-6107.png)

## Controls without a live stack

`apps/tarifguard/e2e/original-page-control.spec.ts` runs on the console with the mocked Analyst API, whose
page image is the white 1 x 1 PNG the replay of 6 December showed as «page 25». Run on `0139103`:

| Control | What the check must answer | With the pinned PDF on the machine | Without it (as in CI) |
|---|---|---|---|
| Negative: the white 1 x 1 page image | «the displayed page is blank where the original prints …» | passed | passed |
| Negative: the same image while the original behind the link has the pinned SHA-256 | the same | passed | skipped by name |
| Positive: page 25 rendered from the pinned PDF, with the console's marks; then its marks made opaque | passes; then «the console's mark hides «16.6» on the page» | passed | skipped by name |
| Negative: page 25 with the decimal point of «16.6» erased (it reads 166) | «the displayed page shows no decimal point in «16.6» …», while the word itself still reaches 0.85 | passed | skipped by name |
| Negative: an opaque mark over the position's number alone | «the console's mark hides «4700.00» on the page» | passed | skipped by name |
| Negative: marks that are not painted | «the console does not highlight «16.6» on the page …» | passed | skipped by name |

A control «passes» when the visual check fails as it must, and for the reason the control names: the
placeholder is refused with «the displayed page is blank where the original prints «4700.00 21.6 16.6
Auftragstaxe CHIGM»» (image 1 x 1 pixel, contrast 0, match 0). The first control is part of `npm test`, so
CI runs it; the other five need the amendment PDF, which is not committed. The last three were written
first and failed against the check of `6603287` («Received function did not throw»): that check passed all
three pages.

## Checks on the tested revision

| Check | Result | Run on |
|---|---|---|
| Pilot suite (`tools/commentary_rag`, offline) | 1902 passed, 0 skipped, 0 failed, 0 errors; 58 of 58 test files collected (JUnit) | the tree committed as `0139103` |
| Ruff on `tools/commentary_rag` | clean | the same |
| Console `npm run lint`, `npm run build`, `npm test` | all 0: 81 unit tests in 10 files; 10 browser tests passed, 6 skipped by name (the five controls that need the pinned PDF, and the existing screenshot capture of `e2e/smoke.spec.ts`) | the same, without the PDF, as CI runs it |
| The six controls with the pinned PDF | 6 passed | `0139103` |
| Live test on 127.0.0.1:3301 | 2 passed | `0139103` |
| `mkdocs build --strict`, `python3 tools/cas_check.py --ci` | both 0 | with this page |
| Freeze line | no path under `versioning/` or `audit/`, no migration, no boundary test, no path under `services/` among the changed paths | `6e973c8` to `0139103`, and the uncommitted document paths |
| Lock | 1 January and 1 July 2026 not locked; three pinned manifests | `39b908a`; `holdout.py` and `data/manifests/` are unchanged since |

The first three were run on the working tree immediately before it was committed as `0139103`; the commit
holds those paths unchanged, so they were not repeated on it.

No `.env` file was read, the sealed holdout and the split's contents were not opened, and the lock was asked
only for the two 2026 dates.

## Independent review

One independent read-only review, as the ticket asks, and one targeted recheck of the one fix it allows.
The review ran on `6603287` and its verdict is **FAIL**. That verdict stands for that revision.

### The review of `6603287`

| | |
|---|---|
| Tool | codex-cli 0.171.0, `codex review`, sandbox read-only, approval never, memories off |
| Model and effort, as the run reported them | gpt-6.2-astra, reasoning effort ultra |
| Session | `01a24c6e-c5cc-7a72-9cbe-662020e07ad8` |
| When | 2026-12-06 17:37:37 to 17:44:19 UTC, exit 0 |
| Scope | the diff from base `6e973c88eed3bfd491ec862b83a87e91db30f20c` to candidate `6603287469ad5b71a0ed7a4c6c38cb59340ee69c` (admission, packaging check, tests, the mark fix), on sanitized snapshots in a temporary comparison repository (snapshot commits `42a13018…` and `cc9c0f51…`). A scoped review, not a release review of the stack. |
| In the snapshots | `AGENTS.md`, `CLAUDE.md`, `ci.yml`, `apps/tarifguard/`, `deploy/analyst/`, the analyst Compose file, `data/manifests/`, ADR-021, ADR-030 and ADR-035, arc42 chapters 5, 7 and 13, and of `tools/commentary_rag/` the top-level modules and tests, its README, `split/README.md`, `split/freeze_split.py` and `split/test_split_freeze.py` |
| Left out | the split's data files, evaluation cases and results, evidence pages, `services/`, the BAG originals, every `.env` file |
| Input boundary | no earlier finding or verdict in the brief; the reviewer's 30 commands all ran inside the comparison repository, read-only and without network; its `HEAD` and status were the same before and after |
| Verdict | **FAIL**: 2 P1, 10 P2, 2 P3 |

The reviewer's summary, verbatim: «The two approved records match the product metadata, their titles each parse to exactly one effective date, and the Docker build check fails closed on a missing or altered pin. The acceptance test nevertheless passes when the displayed value reads 166, and the added manifest breaks the default July OCR lookup. VERDICT: FAIL»

Its findings, verbatim (paths shortened to the repository's; the titles are the reviewer's):

1. **[P1] Check that the decimal point in 16.6 is visible** (`apps/tarifguard/e2e-live/original-page.ts:225-228`). Erasing just the decimal point from the committed crop changes the displayed value to `166`, but `expectAuthenticRow` still passes. In an in-memory rendering at the documented scale, the altered value scored 0.980 with marks hidden and 0.956 with marks shown, both above 0.85. The row score was 0.987. Check the decimal point independently and add this altered crop as a negative control; the blank-image control cannot detect this failure.
2. **[P1] Check the position number with the marks shown** (`apps/tarifguard/e2e-live/original-page.ts:205-206`). All five reference regions are checked with the marks hidden. With marks shown, only the value box is checked. Making the mark over `4700.00` opaque while leaving the mark over `16.6` translucent passed the checker in memory: a reader sees the value but cannot identify whose row it is. Check the position number in the marks-on screenshot as well.
3. **[P2] Keep the July commentary selectable by edition** (`data/manifests/bag-al-commentaries-2026.json:17-20`). Adding this record gives `liteparse_ocr.py parse --edition 2026-07-01` two matches for the same PDF instead of one. `pdf_input()` searches every manifest by default and refuses unless exactly one entry matches. I counted one matching entry in the base and two in HEAD. Deduplicate identical path/hash matches while continuing to reject genuinely different PDFs for the same edition.
4. **[P2] Guard the complete set of newly admitted records** (`tools/commentary_rag/test_holdout_intake.py:894-897`). The assertions check every commentary in the product manifest, but not the converse. I added a third synthetic July record to an in-memory copy of the intake manifest and updated its pin: both product manifests still satisfied every assertion, while `Lock.admits()` accepted the third SHA. The committed records are correct; the regression guard should also assert that the new manifest admits exactly the two approved SHA/date pairs. This can be tested with synthetic metadata under AGENTS.md:9.
5. **[P2] Verify the runtime destination of each manifest COPY** (`tools/commentary_rag/test_analyst_image.py:28-30`). Changing only the destination from `/app/data/manifests/` to `/app/unread/` leaves `copied()` and the static packaging test green: the parser discards the destination. The build-time `holdout.lock()` would correctly stop the build, but the promised check without building misses the error. Check that each pinned source lands at the path the lock reads in the runtime stage.
6. **[P2] Honor the last matching dockerignore rule** (`tools/commentary_rag/test_analyst_image.py:35-38`). Appending `data/manifests/bag-al-commentaries-2026.json` after its `!` rule excludes the file from Docker's build context. I checked that `admitted()` still reports it as present because it collects every negation and ignores later exclusions. Evaluate the effective rule for each pinned path so the static test fails before someone attempts the build.
7. **[P2] Distinguish an absent control from a missing UI row** (`apps/tarifguard/e2e-live/change-analyst-4700.live.spec.ts:149-152`). If the imported comparison contains `6107.35` but the console drops its row, this branch records that the import did not show it and returns a passing test without checking the brief. Determine presence from the imported comparison independently of the search UI; when present, require the row, and when genuinely absent, report the control as skipped. This preserves the conditional control without masking a regression in the accepted 6107.35 journey (AGENTS.md:144).
8. **[P2] Assert the direction of the 6107.35 correction** (`apps/tarifguard/e2e-live/change-analyst-4700.live.spec.ts:160-162`). A card showing `vorher: SR 811.11` and `nachher: SR 11.11` satisfies both assertions because both strings occur somewhere in `text-change`. That is the reverse of the correction specified in ADR-035's accepted amendment. Assert each reference in its respective before/after paragraph (AGENTS.md:144).
9. **[P2] Wait for a July import that is already running** (`apps/tarifguard/e2e-live/change-analyst-4700.live.spec.ts:71-75`). Restart the live test after the tariff step has stored July but while the section reading is still running. `ImportPanel` no longer renders `import-start`, so the test skips the long wait and immediately expects a terminal status with the default assertion timeout. A healthy import with minutes left fails. Apply the long wait to an existing running July job as well as one started by this test.
10. **[P2] Tie the displayed comparison to the reported import** (`apps/tarifguard/e2e-live/change-analyst-4700.live.spec.ts:77-79`). On an installation with two stored July comparisons, the API can report the latest job while the console displays an older comparison. The spec checks the job's edition and ID format, then accepts any comparison showing the expected row. It can therefore attach the old brief and screenshot to the new run. Assert that the selected comparison key matches `job.report.comparison_key` before inspecting its positions.
11. **[P2] Compare the served PDF with the actual July manifest entry** (`apps/tarifguard/e2e-live/change-analyst-4700.live.spec.ts:132-134`). The hard-coded digest matches today's manifest, but these assertions do not establish that relationship. If the July amendment is repinned and health reports the new manifest digest while the drawer still links to and serves the old PDF, the old crop, URL and PDF all pass. Read the July `amendment_pdf.sha256` from `MANIFEST` and require both the reference and the served bytes to match it.
12. **[P2] Verify that the value highlight is actually painted** (`apps/tarifguard/e2e-live/original-page.ts:235-240`). Setting `visibility: hidden` on every mark preserves their bounding rectangles and the count of three. Both screenshots then show the unobstructed page, so the offset, contrast and correlation assertions all pass, even though the drawer highlights nothing. I confirmed the no-marks rendering passes. Check for a visible highlight at the expected box, not just its DOM geometry.
13. **[P3] Update the split guide's current intake-manifest list** (`tools/commentary_rag/split/README.md:136-138`). The new readiness paragraph correctly names the 2026 intake manifest, but the enforcement instructions in the same file at line 122 still say the pinned `commentary_sources` manifest today is `bag-al-commentaries-2021-2023.json`. A curator following that inventory would miss the records that now admit both product editions. List both sources there or refer to `holdout.DOCUMENTS` without duplicating the list.
14. **[P3] Use the standalone console's default port in the live command** (`apps/tarifguard/e2e-live/change-analyst-4700.live.spec.ts:28-29`). The example targets port 3301, but `deploy/docker-compose.analyst.yml:165` publishes the console on 3300 unless `ANALYST_CONSOLE_PORT` is overridden. Following the command against a default installation fails at the first health request. Use 3300 or show the corresponding Compose override.

**Assessment.** Every finding is right. None is about the admission: the review confirmed the two records,
their titles and the fail-closed build check. Twelve are about checks written on this day that passed things
they should refuse, one is a regression the new manifest caused in the OCR diagnostic, one is a document.
The two P1 weigh most: at `6603287` the acceptance check «16.6 readable» would also have passed a page that
reads 166 and a page whose position number is hidden, so the page said more than its check established. The
real page was not wrong in either way (the screenshot above, and the scores of the final run), but that was
not shown by the test at that revision.

### The one fix: `0139103`

The ticket allows one fix and a targeted recheck for a demonstrated defect. This was read as one fix commit
for the findings of this one review (Erhan was told so on the same day), and all fourteen are addressed in
it: each case the review demonstrated is refused now. The recheck below shows that the repairs of findings
1, 3, 5, 10 and 12 are incomplete themselves.

| Finding | Shown before the change | The change | After |
|---|---|---|---|
| 1 (P1), the decimal point | a new control with the point erased: the check of `6603287` did not throw; the word alone 0.932 | the reference names the point's place (`decimal_point_pt`, measured in the crop); the check reads that strip where the word was found, without a search, and asks 0.8 | 0.984 on the authentic page, 0 with the point erased (110 and 220 dpi); the control passes |
| 2 (P1), the position number under the marks | a new control with an opaque mark over «4700.00» alone: did not throw | «16.6», «4700.00» and «Auftragstaxe» are read with the marks shown, each in its word box | 0.232 under the opaque mark, 0.953 under the console's; the control passes |
| 12, the highlight is painted | a new control with `visibility: hidden` on the marks: did not throw | the marks shown and hidden must differ at the value by 2 grey levels on average | 0 when not painted, 31.6 with the console's marks, 25 for the frame alone, 7 for the tint alone; the control passes |
| 3, the July commentary by edition | two new tests failed: the lookup exited with 1 for one PDF that two manifests name (a product manifest and an intake record, on synthetic files) | `pdf_input` counts one PDF that several manifests name by the same path and SHA-256 once, and still refuses another path or another SHA-256 | the tests pass; the committed manifests give 1 PDF for `--edition 2026-07-01` (2 entries) and for `--edition 2026-01-01` (3 entries; the base already refused that one with 2) |
| 4, exactly the approved records | a third synthetic record in a copy of the manifest: the guards of `6603287` stayed green | a test compares the manifest's records with the two approved SHA-256 and date pairs, and the lock's answer for each | with the third record the comparison is false |
| 5, the COPY destination | destination changed to `/app/unread/`: the old helper, run once on that Dockerfile, still reported the manifest copied (the rewritten tests themselves were red only because the new helpers did not exist yet) | the check follows each COPY of the last stage to its path in the image and compares it with where the lock reads | the changed destination is found missing; the committed Dockerfile passes |
| 6, the last matching rule of the context | the manifest excluded again after its `!` rule: the old helper, run once on that file, still reported it admitted | the rules are applied in order, the last match decides, folders above the path included | the later exclusion is found; the committed file passes |
| 7, an absent control against a missing row | by reading | the control asks the API whether the comparison holds 6107.35; the row is required when it does, the skip is by name when it does not | live: the comparison holds it, the row is required and found |
| 8, the direction of the correction | by reading | «SR 11.11» is asserted in the paragraph «vorher», «SR 811.11» in «nachher», which must not hold «SR 11.11» | live: both hold |
| 9, an import already running | by reading | an import under way when the test starts is awaited with the long timeout | **not exercised**: it needs a new import |
| 10, the comparison on screen | by reading | the comparison on screen must carry the key the import's job reports | live: `ba88b315d10f…` on screen and in the report |
| 11, the hash from the manifest's entry | by reading | the expected SHA-256 is read from the entry of the July amendment in `bag-al.json`; the constant, the link and the served bytes must equal it | live: all equal |
| 13 (P3), the split guide | by reading | the guide names both pinned intake manifests | read against `holdout.DOCUMENTS` |
| 14 (P3), the port | by reading | the command names no port; a note gives 3300 as the default and 3301 for this run | read against the Compose file |

Findings 7 to 11 change assertions of the live test. Their failure cases (a dropped row, a reversed card, a
second comparison, a repinned amendment, a running import) were not staged; the final live run shows only
that the tightened assertions hold on the healthy installation. One of them went wrong on the way: the first
version of the question in finding 7 read the wrong field and skipped the control (the journey table, run of
18:05). The test now fails in that case instead of skipping.

### The targeted recheck of `0139103`

| | |
|---|---|
| Tool | codex-cli 0.171.0, the same command, sandbox read-only, approval never, memories off |
| Model and effort, as the run reported them | gpt-6.2-astra, reasoning effort ultra |
| Session | `01a24c8e-9a14-7fc2-a748-4fac7064274d` |
| When | 2026-12-06 18:12:23 to 18:19:54 UTC, exit 0 |
| Scope | the diff of the one commit, from `6603287469ad5b71a0ed7a4c6c38cb59340ee69c` to `013910372db1c665b30fba358c8e7b45e01ddc66`, on sanitized snapshots with the same contents as before (snapshot commits `475e28d4…` and `ea354b3e…`); 11 changed paths, the same list as in the source. Targeted, not a review of the branch. |
| Input boundary | the brief states what the commit is meant to do, item by item, and holds no finding text and no verdict of the first review; the reviewer's 31 commands all ran inside the comparison repository, none names a path outside it or an `.env` file, none reaches the network (28 succeeded, 1 exited with 1, 2 carry no result line in the log); `HEAD` and status were the same before and after |
| Verdict | **none stated.** The output ends with its findings and lacks the verdict line the brief asked for. With a P1 among them the recheck does not clear the fix. A review without a final verdict stays outstanding (`.claude/agents/codex-reviewer.md`); it was not run again, because the ticket allows one review and one recheck. |

The reviewer's summary, verbatim: «The acceptance check can certify a visible value of `166` and can reject an intact decimal point at a supported display scale. The live comparison selection, single-manifest lookup, and static image check also produce incorrect results in the scenarios above.»

Its findings, verbatim (paths shortened; lettered here to tell them from the fourteen above):

- **a. [P1] Check the decimal point with the marks visible** (`apps/tarifguard/e2e-live/original-page.ts:288-289`). `readAt` checks only `shot`, where the marks are hidden. A mark that covers just the point makes the displayed value read `166`, but the marked screenshot is scored only on the whole word. In an in-memory check using the committed crop, covering the point only in the marked image gave a whole-word match of 0.944, 84% of reference contrast, and a highlight of 34 grey levels. All pass. Check the same decimal strip in the marked screenshot too.
- **b. [P2] Isolate the value mark when measuring its highlight** (`apps/tarifguard/e2e-live/original-page.ts:276-278`). Hiding only the `16.6` mark can still pass. At the documented scale, the `21.6` box ends just 3.16 CSS pixels before the `16.6` box. Its two-pixel outline therefore enters the two-pixel margin sampled around `16.6`. Using the committed boxes at 1.22 px/pt, I measured a highlight of 2.90 with the value mark unpainted, above the threshold of 2. Compare screenshots that differ only in the visibility of the value mark; the current control hides all marks and misses this case.
- **c. [P2] Keep the word template at the scale used for the decimal strip** (`apps/tarifguard/e2e-live/original-page.ts:219-220`). `read` stretches the exact PDF region onto a rounded pixel width and height, then treats the best fit as a translation. `readAt` uses the unstretched `step`, so that translation can misplace the strip. With the intact committed crop sampled at a page width of 596 CSS pixels, integer origin and DPR 1, the word scored 0.977 but the point scored 0.492 and failed. Sampling the word template over `width * step` and `height * step` raised the point score to 0.949 on the same pixels. This is a false alarm distinct from the documented passing 110-dpi measurement.
- **d. [P2] Select the reported comparison after a fresh navigation** (`apps/tarifguard/e2e-live/change-analyst-4700.live.spec.ts:65-69`). If comparison A is complete, B is stored later, and the latest July import reuses A, `edition_import.run` reports A without updating its creation time. On a fresh navigation the page selects `found[0]`, which `analyst_store.comparisons()` orders by creation time: B. This assertion then fails on an already-imported installation, including when the 6107.35 control opens a new page. Select A through `Gespeicherter Vergleich` on fresh navigation; keep the automatic-selection assertion when the page itself witnessed the import finish.
- **e. [P2] Preserve ambiguity checks within a single manifest** (`tools/commentary_rag/liteparse_ocr.py:557-558`). The set collapses records within one manifest as well as across manifests. With one `sources` manifest containing two entries for the same edition, path and digest but source IDs `a` and `b`, `before-fix` refused the lookup; the new `pdf_input` returns the PDF with `source_id: null`. I confirmed that result with synthetic entries. Check for multiple matching records within each manifest before deduplicating the matches from different manifests.
- **f. [P2] Track the final contents of each Docker COPY destination** (`tools/commentary_rag/test_analyst_image.py:43-46`). `landed` keys its result by source, so a later `COPY data/manifests/bag-al-start.json /app/data/manifests/bag-al-commentaries-2026.json` leaves the pinned 2026 source mapped to its expected path. The static test passes even though that path now contains the wrong bytes and `holdout.lock()` will reject the build. Conversely, copying the pinned source a second time to an archive makes the test report it missing from its original location. Track which source occupies each destination after all copies.
- **g. [P2] Apply directory-source semantics in the image check** (`tools/commentary_rag/test_analyst_image.py:41-45`). Adding a trailing slash to `COPY tools/commentary_rag /app/tools/commentary_rag/` does not change where Docker puts `holdout.py`: Docker copies the directory’s contents into the destination. `landed` instead appends the source basename, reports `/app/tools/commentary_rag/commentary_rag`, and fails the pilot-folder assertion on an equivalent image. Distinguish copying a directory’s contents from copying a file into a directory.

**Assessment.** None of the seven was fixed: the ticket allows one fix, and what the recheck leaves stays
open. Read against the code, none of them is wrong on its face; none was reproduced here.

| Finding | What kind | Read against the code |
|---|---|---|
| a (P1) | the check can pass a page it should refuse | holds by construction: the decimal point is read in the screenshot with the marks hidden only. The page would have to carry a mark that covers the point alone; the console draws its marks as boxes of whole words, and the final run's marks lie within 0.02 points of the word. The gap is real all the same. |
| b | the check can pass a page it should refuse | plausible: the box of «21.6» ends 2.59 points before the box of «16.6» (3.16 displayed pixels), so its 2 pixel frame reaches into the 2 pixels sampled around «16.6». The reviewer's 2.90 against the threshold of 2 was not recomputed. |
| c | false alarm at another display size | plausible: `read` fits a region stretched to whole pixels, `readAt` places the strip with the unstretched step. At the size of the run (1.22 pixels per point) the point scores 0.984; the reviewer's case is a page 596 pixels wide. The test fixes its viewport, so the run is not affected. The calibration varies the resolution of the page image, never the size it is displayed at. |
| d | false failure on another installation | not checked here (it rests on how the store orders comparisons and on an import that reuses one). The installation of this run holds one comparison, so the run is not affected. |
| e | changed behaviour of the OCR diagnostic | holds by construction: two entries of one manifest with the same path and SHA-256 are now one commentary, with no source ID where theirs differ. Before, the lookup refused. The PDF read is the same file with the same hash. |
| f | the static packaging check can pass an image it should refuse, and refuse one it should pass | holds by construction: `landed` is keyed by source and does not see a later COPY onto the same path. The image's own build step (`holdout.lock()`) still stops such a build. |
| g | false alarm of the static packaging check | holds by construction: a folder copied to a destination with a trailing slash is treated as a file copied into a folder. The committed Dockerfile has no such line. |

Findings a and b concern what the visual check would let through, c what it would wrongly refuse. None of
the seven says that the page the real installation displayed was wrong: the screenshot, the scores and the
hash above stand. They say that the acceptance check «16.6 readable» is still weaker than a reader's eye in
the two cases a and b.

## The second correction: findings a to g

Erhan's decision of 2026-12-06, after the record above: a second correction, with one more targeted recheck
and no further round. It starts from `9097d8c` (this page as it stood) and is one commit, `27be2c3`. Nothing
of the admission, the manifests, the holdout, the split or the product changes in it: it changes the checks
written on this day (the visual check and its controls, the live test's choice of the comparison, the OCR
diagnostic's lookup, the static packaging check) and the documents that describe them.

### The seven findings, classified

Each was reproduced before anything was changed: a control or a test that fails on the code of `0139103`
for the reason the finding names. None is a false alarm.

| Finding | Class | Reason, as reproduced |
|---|---|---|
| a (P1), the point under the marks | real defect | a mark over the decimal point alone: the check of `0139103` passed the page (the word with the marks shown 0.860) |
| b, the neighbour's frame as the highlight | real defect | the value's own mark not painted, the two beside it painted: highlight 2.07 against a least of 2, the check passed |
| c, the stretched word template | real defect | the authentic page in a real browser at 596, 618 and 676 pixels: the point's strip 0.795, 0.795 and 0.733, refused as «no decimal point» |
| d, the comparison after a fresh navigation | real defect | the mocked console with a newer stored comparison: a page opened afterwards shows the newer one, and the journey's assertion fails on a healthy installation |
| e, two records of one manifest | real defect | one manifest with two records for the edition, and for the source ID, naming one PDF: the lookup exited with 0 where it refused before |
| f, the final occupant of a COPY destination | real defect | a later COPY of another file onto a pinned manifest's path: reported as held; a second copy of a manifest elsewhere: reported as missing |
| g, a folder copied to a destination with a slash | real defect | `COPY tools/commentary_rag /app/tools/commentary_rag/`: «the pilot's folder is not copied» on an equivalent image |

### Shown failing before, passing after

| Finding | The control or test | Before the change | The change | After |
|---|---|---|---|---|
| a | «a mark that covers the decimal point of «16.6» alone» (white), and one in the tint's own colour | the check did not throw; against the reference the point's strip still fitted at 0.87 under a square of the marks' sky at 90 %, above the 0.8 asked of the point, so a threshold on that fit would not have been enough | each character of «16.6» is compared with itself, the marks shown against the marks hidden: the two pictures must correlate at 0.95, keep half the contrast, and no pixel may differ from the best-fitting tint by more than a tenth of the strip's range | the point's strip 0.00 alike under white, 0.84 under opaque sky with one pixel changed by 0.57; both refused as «the console's mark hides the decimal point of «16.6»» |
| b | «the mark over the value not painted, its neighbours painted» | the check did not throw (2.07) | a third screenshot hides only the mark nearest to the value; the highlight is the difference to the screenshot with every mark | 0.00, refused as «its mark is not painted»; the console's own mark paints 29.6 |
| c | «at another display size the decimal point of the authentic page is found» | 0.795 at 596 pixels: `Received: 0.7954827373240445` | the reference is sampled unstretched at the displayed size, so the word's best fit is a shift the strips can use | 0.992, 0.969 and 0.996 at 596, 618 and 676 pixels |
| c, the display | «the check refuses the size, not the page» | at 596 pixels the check did not name the size | the thresholds hold at the one display they were measured at (the page 726 CSS pixels wide, one device pixel each); any other is refused first, by name | refused as «displayed at another size than the check is calibrated for» |
| d | `e2e/reported-comparison-control.spec.ts` | `element(s) not found`: the fresh page shows the newer comparison | `expectComparisonOf(page, job, witnessed)`: a page that did not see the import finish opens the reported comparison through «Gespeicherter Vergleich» | the control passes: the fresh page opens the newer one, the witnessed form refuses it, the other opens the reported one |
| e | `test_two_records_of_one_manifest_are_refused_even_for_the_same_pdf` (edition, source ID) | `assert 0 == 1`, twice | `pdf_input` refuses more than one matching record within a manifest before it compares the records of different manifests | exit 1, «2 commentary PDFs in twice.json, expected one»; one PDF that two manifests name is still one |
| f | `test_a_manifest_another_file_is_copied_over_is_found`, `test_a_manifest_copied_once_more_to_another_place_stays_where_the_lock_reads_it` | the first did not find the overwritten manifest; the second: `assert ['data/manifests/b.json'] == []` | the check follows every COPY of the last stage and asks what occupies each place afterwards (`copies`, `written_to`, `held_at`, `misplaced`) | both pass |
| g | `test_a_folder_copied_to_a_destination_with_a_slash_lands_as_without_one` | `AssertionError: the pilot's folder is not copied` | a folder source lands as its contents, with or without a trailing slash | passes; the committed Dockerfile passes unchanged |

Finding a was answered with more than the strip of the decimal point: every character of «16.6» is now
read by itself, on the page and under the marks, and so is the old value «21.6» under its mark. The method
is in `apps/tarifguard/e2e-live/reference/README.md`, with every measured score.

### Four more gaps, found by reading the corrected check before the recheck

The corrected check was read once more against its acceptance before it went to the reviewer («refuses
every page on which a person could not read «16.6»»). Four kinds of page still passed. Each was written as
a control first, failed («Received function did not throw»), and passes now.

| The page | Before | The change | After |
|---|---|---|---|
| A dark dot of a mark between the «1» and the «6» (with the marks shown the value reads 1.6.6) | did not throw: the strips of the characters left one displayed column between the «1» and the «6» unread | the strips are contiguous: each is read out to where the next begins, the first from the left edge of the pixels inside the word's box and the last to their right edge | the strip of the «1» correlates at 0.88 with itself and one pixel changes by 0.86 of its range: refused as «the console's mark hides «1», character 1 of «16.6»» |
| A second point between the «1» and the «6» on the page itself (one pixel of the page image; it reads 1.6.6), and one more digit after the value (it reads 16.66) | did not throw: with the point added the strip of the «1» still fits at 0.970 and the word at 0.975; with the digit added every character fits as before and the word at 0.910 | where the reference prints nothing, in the box of «16.6», before it back to «21.6» and one digit's advance after it, the page may be no darker than a quarter of the range from paper to ink | 0.35 with the second point, 0.99 with the digit, 0.13 on the authentic page: both refused as «the displayed page shows ink in or beside «16.6» where the authentic page prints none» |
| A mark of one displayed pixel: white inside the first «6», or grey between the «1» and the «6» | did not throw: the strip still correlates with itself at 0.97 and 0.98 | under the marks no pixel of a strip may differ from the tint that fits the strip best by more than a tenth of the strip's range | 0.50 and 0.30, against 0.004 at most under the console's tint: refused as «a pixel changed by more than a tint» |
| A mark on the top rows of one digit alone: a navy bar on the «1» (with the marks shown it reads 7), or the top of the first «6» in the tinted paper's colour | did not throw: the digits begin at the upper edge of the word's box, the strips a row below it, and the word as a whole still fits at 0.857 and 0.873 | the first row of the value's box is compared with itself under the marks like a character, between the rounded corners of the frame | 0.78 and 0.63 alike, one pixel changed by 0.70 and 0.42, against 1.000 and 0.003 under the console's marks: refused as «the console's mark hides the top of «16.6»» |

Two of these changed a control's method as well. The digit controls compose the cell of the value from the
original at eight times the API's resolution; they cleared the cell with white, on a row the original prints
on grey paper, which the rule of the second row read as a difference. They now clear exactly the rectangle
they paste, and the control that composes the cell without another digit passes at 0.17. And the control of
a mark «in the tinted paper's colour» used the colour the tint gives white paper; it now uses the one it
gives the row's grey paper, which is what a reader would not notice.

### The two gaps named in the ticket

- **Another digit in the place of one of «16.6».** Four controls: «18.6», «16.8», «10.6» and «16.0», each
  composed from the same file's own type. All four passed the check of `0139103` («Received function did
  not throw»): the word still fits the reference at 0.90 to 0.94. Each is refused now by the strip of the
  character that changed (0.879, 0.870, 0.775 and 0.747 against a least of 0.92). The calibration tried
  eight more («15.6», «16.5», «13.6», «14.6», «11.6», «66.6», «86.6», «46.6»): all refused, the nearest at
  0.745.
- **«21.6» under its mark.** The old value is compared with itself, the marks shown against the marks
  hidden, in its word box: an opaque mark over it and a border inside its box both passed before and are
  refused now («the console's mark hides the old value «21.6»»). Against the reference the word alone fits
  at 0.92, too near the threshold to be asked there under a mark, so on the page itself «21.6» is read as
  part of the row and not by its own word. That limit is stated in the reference's README.

### What the corrected check still does not do

Stated in full in the reference's README («What the comparison does not do»), with the measurements. In
short, and each of these passes the check today:

- A speck added to the page that is fainter than a quarter of the range from paper to ink (a mid grey point
  of one page-image pixel is displayed at 0.17; the decimal point itself at 0.46).
- A mark as faint as the tint itself (a light grey point changes its pixel by 0.07 of the strip's range).
- A mark that paints beside the value and touches none of its characters, the top row of its box, «21.6»
  or a word box (a navy block one digit's width after «16.6»). On the page itself the same ink is refused.
- What a mark paints on the first and the last column of the value's box and below the baseline is told only
  by the word's fit. On the row the frame of the value's own mark lies on (at this display the top row of the
  digits' ink) nothing is compared with the marks shown: the word's box begins below it. The reference's README
  says the word's fit tells there, which is wrong (the recheck's finding k).
- Ink taken away from the top two displayed rows of a digit without reaching the third (clearing them
  takes three rows of the page image, which is refused).
- Another typeface, a digit altered in part, and a digit replaced in «4700.00» or a letter in
  «Auftragstaxe», which are read as whole words.
- Any display but the calibrated one is refused, not judged: one browser, one size, one device pixel ratio.

These were written down as limits before the recheck. The acceptance asks that every page on which a reader
could not read «16.6» is refused, and it allows none of them: the recheck rates three as P1 (findings i, j
and m) and shows the fourth bullet to be wider than the README states (finding k).

### The import that is already running

Exercised on `tarifhub-4700` without a paid call and without touching the installation on 3300. The
installation's import of July was started once more through the API (`POST /imports`, job
`imp-20261206T194139Z-2d27cfc8`, 19:41:39 UTC) and the live test was started while that job was running:
the test found no start button, awaited the running job with the long timeout (6 seconds here, because the
stored tariff step, the comparison and every section reading are reused) and went on. The job reports
`model_calls: 0` and added nothing to the store. The installation now holds two import jobs and one
comparison (`ba88b315d10f…`), which both jobs report.

### Live runs on the corrected check

All against `tarifhub-4700` on 127.0.0.1:3301: the real Analyst API and the real originals. No test started
an import, and no model was called.

| Run (UTC) | What | Result |
|---|---|---|
| 19:29 | the journey on findings a to g as first corrected | 2 passed |
| 19:41 | the journey started while the repeat import was running | 2 passed in 11.3 s; the running import awaited for 6 s |
| 19:51 | the same check again, after the import | 2 passed in 4.6 s |
| 20:35 | the journey with the four further rules | 2 passed in 4.2 s |
| 20:52 | the journey on the tree committed as `27be2c3` | 2 passed in 4.4 s |

The last run's readings on the real page, the same to the last digit as on the mocked console with the
page rendered from the pinned PDF: the row 0.836, «16.6» 0.979, its characters 0.989, 0.956, 0.984 and
0.980, ink added 0.13; with the marks shown «16.6» 0.922, «4700.00» 0.920, «Auftragstaxe» 0.978, each
character 1.000 alike with 0.80 of its contrast and no pixel changed by more than 0.004, the top row
1.000 and 0.003, «21.6» 1.000 and 0.003; the value's mark paints 29.6 grey levels and lies 0.02 points
from where the original prints the value. The comparison on screen is `ba88b315d10f…`, the one the import
reports, and the bytes behind the drawer's link hash to `ea19b151…8441` (1 836 367 bytes).

### Checks on the corrected revision

| Check | Result | Run on |
|---|---|---|
| Pilot suite (`tools/commentary_rag`, offline) | 1907 passed, 0 skipped, 0 failed, 0 errors; 58 of 58 test files collected (JUnit) | the pilot's files as committed in `27be2c3` (run at 20:40 UTC; they were last changed at 19:43 UTC) |
| Ruff on `tools/commentary_rag` | clean | the same |
| Console `npm run lint`, `npm run build`, `npm test` | lint clean, build green, 81 unit tests in 10 files and 11 browser tests passed; 22 browser tests skipped by name (the 21 controls that need the pinned PDF, and the screenshot capture for the documentation) | the tree committed as `27be2c3`, without the PDF, as CI runs it |
| The controls with the pinned PDF | 23 passed in 2.0 minutes: the 22 controls of the visual check and the control of the reported comparison | the same tree |
| Live test on 127.0.0.1:3301 | 2 passed in 4.4 s | the same tree |
| `mkdocs build --strict`, `python3 tools/cas_check.py --ci` | both 0 | with this page |
| Freeze line | no path under `versioning/` or `audit/`, no migration, no boundary test, no path under `services/` among the changed paths | `main` to `27be2c3`, and the uncommitted document paths |
| Admission, manifests, holdout, split | untouched: no path under `data/manifests/` or `tools/commentary_rag/split/`, and not `holdout.py`, in the diff from `9097d8c` to `27be2c3` | the diff's path list |

No `.env` file was read, the sealed holdout and the split's contents were not opened, no paid model was
called, nothing was pushed, and the installation on 3300 was not touched.

### The targeted recheck of `27be2c3`

One recheck, as the decision allows, and no correction after it.

| | |
|---|---|
| Tool | codex-cli 0.171.0, `codex review` as `.claude/agents/codex-reviewer.md` gives it, sandbox read-only, approval never, memories off |
| Model and effort, as the run reported them | gpt-6.2-astra, reasoning effort ultra (as requested) |
| Session | `01a24d22-c9d2-72d0-aae5-4c0e3f9e8c49` |
| When | 2026-12-06 20:54:14 to 21:03:53 UTC, exit 0 |
| Scope | the diff from `013910372db1c665b30fba358c8e7b45e01ddc66` to `27be2c3c3197e77c9cd0e29ccd813c10af094246` (this page's commit `9097d8c` lies between them), on two sanitized snapshots in a temporary comparison repository (snapshot commits `e40a76af…` and `c2db397f…`, 187 of 1038 and 189 of 1051 files); 13 changed paths, the 12 of `27be2c3` and the one line of arc42 chapter 7 that `9097d8c` changed. Targeted, not a review of the branch and not a release review. |
| Left out of the snapshots | every `.env` file, this page and the other evidence pages with their pictures, ADR-030, `services/`, the BAG originals, the split's data files, evaluation cases and results, agents' notes. Of `tools/commentary_rag/` the top-level modules and tests are in, with `split/README.md`, `split/freeze_split.py` and `split/test_split_freeze.py`. |
| Input boundary | the brief states what the change is meant to do, item by item, and holds no finding text and no verdict of an earlier review; the snapshots hold none either (searched before the run). The reviewer's 29 commands all ran inside the comparison repository: 28 succeeded and 1 exited with 1. None names an `.env` file or reads a path outside the repository, none reaches the network and none writes a file. 14 of them are scripts of its own, run in memory: 12 in Node on `original-page.ts` and the committed reference crop, 2 in Python on synthetic stand-ins for a Dockerfile and for manifests. `HEAD` and an empty status were the same before and after. |
| Verdict | **none stated.** The output ends with its findings and lacks the verdict line the brief asked for, as the recheck of `0139103` did. With six P1 among them it does not clear the correction, and a review without a final verdict stays outstanding (`.claude/agents/codex-reviewer.md`). It was not run again and nothing was corrected after it: the decision allows one correction and one recheck. |

The reviewer's summary, verbatim: «The published authentic 110-dpi measurements clear the thresholds, but the visual check also accepts a nearly invisible decimal point, an altered digit, and an extra digit painted by a mark. The image checker can miss real overwrites or reject correctly installed manifests, and the live journey can misclassify an import that finishes during navigation.»

Its findings, verbatim (paths shortened; lettered h to v here, to tell them from the fourteen and the seven
above; a link the reviewer set to a line of AGENTS.md is shown as it wrote it):

- **h. [P1] Require visible ink in each character, not just correlation** (`apps/tarifguard/e2e-live/original-page.ts:517-524`). Pearson correlation preserves the shape of a glyph even when its contrast nearly vanishes. In a 726-pixel fixture sampled from the committed crop, reducing the decimal strip to grey levels 209 and 210 left its match at 0.885, above 0.8. `expectAuthenticRow` passed with the tint shown, although the point differed from the paper by only one grey level. Check the contrast of the glyph's ink against its surrounding paper, independently of the other digits.
- **i. [P1] Check the opening that distinguishes a 6 from an 8** (`apps/tarifguard/e2e-live/original-page.ts:525-529`). The replacement-digit controls reject the donor font's entire `8`, but closing the upper loop of the existing `6` takes much less ink. In the calibrated crop fixture, darkening just column 5, row 2 of the first `6` strip from 192 to 105 closed the loop. The digit still scored 0.941 against the 0.92 threshold, and `added` stayed at 0.069 because the reference pixel was not blank. The complete check passed. A control that closes the opening without replacing the rest of the digit would exercise this case.
- **j. [P1] Check for extra characters beside the value with marks shown** (`apps/tarifguard/e2e-live/original-page.ts:451-453`). `added` reads only `shot`, the screenshot with all marks hidden. Copying the last `6` one digit to its right in the marked screenshot made the displayed value read `16.66` while leaving all four strips unchanged. In the calibrated crop fixture the marked word still scored 0.992 and the full check passed. Check the adjacent space in the marked image too, accounting for the expected frame rather than exempting the whole area.
- **k. [P1] Include the first ink row in the marked-glyph check** (`apps/tarifguard/e2e-live/original-page.ts:439-441`). `value_top` starts at the rounded word-box edge, but the first displayed row of digit ink is one row above it. A six-pixel dark bar across just that row of the `1` changes its top without touching `value_top` or any strip. In the calibrated tint-only fixture, even the marked-word score stayed at 0.992 and the check passed. The two-row bar control reaches the checked row and therefore misses this case. Compare the outer row against the expected painted frame instead of skipping it.
- **l. [P1] Retain colour when checking what a mark paints** (`apps/tarifguard/e2e-live/original-page.ts:381-384`). `underMarks` compares luminance only. An opaque amber point, `rgb(255,198,0)`, has luminance 195.82; the console's tinted paper, `rgb(171,201,215)`, has luminance 195.63. A two-pixel-wide amber point on the baseline between `1` and `6` is visibly different in colour, but passed all three marked-strip tests in the crop fixture. Compare colour channels as well as luminance so an equal-brightness mark cannot add punctuation invisibly to the check.
- **m. [P1] Detect added glyphs that do not cross the dark-pixel cutoff** (`apps/tarifguard/e2e-live/original-page.ts:447-453`). On the row's grey paper, a visible character need not contain a pixel darker than `MOST_ADDED`. A 2 × 2 point at grey 175 on paper at 210, between `1` and `6`, scored 0.241 and passed in the calibrated fixture. A light `6` after the value also passed: lighter pixels contribute no positive darkness at all. Check local changes in both directions and distinguish a group of added pixels from the soft edge of an existing glyph.
- **n. [P2] Derive witnessed status from the page's first import response** (`apps/tarifguard/e2e-live/change-analyst-4700.live.spec.ts:112-113`). If `/imports/latest` says `running` before navigation but the job finishes before `ImportPanel`'s initial poll, the panel records the job as finished without calling `onImported`. The page correctly opens the newest comparison. `awaited` is nevertheless true, so the helper refuses to use the picker and fails whenever that import reported an older comparison. Use the status observed by the page, not the earlier preflight request, to choose the helper's mode.
- **o. [P2] Recognize subdirectories installed by an earlier folder COPY** (`tools/commentary_rag/test_analyst_image.py:65-69`). After `COPY data /app/data`, `/app/data/manifests` is already a directory, but `made(place)` records only `/app/data` and its ancestors. A subsequent `COPY over/b.json /app/data/manifests` overwrites `/app/data/manifests/b.json` in Docker. In a synthetic reproduction, `copies` instead recorded a file at `/app/data/manifests` and `misplaced` returned `[]`. Resolve slashless destinations against the contents of prior folder copies; this can be tested with \[synthetic manifests\](AGENTS.md#L9).
- **p. [P2] Invalidate pinned destinations overwritten by COPY --from** (`tools/commentary_rag/test_analyst_image.py:62-64`). A stage copy supplies no evidence that the source is the pinned context file, but it still writes to its destination. After a correct manifest copy, appending `COPY --from=build /tmp/other.json /app/data/manifests/b.json` left `misplaced` returning `[]` in a synthetic check. Record the destination as overwritten even when the source bytes cannot be verified. No held-out input is needed for the \[regression fixture\](AGENTS.md#L9).
- **q. [P2] Apply dockerignore when resolving folder-copy overwrites** (`tools/commentary_rag/test_analyst_image.py:98-103`). If `over/b.json` exists in the checkout but is excluded by `.dockerignore`, `COPY over /app/data/manifests/` cannot overwrite the previously installed `b.json`. `held_at` nevertheless returns `over/b.json` because `exists` checks the checkout. The separate context check only examines pinned names, so the test reports a correctly installed manifest as missing. Resolve folder members against the filtered context; an ignored replacement and an admitted sibling suffice for a \[synthetic test\](AGENTS.md#L9).
- **r. [P2] Use the lock module imported by the image as the root** (`tools/commentary_rag/test_analyst_image.py:115-119`). Copying `holdout.py` a second time to `/archive/tools/commentary_rag/holdout.py` makes `misplaced` report every manifest missing under `/archive`, even when `/app` is complete. Both the build-time import and the runtime `--app-dir` in `deploy/analyst/Dockerfile` use `/app/tools/commentary_rag`; neither reads the archive. Check the active module location rather than requiring manifests beside every copy. This false refusal reproduces with \[stand-in paths\](AGENTS.md#L9).
- **s. [P2] Reject fractional displays outside the measured calibration** (`apps/tarifguard/e2e-live/original-page.ts:499-501`). A page 725.75 CSS pixels wide passes the size guard, and the complete crop check passed at that width. The device-pixel tolerance likewise accepts ratios such as 1.005. These displays are judged by the visual thresholds instead of receiving the promised size refusal. Check the actual CSS width and device pixel ratio with only floating-point error tolerance, not half a CSS pixel and one percent.
- **t. [P2] Limit digit-control edits to the replacement character** (`apps/tarifguard/e2e/original-page-control.spec.ts:195-199`). `putImageData` writes the entire supersampled cell over the native 110-dpi page, not just the replaced character. The calibration table confirms that recomposition alone changes the unchanged first `6`'s score from 0.956 to 0.978. The positive control establishes that the recomposed cell passes, but the negative controls still do not test replacing one digit while preserving every other original pixel. Composite only the replacement rectangle onto the native page.
- **u. [P2] Require the single-pixel control to fail on the residual check** (`apps/tarifguard/e2e/original-page-control.spec.ts:660-661`). The refusal regex matches all three `evenlyTinted` assertions. For example, the documented 2 × 2 white patch leaves the word at 0.901 but drops strip correlation to 0.92. If the intended one-pixel patch grows to that size, this control stays green even with `MOST_CHANGED` removed. Assert that `same` and `kept` pass and require the specific pixel-residual failure.
- **v. [P3] Correct which checks reject the zero substitutions** (`apps/tarifguard/e2e-live/reference/README.md:155-157`). The table gives `added` scores of 0.67 for `10.6` and 0.96 for `16.0`, both above `MOST_ADDED` (0.25). The character strip is the first assertion to fail for those inputs, not the only check that distinguishes them. The distinction matters when using these measurements to decide which guards are necessary.

**Assessment.** None of the fifteen was corrected, and none was reproduced in a browser: the table reads
each against the code of `27be2c3`. I found no false alarm among them.

| Finding | What kind | Read against the code |
|---|---|---|
| h (P1) | the check can pass a page it should refuse | holds by construction: a character's strip is scored by correlation alone, which does not change when the strip's contrast shrinks, and no contrast is asked of a strip (the comment at that place says so). The word's contrast hardly moves when one character fades. Not among the limits the README states. |
| i (P1) | the check can pass a page it should refuse | holds, as a case of a stated limit («a digit altered in part was not tried»). The reviewer tried one: one pixel in the opening of the first «6», 0.941 against the 0.92 asked. That pixel is not blank in the reference, so the rule on added ink does not see it. |
| j (P1) | the check can pass a page it should refuse, with the marks shown | holds by construction and is the limit the README states as «beside the value under the marks»: added ink is read in the screenshot without the marks only. The calibration tried a navy block there and I wrote it down as a limit. A mark in the shape of a digit makes the value read 16.66 as shown, which the acceptance does not allow. |
| k (P1) | the check can pass a page it should refuse, with the marks shown | holds by construction: at this display the first row of the digits' ink (row 69 of the band) lies one row above the value's box, under the frame of the value's own mark. The strips begin at row 71, the top row that is compared is row 70, and the word's box begins at row 70 too: nothing compares row 69 with the marks shown. The README is wrong here: it says the word's fit tells on that row, and the line it gives as the example was painted one row lower. |
| l (P1) | the check can pass a page it should refuse, with the marks shown | holds by construction: the screenshots are reduced to luminance (0.2126 R + 0.7152 G + 0.0722 B) before anything is compared, so a mark of the tinted paper's luminance in another hue changes nothing the check reads. The reviewer's amber computes to 195.8 against 195.6 for the tinted paper. Not among the stated limits (the README states a faint grey mark, not a coloured one). |
| m (P1) | the check can pass a page it should refuse | holds by construction, in both parts. The first is a stated limit, wider than the README shows it (a point of one page-image pixel displayed at 0.17; the reviewer's point of 2 x 2 pixels reads 0.241 against the 0.25 asked). The second is not stated: only pixels darker than the paper count as added ink, so ink lighter than the row's grey paper is not seen at all. |
| n (P2) | false failure in a race | plausible: `awaited` follows the request the test makes before it opens the page, not what the page saw. It needs an import that ends between that request and the page's first poll, on an installation whose newest comparison is not the one the import reports. It rests on `ImportPanel` not reporting a job it first sees finished, which I did not check. It cannot pass a wrong comparison. |
| o (P2) | the static packaging check can pass an image it should refuse | holds by construction: `copies` records a copied folder and the folders above it, not the folders inside it, so a later file copied to `/app/data/manifests` without a slash is taken for a file of that name. The committed Dockerfile has no such line, and the image's own build step (`holdout.lock()`) still stops such a build. |
| p (P2) | the static packaging check can pass an image it should refuse | holds by construction: `copies` skips every `COPY --from`, as its docstring says, and with it what such a line writes over. The same two remarks as for o. |
| q (P2) | false refusal of the static packaging check | holds by construction: `held_at` asks the checkout whether a copied folder holds a file, not the build context that `.dockerignore` leaves. |
| r (P2) | false refusal of the static packaging check | behaves as described, and was chosen: every place the image holds `holdout.py` at is taken for a root (the docstring says so). The reviewer's point is that only the module under `/app` is imported, so an image that also keeps a second copy of the module is refused although it would work. |
| s (P2) | the size refusal is wider than what was measured | holds by construction: the guard accepts 726 CSS pixels give or take 0.5 and a device pixel ratio within 0.01 of 1, while the thresholds were measured at exactly 726.0 and 1 (the sweep steps by 2 pixels). The page of the real run is 726.0 wide. |
| t (P2) | a control changes more than it names | holds, and the README says so: the digit controls write the whole recomposed cell, not the one character (the unchanged first «6» reads 0.978 where the authentic page reads 0.956). Each of the four still fails by the strip of the character that was replaced, and the control that composes the cell without another digit passes. A control that pastes only the character's rectangle would be the cleaner one. |
| u (P2) | a control can pass for another reason than it names | holds by construction: the three assertions under the marks begin with the same words and the control's pattern matches that beginning, so it would also pass on the correlation or on the contrast. The control does not assert that those two hold. On `27be2c3` they do (0.97 and 0.98 alike, 0.80 of the contrast, calibration table), so today it fails on the third. |
| v (P3) | a wrong sentence in the README | holds: for «10.6» and «16.0» the added ink reads 0.67 and 0.96, above 0.25, so the rule on added ink refuses them too. «Only the character's own strip tells» is true for «18.6» and «16.8» (0.22 and 0.15). |

What this means for the seven findings of the first recheck. Each is answered as it was reported: the page or
the input it names failed before `27be2c3` and passes now. The recheck raised nothing against the repairs of b
(the value's own mark) and e (two records of one manifest; its own synthetic run shows the intended results).
It found further cases beside the others: h to m beside a, s beside c, n beside d, o to r beside f and g.

What it means for the acceptance. Findings h to m each describe a page on which a reader could not read «16.6»
and which the check passes: the acceptance «refuses every such page, the marks included» is not met. Three
rounds of review have each found new pages of this kind (three, then two, now six). My reading, not a
measurement: a comparison by correlation within tolerances does not converge on that acceptance, because every
tolerance that lets the authentic page pass also lets some altered page pass. None of the findings says that
the page the real installation displayed is wrong: its scores, its screenshots and the hash stand.

## What was live and what was recorded

| Live on 2026-12-06, real installation `tarifhub-4700` | Not live |
|---|---|
| Provisioning from fresh volumes: the 8 BAG originals fetched by URL and checked by hash, e5, the local model | The controls: mocked Analyst API; their page images are the placeholder or rendered from the local pinned PDF |
| The import of July 2026: 1280 records, the comparison, the index, 174 briefs, 10 calls of the local model | The calibration table: the mocked console with page images rendered from the pinned PDF |
| 4700.00 with «21.6 → 16.6 TP» from the frozen records | The reference crop: rendered once from the local pinned PDF, committed |
| Page 25 rendered by the API from the hash-checked original, displayed by the console, compared by the test | The expected values 21.6 → 16.6 TP: read by hand from the originals on 2026-12-01 |
| The bytes of the PDF behind «Original öffnen», hashed by the test | The pilot suite: offline, synthetic documents and records |
| 6107.35 as the import shows it | The expected duration of the import: the recorded job of 2 December |

Nothing of the replay of 6 December is used, and nothing of the local revision 230c3da. The runs after the
first one read the import stored at 17:27 UTC: they started no import and called no model.

For the second correction one more import of July was started through the API on `tarifhub-4700` (19:41 UTC), to exercise the path of an import that is already running: it reused every stored result and called no model. The live runs of the second correction read the stored import, and its calibration tables are measured on the mocked console, as before.

## Open

Blockers (open review findings, AGENTS.md: open P1 and P2 findings block a merge):

- **The recheck of `27be2c3` stated no verdict and left fifteen findings, h to v above: six P1, eight P2, one
  P3.** None is corrected. The independent review of the 4700.00 checks is outstanding for the second time.
- **The acceptance is not met**: the visual check does not refuse every page on which a reader could not read
  «16.6», with or without the marks (findings h to m). Four of the six lie inside limits the reference's README
  itself states (i, j, k, m), which the acceptance does not allow. What comes next is Erhan's decision: one
  more correction of the same kind, another method (an exact comparison with reference screenshots instead of
  correlation within tolerances), or a narrower acceptance.
- The reference's README at `27be2c3` is wrong in two places: on the row the frame of the value's own mark
  lies on (finding k) and on what refuses «10.6» and «16.0» (finding v). Not corrected, for the same reason.
- Findings a to g of the first recheck are answered as they were reported. The recheck found further cases
  beside a, c, d, f and g (above), and those are open.
- The review of `6603287` is **FAIL** and stays so for that revision.

Not shown by this record:

- None of the fifteen new findings was reproduced in a browser. The assessment reads them against the code.
- The path «an import is already running when the test starts» was exercised with a repeat import of 6
  seconds that reused every stored result. An import that runs its full 20 minutes while the test starts was
  not.
- Of the failure cases of findings 7 to 11 of the first review, a second comparison is now staged on the
  mocked console (the control of finding d). A dropped row, a reversed card and a repinned amendment were not
  staged.
- The outline of the mark (`6603287`) applies to every mark of the viewer; it was looked at on page 25 only.
- One position, one page, one browser and one display size (any other is refused). The reason statuses of the
  local model are not judged here.

State of the work:

- Everything is local on the branch `t4700-real-journey`: seven commits on the base (`27be2c3` the last), this
  page's update after them, and two tags: `change-analyst-4700-real-2026-12-06` on `0139103` and
  `change-analyst-4700-second-fix-2026-12-06-not-reviewed` on `27be2c3`. Both say that the revision is not reviewed.
  Nothing was pushed, PR #87 is unchanged and stays a draft. Landing needs its own release review of the whole
  stack and CI on the pushed revision.
- The live test is not part of CI. CI runs the pilot suite and the two controls that need no original (the
  white page image and the reported comparison); the other 21 controls need the amendment PDF.
- The analyst image of `tarifhub-4700` was built from `39b908a` and holds `liteparse_ocr.py` as it was
  before `0139103`. Nothing there runs that module; a rebuild would bring the image in line.
- `tarifhub-4700` is still running on 127.0.0.1:3301 (Phoenix on 6007) with its own volumes. It now holds two
  import jobs and one comparison. Removing it is Erhan's call. The installation on 3300 was not touched.

### As this page stood before the second correction

Kept as written with `9097d8c`. The list above supersedes it where the two differ.

Blockers (open review findings, AGENTS.md: open P1 and P2 findings block a merge):

- **The recheck's seven findings on `0139103`, a to g above, are open**, one of them P1. The recheck stated
  no verdict, so the independent review of the fix is outstanding. A second fix and a further review need
  Erhan's word: the ticket allowed one of each.
- The review of `6603287` is **FAIL** and stays so for that revision. Its fourteen findings were addressed
  in `0139103`; the recheck of that commit raised a to g against the repairs of findings 1, 3, 5, 10 and 12.

Not shown by this record:

- The path «an import is already running when the test starts» is written and was never exercised: it
  needs a new import.
- The failure cases of findings 7 to 11 (a dropped row, a reversed card, a second comparison, a repinned
  amendment) were not staged.
- The visual check compares pictures and reads no characters. It is calibrated against the pages and marks
  in the tables above. Another digit in place of one of «16.6» was not tried, and the old value «21.6» is
  not read under its mark.
- The outline of the mark (`6603287`) applies to every mark of the viewer; it was looked at on page 25
  only.
- One position, one page, one browser and one viewport. The reason statuses of the local model are not
  judged here.

State of the work:

- Everything is local on the branch `t4700-real-journey`: five commits, this record after them, and the
  tag. Nothing was pushed, PR #87 is unchanged and stays a draft, and nothing of 230c3da is used. Landing
  needs its own release review of the whole stack and CI on the pushed revision.
- The live test is not part of CI. CI runs the pilot suite (with the packaging check and the admission
  guards) and the one control that needs no original; the other five controls need the amendment PDF.
- The analyst image of `tarifhub-4700` was built from `39b908a` and holds `liteparse_ocr.py` as it was
  before `0139103`. Nothing there runs that module; a rebuild would bring the image in line.
- `tarifhub-4700` is still running on 127.0.0.1:3301 (Phoenix on 6007) with its own volumes, so the journey
  can be looked at. Removing it is Erhan's call. The installation on 3300 was not touched.
