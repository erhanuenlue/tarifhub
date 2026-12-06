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
being incomplete themselves, and stated no verdict. They are not fixed, because the ticket allows one
fix: they are listed under [Open](#open) and block a merge. None of them says that the page the real
installation displayed is wrong; they say what the checks would still let through or wrongly refuse.

## Revision

| | |
|---|---|
| Base | `6e973c88eed3bfd491ec862b83a87e91db30f20c`, the head of draft PR #87 (`feat/change-analyst`) |
| Branch | `t4700-real-journey`, local only |
| Commits on the base | `7150e26` (test: the live journey, the visual check, the reference crop, the controls), `5dbf32f` (build: the image runs the lock at build time), `39b908a` (feat: the admission of the two commentaries), `6603287` (fix: the viewer frames a marked word instead of covering it), `0139103` (fix: the checks refuse what the independent review showed them passing, and the OCR diagnostic counts one commentary PDF once) |
| Tested revision | `013910372db1c665b30fba358c8e7b45e01ddc66` (`0139103`, the fifth commit) |
| Tag | `change-analyst-4700-real-2026-12-06` (local, annotated), on the tested revision |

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

## Open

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
