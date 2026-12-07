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
official amendment is the authentic page with 16.6 readable in the row of 4700.00 (at first by a
tolerance-based comparison with a crop of the hash-verified PDF, since `cc1cbf5` by an exact comparison of
the row with two reference screenshots), and that the drawer's link returns the pinned bytes. It
does not judge the local model's reading of the commentary (no reason status is an accuracy measurement), it
covers one position, one page, one browser (Chromium, viewport 1280 x 900), and the live test is not part of
CI: CI runs the controls that need no original. Until `27be2c3` the visual check compared pictures within
tolerances, calibrated against the alterations listed below and against no others; since `cc1cbf5` it
compares the row exactly, on the one renderer the references were made with. Neither reads characters.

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
[The second correction](#the-second-correction-findings-a-to-g).

**The third correction, its recheck, one correction and the targeted recheck (2026-12-06 and 2026-12-07 UTC).**
On Erhan's decision the method was replaced (`cc1cbf5`): the check screenshots the row of 4700.00 with the
console's marks and with them hidden, and accepts the page only when both screenshots equal two reference
screenshots, which Erhan approved as curator, in every channel of every pixel. Its one recheck ended **FAIL**
with fourteen findings (7 P1, 6 P2, 1 P3). One correction (`4ce7325`, `615266a`, `2670383`) reproduced and
answered them, and the journey passes on it against the real installation. The one targeted recheck of that
correction ended **FAIL** again, with nineteen further findings (7 P1, 11 P2, 1 P3). Nothing was corrected
after it within that ticket, which allowed one correction and one recheck. None of the nineteen says that the
page the real installation displayed is wrong. See
[The third correction](#the-third-correction-an-exact-comparison-with-reference-screenshots) and
[The correction after the recheck](#the-correction-after-the-recheck-the-row-as-painted-a-page-at-rest).

**The correction within a stated scope and its recheck (2026-12-07 UTC).** On Erhan's decision the checks now
say what they are for: the console as committed and the installation as provisioned (`tarifhub-4700`), not a
page written to deceive the test and not events between two screenshots. Three of the nineteen findings (R1,
R2, R8) are stated as limits of the reading, each with its reason, and the other sixteen are corrected in one
commit (`c4ac7aa`), each shown red first; the journey passes on it against the real installation. The one
targeted recheck of that scope ended **FAIL**, with twelve further findings (4 P1, 6 P2, 2 P3), all inside the
scope by the reviewer's own labels. Two of the P1 are in the journey's import step and two in the static check
of the analyst image; for the first time none is in the visual check. As the decision says for an open P1,
nothing was corrected after it and the tag for the exact check is not set: the findings are open, they block a
merge, and what comes next is Erhan's decision. None of the twelve says that the page the real installation
displayed is wrong. See [The correction within a stated scope](#the-correction-within-a-stated-scope-three-limits-sixteen-findings) and [Open](#open).

**The last correction round and its recheck (2026-12-07 UTC).** On Erhan's decision the twelve findings were
corrected as reported in one commit (`df3d6ec`), each with the least code that closes it and each shown red
first where a failing run can exist: seven in code, one in its controls and four in a sentence, two of those
(S6, S7) a narrower sentence in place of a change of code. The journey passes on it against the real
installation. The one targeted recheck of the same scope ended **FAIL**, with eight further findings (1 P1,
2 P2, 5 P3), all inside the scope by the reviewer's own labels and all in what this round added or rewrote.
The P1 is a defect the round's own correction put into the mocked API of the controls. The decision makes this
the last round: nothing was corrected after it, the eight are recorded as stated limits here and in the
reference note, the tag for the exact check is not set, and the work stops. None of the eight says that the
page the real installation displayed is wrong. See
[The last correction round](#the-last-correction-round-twelve-findings-corrected) and [Open](#open).

**The correction of T1 to T3 (2026-12-07 UTC).** On Erhan's decision of 09:40 UTC the one P1 and the two P2
of that recheck were then corrected in one commit (`b035b79`), each shown red before green: the mocked API
names, for every comparison, the import that stored it (T1) and lists its imports in the store's order when
the clock goes back (T2), and a control shows that the import step's refusal is read from the record of
imports (T3). By the same decision no review was run on this correction: its tests are the proof, and no
independent reviewer has read it. The five P3 (T4 to T8) stay stated limits, with the two narrowed sentences
of the image check. The journey passes on it against the real installation. No tag is set. See
[The correction of T1 to T3](#the-correction-of-t1-to-t3) and [Open](#open).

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
| Third correction | `cc1cbf5c3a61410d316e6f2b1eeaca2ea5a496e2` (`cc1cbf5`), one commit on `a7a96c5` (this page with the second correction) |
| Correction after its recheck | `4ce7325`, `615266a` and `2670383` on `cc1cbf5`; the rechecked revision is `2670383996ea728d0bccf6993e90da29c780e9b9` |
| Correction within the stated scope | `c4ac7aa5a540a34e22cd664d8cf8b71912d7970e` (`c4ac7aa`), one commit on `f5e0444` (this page with the recheck of `2670383`); the revision of the recheck before the last |
| Last correction round | `df3d6ecae00d21cbe70a81e0b4f9011f55b3a008` (`df3d6ec`), one commit on `f1ba05c` (this page with the recheck of `c4ac7aa`); the revision of the last recheck |
| Correction of T1 to T3 | `b035b79912b5012499bc206c8178f2be5ea7f4db` (`b035b79`), one commit on `5879e40` (this page with the recheck of `df3d6ec`); not reviewed, by Erhan's decision |
| Tag of the exact check | none. Erhan's decisions of 2026-12-07 name `change-analyst-4700-exact-2026-12-06` for a PASS; the recheck of `c4ac7aa` ended FAIL with four P1 inside the stated scope and the recheck of `df3d6ec` with one, so it was not set. The correction of T1 to T3 was not rechecked, so there is no PASS for it either |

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

*Superseded later on 2026-12-06. This section and the tables of scores in the sections after it record the
check as it was until `27be2c3`, a comparison within tolerances. Since `cc1cbf5` the row is compared with two
reference screenshots, pixel for pixel, and none of the thresholds below exists in the code any more: see
[The third correction](#the-third-correction-an-exact-comparison-with-reference-screenshots).*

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

## The third correction: an exact comparison with reference screenshots

Later on 2026-12-06. After the recheck of `27be2c3` Erhan decided (21:16 UTC) that the thresholds are not tuned
again: the visual check passes only when the rendered row of 4700.00 «Auftragstaxe», with the console's
marks visible, is pixel-identical to a curated reference image. A check built that way cannot pass any of the
pages of findings h to m, because none of them is that image. One commit, `cc1cbf5`, on this page as it stood
at `a7a96c5`.

### The method

| | Until `27be2c3` | Since `cc1cbf5` |
|---|---|---|
| What is compared | the top band of the displayed page with a crop of the PDF rendered at 220 dpi and resampled | the row of 4700.00 as displayed, 594 x 22 pixels from (63, 100) of the page image, with two screenshots of that same row |
| How | correlations of luminance by row, word and character, contrast kept, ink added, each against a threshold | every channel of every decoded pixel must be equal. One differing pixel fails, with the count, the columns and rows and the first pixel in the message |
| The marks | scored under the marks, against themselves without the marks | two screenshots, as a person sees the row and with the marks hidden, each against its own reference |
| The display | 726 CSS pixels give or take 0.5, a device pixel ratio within 0.01 of 1 | the recorded renderer exactly, and the page image on whole pixels at exactly 726 x 1026.765625 CSS pixels. Anything else is refused before a pixel is compared |
| Size | `original-page.ts` 718 lines, the folder's note 333 lines | 344 lines (the comparison, a PNG decoder, the repaint check, the hash of the original), the note 90 lines |

Removed with it: the row correlation, the scores of words and characters, the rules on contrast and added ink,
every threshold, the reference band (the crop of the PDF rendered at 220 dpi) with its record, and the
calibration tables of the folder's note. Nothing tracked refers to the two deleted files: a search of the tree
for their name finds nothing at `cc1cbf5`, and this page does not spell it either. The section [The visual check: thresholds and measured scores](#the-visual-check-thresholds-and-measured-scores)
above is the record of the earlier method and no longer describes the code.

`expectAuthenticRow` refuses in this order: a renderer other than the recorded one («this renderer is not the
one the reference screenshots were made with: no pixel is compared and nothing is accepted»), a page displayed
at another size or off the pixel grid, a reference file that is not the file its record names, and then any
differing pixel. The hash of the original behind «Original öffnen (lokal, hash-geprüft)» is checked as before.

### The reference screenshots

| File (`apps/tarifguard/e2e-live/reference/`) | Shows | SHA-256 | Approved by Erhan as curator |
|---|---|---|---|
| `page-25-row-4700-marks-shown.png` | the row with the console's three marks | `ac22e69e9aab2c0874c2d0c1a2814cd48b86eda9044c521c768a6b1e0b92521d` | 22:15 UTC |
| `page-25-row-4700-marks-hidden.png` | the row with the marks hidden | `17e9644286add6d1bfff896e00865c1f43d25a7b54ce9fd4b4b4ca88e61bc8e1` | 21:40 UTC |
| `page-25-row-4700.json` | their record: the source's hash, both hashes above, the renderer, the displayed size, the row | | |

The renderer the record names, and on which alone the check compares:

| | |
|---|---|
| Browser | Chromium 149.0.7827.55 (the build Playwright 1.61.1 pins) |
| Viewport | 1280 x 900 CSS pixels, 1 device pixel a CSS pixel |
| Machine | darwin, arm64 |
| Fonts the page has loaded | Inter, JetBrains Mono |
| Source | the amendment PDF with SHA-256 `ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441` |

The row with the marks and the row without them, each enlarged three times:

![The reference row with the console's marks](../img/change-analyst-4700/11-zeile-referenz-mit-marken.png)

![The reference row with the marks hidden](../img/change-analyst-4700/12-zeile-referenz-ohne-marken.png)

**How they were made.** A run of the journey with `ANALYST_E2E_CANDIDATES` against `tarifhub-4700` writes the row
as displayed to a folder of candidates. The first such run reported a pass, because it had compared the row
with the candidates it had written a moment before. The step was changed before anything was shown to the
curator: a run that writes candidates now always fails («this run checked nothing») and writes over no file.
Erhan compared the candidates with page 25 of the PDF and approved them. His notes: for the first two
(21:40 UTC) «both images show the row 4700.00 / 21.6 struck through / 16.6 / Auftragstaxe / CHIGM completely,
with no placeholder; 16.6 is fully legible and not covered by the marks»; for the row with square frames
(22:15 UTC, see the next section) «shows 4700.00 / 21.6 struck through / 16.6 / Auftragstaxe / CHIGM completely,
no placeholder, 16.6 legible and not covered by the frames».

The references were captured from the installation under test. That they show the authentic page rests on the
curator's comparison and on the positive control: page 25 rendered by pdftoppm on this machine from the pinned
PDF (the same bytes as the page image the API of `tarifhub-4700` serves, SHA-256 `8db6cc13…dafe`, 910 x 1287
pixels) and served through the mocked console gives the two references, pixel for pixel.

### A defect the controls found: two pixels changed after a repaint

The ticket's limit: «If two consecutive renders on the same fingerprint are not pixel-identical, stop and report
before choosing any workaround.» Such a case appeared while the controls for the marks were written, and the
work stopped there (21:57 UTC).

- A freshly opened drawer gave the reference every time: three browser launches and two journeys on 3301, and
  on the mocked console a fresh page twice, the page image served 800 ms and 2500 ms late, a reading two seconds
  after opening, the pointer over the value, and the page scrolled away and back.
- A second reading of the same open page did not. The screenshot without the marks hides the marks and shows
  them again, which repaints them, and the row with the marks then differed from the reference in 2 of 13068
  pixels: columns 11 and 13 of row 7, on the left edge of the frame around «4700.00», by 1 to 4 levels of 255.
  Nothing of «16.6» was involved, and the row without the marks never differed.

Thirty-two times a mark was added to the page and removed again, with one thing about the console's marks
changed at a time:

| The marks drawn | Readings of 32 that differed from the first |
|---|---|
| as the console drew them (tint, frame, corners rounded by 2 pixels) | 31 |
| frame only | 30 |
| tint only | 0 |
| tint and frame with square corners | 0 |

So the cause is the rounded corner of the frame: the browser smooths that curve differently when it repaints
a part of the page than when it paints the page first. Why it does so inside Chromium was not established.
The check never accepted a wrong page because of it. It could refuse the authentic page whenever something
repainted the marks before the row was read.

Erhan's decision (22:01 UTC): square frames, and no pixel exception in the check. One class was removed from
the marks of the page view (`rounded-sm` in `SourceViewer.tsx`; it applies to every mark the viewer draws).
Only the console image of `tarifhub-4700` was rebuilt (`tarifhub-console:t4700`, `30de93d774e0` before,
`1708f4f325bb` since 22:05 UTC, built from the tree that became `cc1cbf5`) and only its console container
was recreated. `tarifhub-analyst:t4700` (`3b3e4775b5bb`), the images of the installation on 3300
(`tarifhub-console:local` `617cb1f1ea52`, `tarifhub-analyst:local` `1fde070b8421`) and its containers, up
since 2 December, were not touched.

Before and after, the left part of the row enlarged eight times:

![The marks with rounded frames, as approved at 21:40 UTC and replaced](../img/change-analyst-4700/13-marken-rund.png)

![The marks with square frames: the reference](../img/change-analyst-4700/14-marken-eckig.png)

What the change did to the screenshot, measured on the two files:

| | Rounded frames | Square frames |
|---|---|---|
| Pixels that are the page as it is without the marks | 11762 | 11752 |
| Pixels of the frame's own colour | 411 | 486 |
| Pixels of the tint over the page (20 % sky) | 794 | 830 |
| Pixels smoothed between those | 101 | 0 |

The two screenshots differ in 111 of 13068 pixels, all in the corners of the three frames (rows 4 to 7 and 14
to 17; columns 11 to 14, 51 to 54, 69 to 72, 90 to 96, 115 to 118). The row without the marks came out byte
for byte as approved, in two captures from the rebuilt installation, so its reference stayed. The square frame
lies wholly outside the word's box, where the inner curve of the rounded one had covered the box's corner
pixels.

The 32 repaints are now a test (`expectSameAfterRepaints`): in the journey on the real installation and as a
control on the mocked console. On rounded frames the control failed (2 of 13068 pixels, columns 11 to 13, row
7, already at the second reading). On square frames both pass: 33 readings in a row are the reference, with
and without the marks.

### The fifteen findings, each against the new check

The six P1 (h to m) were first staged as controls and run in a browser against the check of `a7a96c5`: all
seven controls failed there, which means the old check passed those seven pages. The same seven pass on
`cc1cbf5`: the new check refuses each page. Numbers are pixels of 13068 that differ from the reference, with
the marks and without them.

| Finding | The page or mark staged | With the marks | Without the marks |
|---|---|---|---|
| h (P1) | the decimal point of «16.6» faded to almost the paper's colour | 9 | 9 |
| i (P1) | one pixel of the page image that closes the opening of the first «6» | 4 | 4 |
| j (P1) | a mark in the shape of a digit after the value (it reads 16.66 as shown) | 68 | 0 |
| k (P1) | a dark bar of a mark on the first row of the «1», under the frame of the value's mark | 6 | 0 |
| l (P1) | an amber point of a mark between «1» and «6», as bright as the tinted paper | 2 | 0 |
| m (P1) | a faint point between «1» and «6» on the page (1.6.6) | 9 | 9 |
| m (P1) | one more «6» after the value, lighter than the row's paper (16.66) | 32 | 48 |

Each control also asserts where the difference lies: inside the rectangle it changed and nowhere else, in the
screenshot it names, with the other screenshot equal to its reference where the page itself was left alone.

The other nine:

| Finding | What was done | Shown by |
|---|---|---|
| n (P2) | The journey no longer takes a request made before the page opened for what the page saw. `watchImports` listens to the page's own answers from the import routes and remembers the jobs it saw running; the journey passes that to `expectComparisonOf`. | A control stages the case: an import reported as running before the page opens and finished when the page first asks. The page shows «erledigt», was told of no running job, and with a newer comparison stored it opens that one. Judged by the earlier report the helper fails («does not show the comparison the import reports»), judged by what the page was told it opens the reported comparison. This also confirms what the assessment above had left unchecked: a page that first sees a job finished does not prefer its comparison. A second control: a page that starts an import and sees it end has witnessed it. Both were written first and failed for want of the watcher. |
| o (P2) | A folder that an earlier folder COPY brought with it is a folder of the image, so a file copied to it without a slash goes into it. | On stand-in files the check of `a7a96c5` returned no misplaced manifest for such an overwrite; it now names `b.json`. |
| p (P2) | What a `COPY --from`, an ADD or a wildcard source writes cannot be named by the check, so nothing is taken for pinned at its destination or beneath it. | The old check returned no misplaced manifest when another stage's file was copied over a pinned one; it now names it, and accepts it again once the manifest is copied after. |
| q (P2) | Members of a copied folder count only when the build context admits them, and a file copied by name that the context excludes is not in the image. | The old check reported both manifests missing whatever the context excluded; it now reports only the one the context lets a folder write over. |
| r (P2) | The lock's root is the folder the image's own command names with `--app-dir`. A second copy of the module elsewhere names no root, and an image that does not hold the module where it imports it is refused. | The old check reported every manifest missing once the module was copied to a second place; it now reports none. |
| s (P2) | No tolerance on the display is left: the renderer must equal the record, and the page's CSS size must equal the recorded one exactly. | Controls: the page a quarter of a CSS pixel narrower (725.75) is refused for its size; a viewport one pixel higher is refused for the renderer although every pixel of the row is the reference's; two device pixels a CSS pixel are refused for the renderer. |
| t (P2) | The digit controls copy the one character's rectangle onto the served page image and assert, by comparing the two page images, that no pixel outside it changed. | «18.6» 57 and 63 pixels, «16.8» 55 and 60, «10.6» 50 and 55, «16.0» 54 and 59 (with and without the marks), each inside the character's rectangle. |
| u (P2) | The one-pixel control paints one pixel of blank paper under the value's mark in the reference's own colour, one level off in one channel, and asserts the exact result. | 1 pixel differs with the marks (column 115, row 10) and none without them; the message names that pixel and both colours. |
| k, v (the two sentences of the note) | The folder's note was rewritten without the rules those sentences described. The facts stand in the assessment above: the first row of the digits' ink lies under the frame of the value's own mark, and «10.6» and «16.0» were refused by two rules, not one. The exact comparison has no row it leaves out and no rule a digit could satisfy. | |

The six tests added to `tools/commentary_rag/test_analyst_image.py` use stand-in Dockerfiles, names and context
rules only. The four cases were run once more on the old functions for this page, with these results: o `[]`
(wanted `b.json`), p `[]` (wanted `b.json`), q both manifests (wanted one), r both manifests (wanted none).

The mock of the Analyst API changed in one point for finding n: a job now keeps its ID from its start to its
end, as on the real API. Its two states had been recorded from two different jobs. The eight tests of the
console's own Change Analyst spec pass unchanged.

### The controls

`apps/tarifguard/e2e/original-page-control.spec.ts`, 28 controls, on the console with the mocked Analyst API.
Beside those above:

| Control | Result |
|---|---|
| Positive: page 25 rendered from the pinned PDF, also from a PNG of other bytes | 0 and 0 pixels differ; accepted |
| A white 1 x 1 page image | 11172 pixels differ in each screenshot (the reference is white only below and beside the table); with the pinned original behind the link the page is refused for its size, while the hash passes |
| The decimal point erased (166) | 9 and 9 |
| The value's own mark not painted, its neighbours painted | 350 with the marks, 0 without |
| No mark painted | 1316 with the marks, 0 without |
| A mark that paints the reference over a page without its decimal point | 0 with the marks, 9 without: the second screenshot refuses it |
| The page rendered with twice as many pixels (1820 x 2574), displayed at the same size | 1654 and 1719 |
| The comparison itself | one channel of one pixel by one level, opacity alone, and a picture of another size are each counted |
| The reference files | each is the file its record names, and the browser's own decoder reads the same pixels from it as the test's |
| The browser build | the installed Chromium is the one of the record. This one runs in CI and fails on a Playwright update until new references are approved |

Without the pinned PDF, as CI runs them, 5 of the 28 run (the comparison, the files, the browser build, the
white placeholder) and 23 are skipped by name. With it, on this machine, all 28 pass.

### What the exact check does not do

- It holds on one renderer. On any other machine, browser build, viewport or device pixel ratio the journey is
  refused, with a message that says so. It is run by hand and is not part of CI.
- It compares one row of 594 x 22 pixels. The earlier check also compared the page's header «Ausgabe vom
  1. Juli 2026» and the column heads; the exact check does not. That the page is page 25 of the amendment rests
  on the drawer's «Seite 25 von 210» and on the hash of the original, as before.
- It reads no characters. It accepts one picture of the row and refuses every other, an authentic page drawn
  differently included.
- The record does not tell a headless browser from a headed one, nor the version of the operating system. The
  references were made headless; a headed run was not tried. Such a difference could only refuse a page.
- Thirty-two repaints are a sample, not a proof that nothing on the row can be drawn differently.

### Live runs on the exact check

All against `tarifhub-4700` on 127.0.0.1:3301: the real Analyst API and the real originals. No test started an
import and no model was called.

| Run (UTC) | What | Result |
|---|---|---|
| 21:34 | the journey against the first references (rounded frames) | 2 passed |
| 22:05 | two capturing runs on the rebuilt console | each failed by design after writing candidates; the two captures are byte-identical |
| 22:06 | the journey twice against the square-frame reference, in two browser launches | 2 passed each; the page, the row with the marks and the row without them byte-identical between the runs |
| 22:06 | the journey with the repaint test | 3 passed in 8.2 s; 32 of 32 repaints left the row the reference |
| 22:22 | the same on the committed tree `cc1cbf5` | 3 passed in 7.3 s; 32 of 32 |

The last run's record: the comparison on screen is `ba88b315d10f…`, the one the import `imp-20261206T194139Z-2d27cfc8`
reports; the page image is displayed at 726 x 1026.765625 CSS pixels; the bytes behind the drawer's link hash to
`ea19b151…8441` (1 836 367 bytes, `application/pdf`, status 200); 6107.35 stays «zu prüfen» with the sentence of
section 4.1.

### Checks on `cc1cbf5`

| Check | Result | Run on |
|---|---|---|
| Pilot suite (`tools/commentary_rag`, offline) | 1913 passed, 0 skipped, 0 failed, 0 errors; 58 of 58 test files collected (JUnit); 11 of them the image check's | the tree committed as `cc1cbf5` |
| Ruff on `tools/commentary_rag` | clean | the same |
| Console `npm run lint`, `npm run build` | lint clean, build green | the same |
| Console unit tests | 81 passed in 10 files (JUnit) | the same |
| Console browser tests with the pinned PDF | 41 tests: 40 passed, 1 skipped (the screenshot capture for the documentation). Among them the 28 controls of the visual check and the 3 of the reported comparison | the same, on the references' renderer |
| Console browser tests without the PDF, as CI runs them | 17 passed, 24 skipped by name (23 controls that need the PDF, and the screenshot capture) | the same |
| Live test on 127.0.0.1:3301 | 3 passed in 7.3 s | `cc1cbf5` |
| `mkdocs build --strict`, `python3 tools/cas_check.py --ci` | both 0 | with this page |
| Freeze line | no path under `versioning/` or `audit/`, no migration, no boundary test among the 351 paths the stack changes against `main` (`c77c91a`), nor among this page's paths | the path lists |
| Admission, manifests, holdout, split, `services/` | untouched: none of the 14 paths of `cc1cbf5` lies there | the diff's path list |

No `.env` file was read, the sealed holdout and the split's contents were not opened, the one paid model call
was the review below, nothing was pushed, PR #87 is unchanged, and the installation on 3300 was not touched.

### The recheck of `cc1cbf5`

One recheck of the exact check, as the ticket asks.

| | |
|---|---|
| Tool | codex-cli 0.171.0, `codex review` as `.claude/agents/codex-reviewer.md` gives it, sandbox read-only, approval never, memories off |
| Model and effort, as the run reported them | gpt-6.2-astra, reasoning effort ultra (as requested) |
| Session | `01a24d75-8838-7021-adfd-28598f290758` |
| When | 2026-12-06 22:24:37 to 22:33:06 UTC, exit 0 |
| Scope | the diff from `a7a96c5a36604a70cc4cc281fc047242f2615efa` to `cc1cbf5c3a61410d316e6f2b1eeaca2ea5a496e2`, on two sanitized snapshots in a temporary comparison repository (snapshot commits `70ac348c…` and `b60cf3fc…`, 189 of 1051 and 190 of 1052 files); 14 changed paths. Targeted, not a review of the branch and not a release review. |
| Left out of the snapshots | the same as for the recheck of `27be2c3` above |
| Input boundary | the brief states what the change is meant to do, item by item, and holds no finding text and no verdict of an earlier review. The reviewer's 22 commands all ran inside the comparison repository and all succeeded. None reads an `.env` file (one search names them only to leave them out), none reads a path outside the repository, none reaches the network and none writes a file. 5 of them are scripts of its own, run in memory: 4 in Node (one a calculation of coordinates, three on `original-page.ts` and the committed references) and 1 in Python on the image check with stand-ins. `HEAD` and an empty status were the same before and after. |
| Verdict | **FAIL**, stated as the brief asks: at the head of the summary and as the last line |

The reviewer's summary, verbatim: «Both committed PNG hashes matched, `git diff --check` passed, and all ten image-check stand-in functions passed in isolation. Read-only probes nevertheless reproduced a zero-difference result for 1,896 changed alpha values and two false passes for misplaced manifests. The live journey and full suites were not run under the no-write, no-network review constraints; no excluded data was used.»

Its findings, verbatim (paths shortened; numbered 1 to 14 here; a link the reviewer set to a line of AGENTS.md
is shown as it wrote it):

- **1. [P1] Decode or reject RGB transparency before comparing pixels** (`apps/tarifguard/e2e-live/original-page.ts:311-314`). `decodePng` accepts 8-bit RGB but ignores its optional `tRNS` chunk, leaving every pixel opaque. In memory, I added a valid `tRNS` chunk to the committed marks-hidden PNG that made its 1,896 white pixels transparent. `difference` returned `{ pixels: 0, within: null, first: "none" }`. Such a reading passes the pixel check despite differing in opacity.
- **2. [P1] Validate that the record identifies two distinct curated views** (`apps/tarifguard/e2e-live/original-page.ts:212-215`). If `images.marks_shown` is accidentally copied from `images.marks_hidden`, a drawer with three unpainted marks passes: the helper verifies the hidden file's hash twice and compares both screenshots to it, even if the curated shown file is missing. The record can also omit or change `source_sha256` and `row_css` without affecting acceptance. Validate the two distinct image entries and bind the source and crop to `AMENDMENT_SHA256` and `ROW` when reading the record.
- **3. [P1] Capture the marked row without suppressing visible animations** (`apps/tarifguard/e2e-live/original-page.ts:99-103`). Both screenshots use `animations: "disabled"`. For example, an overlay covering the value while fading to zero opacity is fast-forwarded to its transparent end state for capture. Both PNGs can then match while the user sees an obscured value. The previous `uncovered` check rejected an element over the value; the replacement neither captures it as displayed nor refuses an active animation affecting the row.
- **4. [P1] Reject a page change between the two row captures** (`apps/tarifguard/e2e-live/original-page.ts:99-104`). The image and geometry are sampled once, but nothing checks that the drawer remains in that state across the two screenshots. Start with the control's erased decimal covered by a mark painting the shown reference; after the first capture, replace it with the authentic image and unpainted marks. The shown capture from the first state and hidden capture from the second both match, although neither state passes both checks. Detect image, mark or layout changes during the pair and discard that reading.
- **5. [P1] Exclude ignored directories when inferring COPY destinations** (`tools/commentary_rag/test_analyst_image.py:78-84`). `brought()` consults the checkout but not `Dockerfile.dockerignore`. In a synthetic case, `COPY skeleton /app/data` copied an admitted sibling but excluded `skeleton/manifests`; a subsequent `COPY data/manifests/b.json /app/data/manifests` therefore created a file named `manifests`, not a directory containing `b.json`. `misplaced` returned `[]`. Directory inference must use what actually entered the build context, including any admitted descendants.
- **6. [P1] Recognize tabs between Dockerfile instructions and arguments** (`tools/commentary_rag/test_analyst_image.py:51-53`). `partition(" ")` no longer recognizes a tab after `COPY`, although the previous tokenizer did. In a synthetic Dockerfile I appended `COPY\tover.json /app/data/manifests/b.json` with a literal tab after `COPY`. Docker would overwrite the pinned file, but `_last_stage` did not recognize the instruction and `misplaced` returned `[]`. Split the keyword from its arguments on Dockerfile whitespace.
- **7. [P1] Distinguish initial import reads from completion polls** (`apps/tarifguard/e2e-live/reported-comparison.ts:15-19`). A `running` response is not equivalent to the transition that calls `onImported`. With the console's development Strict Mode, two mount polls can return `running(J)` and then `done(J)`: `ImportPanel.tsx:46-53` records the latter as already finished without calling `onImported`, but `sawRunning(J)` returns true. Conversely, an interval started for job A can first see job B already done and call `onImported(B)` at lines 59-65; the watcher returns false and the test selects B itself, masking a broken automatic switch. The witness needs to distinguish those completion paths, not just retain running IDs.
- **8. [P2] Verify that each repaint probe actually painted its mark** (`apps/tarifguard/e2e-live/original-page.ts:201-204`). The reading with the added mark is discarded, and taking it also hides and restores every mark before the probe is removed. If the appended fourth mark is not painted, all 32 unchanged post-removal images still pass; a full repaint from the hide/restore can also repair damage before it is inspected. Capture the shown state alone while the probe is present, verify that it changed the intended location, then remove it and check the restored views.
- **9. [P2] Identify the browser platform rather than the test runner** (`apps/tarifguard/e2e-live/original-page.ts:105-111`). `os.platform()` and `os.arch()` describe the Node process, not the browser that drew the screenshot. An x64 Node process under Rosetta driving native arm64 Chromium reports `x64` and refuses the recorded renderer; a Darwin arm64 runner driving a remote browser gives that browser the runner's platform instead. Obtain the platform and architecture from the browser or explicitly enforce a matching local launch.
- **10. [P2] Check loaded fonts before running renderer-specific controls** (`apps/tarifguard/e2e/original-page-control.spec.ts:77-81`). On Darwin arm64 with the pinned browser and PDF but no access to Google Fonts, `app/globals.css` uses fallback fonts. `onTheReferenceRenderer` still runs the pixel controls because it checks only the build, OS and architecture. They then fail the renderer assertion rather than being skipped by name as documented. Check the page's loaded font families before treating the machine as eligible, while keeping the live acceptance fail-closed.
- **11. [P2] Pin decoded page pixels rather than the PNG encoding** (`apps/tarifguard/e2e/original-page-control.spec.ts:103-107`). `page25` rejects the pinned PDF's rendering before opening the drawer if the PNG's file hash differs. A different lossless compression or IDAT split produces different bytes with identical pixels on the recorded browser. The positive control even demonstrates that equivalent encoding later, but cannot reach it when `pdftoppm` produces one. If a rendering pin is needed for the controls, hash its dimensions and decoded channels.
- **12. [P2] Start the witnessed control with a different comparison selected** (`apps/tarifguard/e2e/reported-comparison-control.spec.ts:90-93`). After the preceding controls, the mock already lists `NEW_KEY` first and every later import reports that same key. The final assertion therefore passes even if `onImported` never switches comparisons. Run alone against a fresh mock, the control instead waits for `import-again`, which does not exist yet (`"nicht importiert"` also matches line 91). Seed the state explicitly and assert a different key is visible before starting the import, so disabling the automatic switch makes this regression test fail (\[AGENTS.md:135\](AGENTS.md#L135)).
- **13. [P2] Prove that the no-marks control removed all three marks** (`apps/tarifguard/e2e/original-page-control.spec.ts:601-602`). Allowing the entire row as the difference rectangle means that removing just one mark satisfies `expectRefused`: the shown capture differs somewhere and the hidden capture still matches. It also allows unrelated damage outside the marks. In this control the shown capture should equal the curated hidden view pixel for pixel, which checks both that all marks disappeared and that nothing else changed.
- **14. [P3] Place the one-level tint control on blank tinted paper** (`apps/tarifguard/e2e/original-page-control.spec.ts:572-576`). At page coordinate `(178, 110)`, the committed hidden reference is RGB `(243, 32, 36)` and the shown reference is `(197, 58, 75)`: this is digit ink, not the blank tinted paper described by the control. The test does verify a one-level change, but on the wrong surface. Choose a pixel whose hidden value equals `PAPER` and assert that precondition.

**Assessment.** Seven P1, six P2, one P3. Each was reproduced on `cc1cbf5` before anything was changed, as a test
that passes while the defect is there, with one exception: the first half of finding 7. I found no false alarm
among the others.

## The correction after the recheck: the row as painted, a page at rest

2026-12-06 and 2026-12-07 (UTC). The ticket allows one correction of demonstrated defects and one targeted
recheck. Three commits on `cc1cbf5`: `4ce7325` (the correction), `615266a` (four more cases of the Docker
check, found by reading it once more before the recheck) and `2670383` (one comment). The two reference
screenshots are unchanged, and no tolerance, score or threshold was introduced.

### The fourteen findings: reproduced first, then corrected

| Finding | Reproduced on `cc1cbf5` | What was done | Shown now by |
|---|---|---|---|
| 1 (P1) | the marks-hidden reference with a part that declares white transparent compares as the reference: 0 pixels differ | A PNG is read whole or not at all (`decodePng`): 8-bit RGB or RGBA, not interlaced, the header first and once, the checksum of every part, only the header, the pixel density, the pixels and the end, the pixel parts one after the other, nothing after the end, every pixel there. Everything else throws. | a control that refuses 20 files (a transparent colour, gamma, colour space, chromaticities, a colour profile, further frames, a damaged part, bytes after the end, a file that breaks off, no end, no signature, two headers, pixel parts split by another part, 16 bits, a palette, grey, interlaced, missing pixels) and the two accepted ones (a pixel density, two pixel parts in a row); and a control in which the browser shows the forged file with as many transparent pixels as it has white ones while the comparison refuses to read it |
| 2 (P1) | with a record that names the marks-hidden file twice, a row whose marks are not painted is accepted | `record` reads only a record of this check: the pinned original, this row, the two fixed file names, two different hashes. The two files must also show two different rows. | nine forged record folders, each refused for a reading of the authentic row and for one without marks; a control that pins the two hashes Erhan approved and the 1316 pixels in which the two references differ |
| 3 (P1) | twice: a cover over the value that fades to transparent is accepted, and so is a cover that is transparent by its own style and held opaque by an endless animation | The row is screenshot as the browser paints it (`animations: "allow"`, the caret as it is). An animation in effect before the first screenshot or after the last makes the reading unsettled, and an unsettled reading is refused. | two controls: the cover is in the screenshot, and the page is refused as not at rest |
| 4 (P1) | a page that changes between the screenshots is accepted | Three screenshots: with the marks, without them, with them again. The document is watched for changes meanwhile, the page is asked for its state before and after, and the third screenshot must be the first. | a control: a page that covers the value once the reading's stylesheet is removed gives the reference in both screenshots and is refused for the change of the document and for the third screenshot |
| 5 (P1) | on stand-ins the check finds nothing misplaced where Docker's image lacks `b.json` | A folder COPY brings only the folders the build context holds. Where the rules exclude a folder and admit anything again, the check does not know and names nothing at that place. | a test, with what Docker built for each case (below) |
| 6 (P1) | the same for a tab after `COPY` | The Dockerfile's lines are read as Docker's reader reads them (below). | a test |
| 7 (P1), first half | **not reproduced.** Two answers to one page load, «running» then «done»: the page had seen the import running, switched to its comparison, and the watcher's «witnessed» was right. In three page loads on the development console (Strict Mode on) the panel asked for the latest import once each. | The watcher is gone (see the second half). | |
| 7 (P1), second half | a page that follows its own import hears of another one when that is done, switches unasked, and the watcher says «not witnessed» | The journey decides by what it did, not by what went over the wire (`importOnThePage`). It waits until no import runs, then opens the page. The import is the one its own click was answered with, or the one at rest before the page opened. The page must show that job, and at the end the installation's latest import must be that job and at rest. | five controls, each on an installation of its own |
| 8 (P2) | 32 of 32 repaints pass with a probe mark that is never painted | With the mark on the page the row is screenshot once and must be the reference with exactly the mark's rectangle in the mark's colour. Then the mark is removed and the row is read in full. | a control: probes with `display: none`, `visibility: hidden`, `opacity: 0` and a displacing transform are each refused, and the page is accepted afterwards |
| 9 (P2) | the renderer follows what the test process says of itself | The system and the processor are the browser's own words: its user-agent client hints, asked in a context of its own. | a control: the reading says macOS, arm, 64 while `os.platform` and `os.arch` are stubbed to other words |
| 10 (P2) | with the fonts blocked a pixel control is not skipped and fails on the renderer | The controls that compare pixels ask for the console's fonts too and are skipped by name without them. | a control: without its fonts the console is another renderer, the check refuses it and names the reason |
| 11 (P2) | page 25 with the same pixels in a file of other bytes is refused as not the pinned file | The control pins the page's size and the SHA-256 of its decoded pixels (910 x 1287, `260df9bc…126e`). | the positive control passes from the pdftoppm file and from a PNG of other bytes |
| 12 (P2) | twice: alone on a fresh mock the control waits 30 seconds for a button that is not there; and with the console's switch disabled (`onImported` never called) all three controls of `cc1cbf5` pass | Each control makes its own installation. The control of a page that starts an import stores a newer comparison first, so a page that does not switch shows the wrong one. | with the switch disabled the control fails («the page does not show the comparison the import reports») and the other four pass; each of controls 2 to 5 also passes alone on a fresh mock. The console was restored afterwards and is unchanged. |
| 13 (P2) | with one mark of three unpainted the expectation of the no-marks control is met | The no-marks control asserts the count (1316 pixels) and that the row equals the marks-hidden reference in every pixel. The one-mark control asserts that every pixel that is not the reference's is the marks-hidden reference's. | the two controls |
| 14 (P3) | the control's pixel lies on the value's ink | The control paints at (159, 110) and asserts its precondition: paper (189, 214, 238) without the marks, the tint (154, 204, 237) with them. | the control |

A detail of finding 9 that the correction met on the way. Inside Playwright Test every context a test makes
inherits the project's device descriptor, whose user agent names Windows, and Playwright derives the client
hints from a user agent that is set. A page of a test's own context therefore says «Windows» and «x86» on
this Mac. `platformOf` asks in a context whose user agent is explicitly unset, and the control holds the two
against each other.

### The Docker check: each rule built on Docker first

Findings 5 and 6 had one cause: the check read the Dockerfile and the rules of the build context by rules
of its own. So each form was built on Docker before the check was changed (BuildKit, an image from scratch
for every case, exported and listed; three series of builds, the last two of 16 and 15 cases), and the check
now reads as Docker does or refuses.

| What Docker does, as built | The check at `cc1cbf5` | Now |
|---|---|---|
| A tab or a form feed after the keyword, and a keyword in small letters, are a COPY | no COPY read | read |
| A backslash followed by blanks, a backslash before a carriage return, and a comment or an empty line inside a continued instruction: the instruction goes on. Two backslashes: it ends | ended the instruction and read the swallowed line as an instruction | joined as Docker joins |
| The lines of a here-document are no instructions | read a COPY inside | refused |
| A variable in a destination is replaced by its value | taken as written | refused, like quotes, a backslash and a JSON list in COPY, ADD and WORKDIR |
| `--parents` keeps the source's folders under the destination | flag ignored | such a COPY names no bytes, like `--from` and `--exclude` |
| A rule of the build context written `./x`, `/x/` or with blanks after it excludes `x`; a line is a comment only where `#` is its first character | not matched | read as Docker reads them |
| A rule with a character class excludes | not matched | refused |
| A folder the context excludes is no folder of the image, also when only a sibling is admitted again. It is one when it is not excluded itself, when a member at any depth is admitted again, or when it is admitted by name | a folder whenever the checkout holds it | as built; where the check cannot tell, it names nothing |
| Two sources copied to a destination without a slash that is no folder become that one file, the last of them | both taken for held in a folder (also at `4ce7325`) | written one after the other (`615266a`) |
| The words of an instruction part at blanks, tabs, vertical tabs, form feeds and carriage returns; a no-break space parts nothing | parted at a no-break space too (also at `4ce7325`) | an instruction with a character outside printable ASCII is refused (`615266a`) |
| A rule with a form feed or a lone carriage return inside fails the build | ended the rule there (also at `4ce7325`) | refused (`615266a`) |
| `**/b.json` excludes `b.json` at every depth, `data/**/b.json` also `data/b.json`, `?.json` one character of one name | as now | confirmed; `**` inside a name is refused |

Ten of these cases were first run on the functions of `cc1cbf5`: in all ten the check found no manifest
misplaced where Docker's image lacks one. Six new tests fail on the reading code of `cc1cbf5`, and four more
on that of `4ce7325` (a fifth fails there only because the wording of a refusal changed); all 21 tests of the file pass now, on stand-in Dockerfiles, names and rules, and the
committed `deploy/analyst/Dockerfile` with its ignore file passes. A CMD in shell form is refused since
`615266a`, because a shell reads it when the image starts.

### What the corrected checks do not do

- A screenshot is of one moment. What the page shows between two screenshots, or at another time, no reading
  says. A page that changes without a change of the document and without an animation in effect before or
  after (an animated image, a canvas, a script that acts in between) is seen only if a screenshot falls on it.
- The record and the two reference files are protected by the review of the repository. The check catches a
  record that is inconsistent; a control pins the two approved hashes.
- That `platformOf` names the browser's system rests on the explicit unset of the user agent.
- On `tarifhub-4700` the edition of July 2026 is imported, so the live runs take the path «the page starts no
  import». The path with a click is exercised on the mocked console only.
- The Docker check does not read what a RUN does, what the base image brings, or who may read a file. It is a
  static check beside the image's own build step, which runs the lock.

### Live runs on the corrected checks

Against `tarifhub-4700` on 127.0.0.1:3301, the real Analyst API and the real originals. No import was started
and no model was called.

| Run (UTC) | What | Result |
|---|---|---|
| 2026-12-06 23:48 | the journey with the repaint test, on the tree committed as `4ce7325` | 3 passed in 8.5 s; 32 of 32 repaints |
| 2026-12-07 00:09 | the same on the committed tree `2670383` | 3 passed in 7.9 s; 32 of 32 repaints, none differing |

The last run's record: the page started no import (`started_by_this_page: false`) and shows the import
`imp-20261206T194139Z-2d27cfc8` at rest; the comparison on screen is `ba88b315d10f…`, the one that import reports;
the reading names nothing unsettled; the renderer is Chromium 149.0.7827.55 on macOS, arm, 64 bits; the page image
is displayed at 726 x 1026.765625 CSS pixels at (533, 208); the bytes behind the drawer's link hash to
`ea19b151…8441` (1 836 367 bytes, status 200); 6107.35 stays «zu prüfen». No two readings of the row on the same
renderer differed in any run of this correction.

### Checks on `2670383`

All run on the committed tree `2670383` (the working tree held only this page, ADR-030 and four pictures beside
it).

| Check | Result |
|---|---|
| Pilot suite (`tools/commentary_rag`, offline) | 1923 passed, 0 skipped, 0 failed, 0 errors; 58 of 58 test files collected (JUnit); 21 of the tests the image check's |
| Ruff on `tools/commentary_rag` | clean |
| Console type check of the tests (`e2e/`, `e2e-live/`, the Playwright configurations) | 0 errors |
| Console `npm run lint`, `npm run build` | lint clean, build green |
| Console unit tests | 81 passed in 10 files (JUnit) |
| Console browser tests with the pinned PDF | 52 tests: 51 passed, 1 skipped (the screenshot capture for the documentation). Among them the 37 controls of the visual check and the 5 of the import step |
| Console browser tests without the PDF, as CI runs them | 24 passed, 28 skipped by name (27 controls that need the PDF and the references' renderer, and the screenshot capture). 10 of the 37 controls of the visual check run there |
| Live test on 127.0.0.1:3301 | 3 passed in 7.9 s |
| `mkdocs build --strict`, `python3 tools/cas_check.py --ci` | both 0, with this page |
| Freeze line | no path under `versioning/` or `audit/`, no migration, no boundary test among the 345 paths the stack changes against `main` (`c77c91a`), nor among the 8 paths of this correction |
| Admission, manifests, holdout, split, `services/` | untouched: the 8 paths are 7 test files and fixtures of the console and `tools/commentary_rag/test_analyst_image.py` |

No `.env` file was read, the sealed holdout and the split's contents were not opened, the one paid model call was
the targeted recheck below, nothing was pushed, PR #87 is unchanged, and the installation on 3300 was
not touched.

### The targeted recheck of `2670383`

One recheck, as the ticket allows, and no correction after it.

| | |
|---|---|
| Tool | codex-cli 0.171.0, `codex review` as `.claude/agents/codex-reviewer.md` gives it, sandbox read-only, approval never, memories off |
| Model and effort, as the run reported them | gpt-6.2-astra, reasoning effort ultra (as requested) |
| Session | `01a24dce-9a7a-7f91-bd53-27992a78cb07` |
| When | 2026-12-07 00:01:54 to 00:10:04 UTC, exit 0 |
| Scope | the diff from `cc1cbf5c3a61410d316e6f2b1eeaca2ea5a496e2` to `2670383996ea728d0bccf6993e90da29c780e9b9` (the three commits of the correction), on two sanitized snapshots in a temporary comparison repository (snapshot commits `0be60552…` and `d269aceb…`, 190 of 1052 files each); 8 changed paths. Targeted, not a review of the branch and not a release review. |
| Left out of the snapshots | the same as for the recheck of `27be2c3` above |
| Input boundary | the brief states what the change is meant to do, item by item, and holds no finding text and no verdict of an earlier review; the added lines of the diff were searched for such words before the run. The reviewer's 23 commands all ran inside the comparison repository: 22 succeeded and 1 exited with 2 (a search over a file pattern). None reads an `.env` file (three name them only to leave them out, two search for the word), none reads a path outside the repository, none reaches the network, runs Docker or writes a file. 3 are scripts of its own, run in memory: 1 in Node, 2 in Python. `HEAD` and an empty status were the same before and after. |
| Verdict | **FAIL**, stated as the brief asks: at the head of the summary and as the last line |

The reviewer's summary, verbatim: «The reference hashes and 1,316 differing pixels checked out, and all 32 probe rectangles are in bounds and change the expected picture, but the visual reading can accept different page states and the import check can miss a competing job. Read-only, in-memory checks reproduced the PNG and line-loading failures; the committed Docker inputs parsed and the synthetic image controls passed. Playwright, the live journey, Docker and the full project suites were not run under the read-only, no-network scope, so BuildKit behavior was assessed statically; the working tree remained clean.»

Its findings, verbatim (paths shortened; numbered R1 to R19 here, to tell them from the fourteen above; a link
the reviewer set to a line of AGENTS.md is shown as it wrote it):

- **R1. [P1] Hide only the marks without exposing a page-wide CSS switch** (`apps/tarifguard/e2e-live/original-page.ts:205-207`). Appending `hide` changes more than mark visibility: an existing CSS selector such as `html:has(> style)` can restyle the row for the middle screenshot without producing another mutation record. For example, the missing-decimal control can have a mark paint the approved shown row and a separate layer show the correct underlying row only while the root stylesheet exists. All three screenshots then match and `unsettled` is empty, although hiding only the marks would expose the missing decimal. The capture override needs to target the actual mark elements without giving page CSS this switch.
- **R2. [P1] Detect animations that start and finish during the reading** (`apps/tarifguard/e2e-live/original-page.ts:224-227`). `before.animations` and `after.animations` are endpoint samples. A short Web Animation on an existing cover can paint over the value between screenshots and finish before `after`, without changing a DOM node. If the three captures miss that frame, the row passes as at rest even though a person could see the cover during the reading. This is distinct from a script acting after the reading. Observe animation activity throughout the interval, or narrow the claim to what the samples establish.
- **R3. [P1] Detect imports completed before the page's own POST** (`apps/tarifguard/e2e-live/reported-comparison.ts:95-99`). If another client starts and finishes an import after the editions list loads but before this page clicks its still-visible button, the page can successfully start a second import. The final `/latest` then names the page's job, and the check passes: it never compares `before` with the history preceding `started`. The BFF already exposes `GET /api/analyst/imports`; checking the intervening job IDs would detect the extra import, including one completed during `beforeStart`.
- **R4. [P1] Settle the panel's initial import poll before clicking** (`apps/tarifguard/e2e-live/reported-comparison.ts:63-66`). A visible editions list does not mean `ImportPanel`'s independent mount-time `/imports/latest` request has settled. On a fast repeat import, the POST can display the job running and the delayed mount request can then return that same job finished. The mount handler (`ImportPanel.tsx:46-52`) sets `finished.current` without calling `onImported`; all the job/status assertions pass and `startedHere` is true, but the page never requests the reported comparison. Establish that the initial poll has been applied before starting the job.
- **R5. [P1] Preserve raw line endings at the Docker checker entry point** (`tools/commentary_rag/test_analyst_image.py:71-71`). The new parser distinguishes LF from a lone CR, but the test entry point uses `Path.read_text()` for both files. Python translates lone CR to LF before this parser sees it. I confirmed in memory that a synthetic `RUN echo checking` followed by a lone CR and a `COPY` on the same physical line reports the manifest missing with the literal input, but held after the entry point's text-mode conversion. Read bytes and decode without newline translation, and exercise that loading path in the line-ending controls.
- **R6. [P1] Resolve linked COPY destinations independently of prior layers** (`tools/commentary_rag/test_analyst_image.py:193-196`). `--link` is not placement-neutral: BuildKit constructs the copy layer against an empty destination and links it onto the previous state. For a directory made only by an earlier `WORKDIR /app/data/manifests`, the checker places `COPY --link data/manifests/b.json /app/data/manifests` inside that directory. The independent copy layer instead names `/app/data/manifests` as the file destination; it does not put `b.json` beneath it. Treat slashless linked destinations separately or refuse them when their interpretation depends on an earlier layer.
- **R7. [P1] Validate reference filenames before the controls open them** (`apps/tarifguard/e2e/original-page-control.spec.ts:210-211`). The new forged-record control first calls `SHOTS.map(referenceFile)` and only later calls `expectAuthenticRow`, which validates the filenames. A malformed record pointing outside `reference/` therefore causes a read of the named file before the control rejects the record. This matters for the repository's sealed-input boundary, which applies before running helpers, not just before accepting a result (\[AGENTS.md:9\](./AGENTS.md#L9)). Read the two fixed fixture names when staging controls rather than using unchecked record paths.
- **R8. [P2] Exempt only the two stylesheet mutations the reader made** (`apps/tarifguard/e2e-live/original-page.ts:214-216`). This filter exempts every insertion or removal of `hide`, regardless of its parent, direction or count. A page-side style manager that moves the node from the document root into `head` generates an extra removal and insertion, both ignored. The stylesheet can remain effective for the middle screenshot, so the check returns an empty `unsettled` despite the page having changed the observed document. Match the expected insertion and removal at `document.documentElement` exactly once each.
- **R9. [P2] Validate the structure of allowed PNG chunks** (`apps/tarifguard/e2e-live/original-page.ts:529-534`). A valid CRC establishes integrity, not that a chunk is legal. I confirmed that `decodePng` accepts a zero-width image, an `IEND` carrying a payload, and a one-byte `pHYs` after `IDAT`. These are not valid PNGs, yet the decoder returns pixels rather than refusing the file. Check positive dimensions, the required empty `IEND`, and `pHYs` length, unit, uniqueness and placement before `IDAT`.
- **R10. [P2] Require the inflater to consume the entire IDAT stream** (`apps/tarifguard/e2e-live/original-page.ts:538-541`). `inflateSync` stops at the end of the first zlib stream. I appended bytes inside a synthetic `IDAT` and recomputed its CRC; the decoder returned the original 1 × 1 picture. The decompressed length check still passes because it measures output, not consumed input. Check the compressed byte count consumed as well as the number of scanline bytes produced.
- **R11. [P2] Refuse failed status requests instead of treating them as idle** (`apps/tarifguard/e2e-live/reported-comparison.ts:21-22`). A 502 or 503 from the BFF has a JSON problem body with a numeric `status`. `latestImport` returns that body as an `ImportJob`, and `importAtRest` immediately considers it at rest because the status is not `"running"`. A transient failure before a successful click therefore lets the journey proceed without ever establishing its idle precondition. Only interpret a successful job response or the documented no-job 404.
- **R12. [P2] Open the follow-up controls after establishing the import is idle** (`apps/tarifguard/e2e-live/change-analyst-4700.live.spec.ts:178-180`). Both follow-up tests navigate before `importAtRest` but then assume the page opened after the import. If the page loads the old comparison list and another import subsequently finishes while the helper waits, the returned job can name a new key that the already-open page never fetched. `expectComparisonOf(..., false)` then fails on a healthy installation. The repaint test repeats this ordering at lines 236-240. Use the same idle-before-navigation and job-identity check at both sites.
- **R13. [P2] Test the browser platform on a cache miss against a browser oracle** (`apps/tarifguard/e2e/original-page-control.spec.ts:915-920`). The expected platform comes from Node, so a native arm64 Chromium launched by an x64 Node process under translation fails this control even when `platformOf` is correct. Conversely, earlier controls can populate the browser-keyed cache before `os` is stubbed, so a cached host-derived answer can pass. Exercise a fresh browser or cache entry under the stub and compare its answer with independently obtained browser hints.
- **R14. [P2] Isolate the missing-font mismatch in its negative control** (`apps/tarifguard/e2e/original-page-control.spec.ts:947-950`). On Linux CI, this reading differs from the recorded renderer in platform as well as fonts. The control still gets the expected renderer error if `expectAuthenticRow` stops comparing fonts altogether. Checking that `loadedFonts` returns an empty list proves detection, not rejection for that reason. Test the rejection with an otherwise authentic reference reading whose only changed renderer field is `fonts`.
- **R15. [P2] Assert finished poll contents rather than an exact request count** (`apps/tarifguard/e2e/reported-comparison-control.spec.ts:78-80`). Two mount polls that both report the finished job satisfy the claimed behavior, but `toEqual(["done"])` fails. The mocked console runs `next dev` with `reactStrictMode: true`, and `ImportPanel` polls from a mount effect. The async response listener also does not synchronize completion of every `response.json()` with this assertion. Await the observed responses and require at least one finished response and no running response for the job.
- **R16. [P2] Stage the competing import after the first job finishes** (`apps/tarifguard/e2e/reported-comparison-control.spec.ts:124-126`). This control posts the competing job before allowing the page's first status poll. The mock accepts it because its POST unconditionally increments `state.imports`; the real `analyst_store.start_job` rejects a second running import with 409. The reachable race is that the first job finishes on the server, then another starts before the page observes completion. Stage that sequence and assert the other job's terminal status as well as its ID; the current final ID assertion can pass while it is still running.
- **R17. [P2] Match COPY flag names exactly** (`tools/commentary_rag/test_analyst_image.py:195-195`). `flag.startswith(_PLAIN_FLAGS)` treats any flag beginning with `--link` as a known flag. I confirmed that replacing a stand-in manifest COPY with `COPY --linkother ...` still reports both manifests held. That is neither the supported `--link` option nor a flag whose destination the checker may trust. Match the option name before `=` exactly and validate supported boolean forms.
- **R18. [P2] Validate instruction characters before stripping leading whitespace** (`tools/commentary_rag/test_analyst_image.py:82-85`). Python's unqualified `lstrip()` removes characters beyond Docker's specified blanks before the ASCII assertion can see them. I confirmed that an instruction prefixed with U+001F is returned as an ordinary `COPY`, contrary to the promised refusal. The controls insert unsupported characters inside operands but not at the start of an instruction. Strip only supported leading blanks, then validate the remaining instruction.
- **R19. [P3] Distinguish parent traversal from a name beginning with two dots** (`tools/commentary_rag/test_analyst_image.py:346-348`). A build-context rule such as `..cache` names a file inside the context, but `pattern.startswith("..")` rejects it as traversal and fails the manifest test even when no pinned input is affected. Test for a `..` path component rather than a two-character prefix.

**Assessment.** Seven P1, eleven P2, one P3. None was corrected within that ticket, which allowed one correction
and one recheck; an open P1 after the recheck was Erhan's to decide. The table reads each finding against the code
of `2670383`. Five were also tried afterwards without changing anything: R5, R6, R17 and R18 by five builds on Docker and
one call of Python, R16 by reading the store. None was staged in a browser. I found no false alarm among them.

| Finding | What kind | Read against the code |
|---|---|---|
| R1 (P1) | the second screenshot can be made to show what is not under the marks, by a page built against the reading | holds by construction. The reading hides the marks by a stylesheet it appends to the root element, and a rule of the page such as `html:has(> style)` applies while that stylesheet is there, with no change of the document and no animation. With a mark that paints the approved row over a page without its decimal point, and a layer that shows the correct row only while the stylesheet exists, all three screenshots are the references. The row a person sees with the marks shown is then the reference picture, pixel for pixel; what the second screenshot is for, telling the page from a mark that paints it, is defeated. The console as committed has no such rule. |
| R2 (P1) | something shown between two screenshots is not seen | holds by construction. Animations are asked before the first screenshot and after the last. One that a script starts after the first question and that ends before the second changes no node and is in neither answer; if no screenshot falls on it, the reading is of a page at rest. The folder's note says such a thing is seen «only if it acts while the row is read», which promises more than the samples establish: that sentence is wrong as written. |
| R3 (P1) | an import beside the journey is not noticed | holds by construction. An import that another client starts and ends between the wait for rest and the page's own click is not noticed: at the end the latest import is the page's own. The job the step returns is still the one the page started and followed, so nothing the journey asserts of the page is wrong. The helper's sentence «any other import that ran beside the journey fails it» is wrong as written. |
| R4 (P1) | false refusal in a race | holds by construction (`ImportPanel.tsx`, lines 46 to 53). The panel asks for the latest import when it mounts, and the step waits for the list of editions, not for that answer. If the answer arrives after the page's own import has started and finished, the panel takes the job for one it never followed and does not switch; the step returns `startedHere: true`, and the next assertion fails unless that comparison is on screen anyway. It cannot pass a wrong comparison, because that assertion is of what is on screen. It needs the answer to the mount request to take longer than the whole import. |
| R5 (P1) | the Docker check reads another file than Docker | confirmed. `Path.read_text()` turns a lone carriage return into a line feed before the reader sees it (tried on a file with one), while Docker keeps it inside the line (built with a LABEL before the carriage return: Docker read the COPY after it as part of the LABEL and failed the build). The reader's tests pass strings and do not go through that entry point. The committed Dockerfile and its ignore file hold no carriage return. |
| R6 (P1) | the Docker check places a file where Docker does not | confirmed on Docker: after `WORKDIR /out/dir`, `COPY --link b.json /out/dir` gives a file `/out/dir`, where the same line without `--link` gives `/out/dir/b.json`. The check takes `--link` for a flag that changes no place. I had built it only with a destination that ends in a slash, so the docstring's sentence that the reading was observed on Docker does not cover this case. The committed Dockerfile uses no `--link`. |
| R7 (P1) | a control opens a file before the record that names it is checked | holds by construction (`original-page-control.spec.ts:211`): the controls read the two reference files by the names the committed record gives, and those names are checked only later, inside the check. With the committed record they are the two fixed names in a folder of test fixtures. A record that names a path outside the folder would have to be committed first; the control would then open that file. |
| R8 (P2) | the reading's own stylesheet is left out too generously | holds by construction: every record that only adds or removes that node is skipped, wherever it happens. By itself it changes no pixel; it belongs with R1. |
| R9 (P2) | the PNG reader accepts files that are no valid PNG | holds by construction (a width of 0, an end part with content, a pixel density of any length or after the pixels). No such file was shown to be one picture for the reader and another for a viewer; the references are pinned by hash and the screenshots are Playwright's. |
| R10 (P2) | bytes after the packed pixels are not noticed | holds by construction. The same remark as for R9. |
| R11 (P2) | a failed status request is taken for rest | holds by construction: every answer but 404 is read as a job, and a problem's `status` is not «running». A journey could open its page without knowing that no import runs. |
| R12 (P2) | false refusal in a race | holds, read in the live spec: the two later tests open the page and wait for rest afterwards. An import that ends in between leaves the page with a list that lacks its comparison. It cannot pass a wrong comparison. |
| R13 (P2) | a control proves less than its title | holds: the expected words come from Node, and earlier controls have cached the browser's answer before `os` is stubbed. That `platformOf` does not ask the process follows from its code, which no longer imports `node:os`, and not from this control. |
| R14 (P2) | a control proves less than its title where it runs in CI | holds: on another system than the references' the reading differs in the platform too, so the refusal is not shown to be for the fonts. On the references' machine it is. |
| R15 (P2) | a control may fail without a defect | plausible, not observed: the control asks for exactly one answer «done». In three page loads on the development console the panel asked once each. |
| R16 (P2) | a control stages what the real API refuses | confirmed in `analyst_store.start_job`: a second import is refused while one runs. The control starts one beside the page's running import, which only the mock allows. The sequence the real API allows (the page's import ends, another starts before the page hears of it) is not staged. |
| R17 (P2) | the Docker check accepts a flag that is none | confirmed, and Docker fails such a build («unknown flag: --linkother»), so no image comes of it. |
| R18 (P2) | the Docker check reads what it says it refuses | confirmed: a control character before the keyword is stripped before the check for such characters. Docker fails that build («unknown instruction»). |
| R19 (P3) | false refusal | holds: a rule for a name that begins with two dots is taken for one that leaves the context. |

What this means for the fourteen findings of the recheck of `cc1cbf5`. Each is answered as it was reported.
The targeted recheck raised nothing against the repairs of 8 (it found the 32 probe rectangles in bounds and
effective), 11, 13 and 14, and it confirmed the two reference hashes and their 1316 differing pixels. It found
further cases beside the others: R1, R2 and R8 beside 3 and 4, R9 and R10 beside 1, R7 beside 2, R3, R4, R11,
R12, R15 and R16 beside 7 and 12, R13 beside 9, R14 beside 10, and R5, R6 and R17 to R19 in the Docker check
(5 and 6), R6 and R17 in the reading of flags that this correction wrote.

What it means for the acceptance. On the console as committed and on the real installation the row is the
reference in every pixel, with the marks and without them, in every run. R1 and R2 describe pages built
against the reading: a stylesheet rule keyed on the reading's own stylesheet, and a script that animates
between two screenshots. The check as it stands cannot exclude either, and the acceptance («passes only when
the rendered row, with the console's marks visible, is pixel-identical to the reference») is met for the row
as screenshot and not shown for such a page between the screenshots. Five rounds of review have each found
further ways past the checks (fourteen, seven, fifteen, fourteen and nineteen findings). My reading, not a
measurement: with the exact comparison the findings have moved from pages a tolerance lets through to pages
that act on the test itself, and a check that reads screenshots of a live page cannot close that class by one
more correction of the same kind. Which way to go was Erhan's decision. He took it on 2026-12-07 (06:15 UTC),
and what followed is in [The correction within a stated scope](#the-correction-within-a-stated-scope-three-limits-sixteen-findings).

## The correction within a stated scope: three limits, sixteen findings

Erhan's decision of 2026-12-07 (06:15 UTC), in his words: «State what the check is for, correct the rest,
recheck that scope. Scope: "the console as committed and the installation as provisioned (tarifhub-4700), not a
page written to deceive the test and not events between two screenshots." Record R1, R2 and R8 as stated limits
in the reference note and the evidence page, with the reason. Correct the other sixteen findings, red before
green, in one local commit. For the Docker image check, do not imitate Docker: refuse every Dockerfile form the
committed file does not use. Fix the three sentences that claim more than the code shows (R2, R3, R6). Then one
targeted Codex recheck of exactly that scope (gpt-6.2-astra at ultra, read-only) with a verdict line, and update
the evidence page. If a P1 inside the stated scope is still open afterwards, stop and report. Tag
change-analyst-4700-exact-2026-12-06 only on a PASS. No push, no change to PR #87, 3300 untouched.»

The correction is one local commit, `c4ac7aa` (8 paths: 7 test files and fixtures of the console and
`tools/commentary_rag/test_analyst_image.py`). No console source and no service changes.

### The scope and the three stated limits

The scope stands in the folder's note (`apps/tarifguard/e2e-live/reference/README.md`, «What the check is for,
and its limits») and at the head of `e2e-live/original-page.ts`. Three findings of the recheck of `2670383`
lie outside it. They are limits of the check, stated and not corrected:

| Finding | The limit | The reason it is a limit and not a defect of the check |
|---|---|---|
| R1 (P1) | A page whose own stylesheet answers to the stylesheet the reading appends to hide the marks (a rule such as `html:has(> style)`) can show another row for the second screenshot alone. | The reading can hide the marks only by changing the page, and a page can be written to answer to any such change. That is a page written to deceive the test. The console as committed has no such rule (below). |
| R2 (P1) | What begins and ends between two screenshots is not seen: the animations are asked for before the first screenshot and after the last. | A screenshot is of one moment, and the reading does not film the page. Events between two screenshots are outside the scope in so many words. |
| R8 (P2) | A change of the document that adds or removes nothing but the reading's own stylesheet is taken for the reading's own, wherever it happens and however often. | The reading has to leave its own stylesheet out of the changes it reports, and a page that moves that very node is a page written against the reading. By itself the node changes no pixel; the limit belongs with R1. |

On the console as committed the reading stands without them. Searched on 2026-12-07: the sources under
`app/`, `components/`, `lib/` and the Tailwind configuration hold no selector on a `style` element and no
`:has()` rule; the stylesheets of the production build (`.next/static/css/*.css`) hold no `:has(`; and the
sources hold no `createElement(`, `.head`, `appendChild`, `insertBefore`, `adoptedStyleSheets` or
`styleSheets`, so no script of the console moves a stylesheet. A change to the console that adds one of these
is a change to review against the note.

### The sixteen findings: shown red first, then corrected

«Red» is one of three things here, and the table says which. A control or a test that fails on the code of
`2670383` and passes now. A reproduction that runs the code of `2670383` and prints its wrong answer, then
the same staging on the corrected code. Or, where the finding is that a control proves less than its title
and no failing run can exist (R13, R14), a mutation run: the correction is taken out of the helper, and the
control must fail. That last reading of «red» is mine; I stated it in the Inbox thread before the work
(06:17 UTC). All logs are UTC-stamped, in the session's scratch folder (`fix2/red`, `fix2/green`, `fix2/mut`).

| Finding | Shown red (2026-12-07 UTC) | The correction | Green |
|---|---|---|---|
| R3 (P1), an import beside the journey is not noticed | 06:43, the new control on the helper of `2670383`: another client's import that starts and ends before the page's own click, and the step passes | At its end the step reads the installation's record of imports (`GET /api/analyst/imports`): the jobs newer than the one that was its latest before the page opened must be exactly the page's own import, or none where the page started none. Otherwise «another import ran beside this journey» | 06:46, 9 of 9 controls of the import step |
| R4 (P1), a late answer to the page's opening request | 06:43, the new control on the helper of `2670383`: the answer to what the page asks as it opens is held back, the journey clicks before it arrives, and the page does not show its own import's comparison | The step opens its page on an installation at rest and waits until every request the page has made for the latest import is answered in full before anything is clicked | 06:46, the same run |
| R11 (P2), a failed status request is taken for rest | 06:43, the new control on the helper of `2670383`: a 502 is read as an answer | `latestImport` returns nothing only for 404 «Kein Import», a job only for 200 with a job, and fails on every other answer (staged: 502, 503, 500, a foreign 404, a 200 without a job) | 06:46, the same run |
| R12 (P2), the two later tests open the page before they wait | 06:45, a reproduction: the order of `2670383` (open the page, then wait for rest) refuses a healthy installation. The new control itself cannot run on the old helper, which lacks the function it calls | `openAfterTheImport`: wait for rest, then open, then require that no import was recorded beside the page. The two later tests of the live journey use it | 06:46, the same run |
| R15 (P2), a control that asks for exactly one answer | Not observed: on the mocked console the page asked once. 06:45, staged instead: a page that asks twice and is told «done» both times fails the expectation of `2670383` | The control collects every answer, requires at least one, and requires that all of them say «done» | 06:46, the same run |
| R16 (P2), a control stages what the real API refuses | 06:40, the control of `2670383` on a mock that refuses a second import while one runs, as the real API does: 1 failed, 4 passed | The mock answers a second start with 409 «Import läuft bereits» and lists every job newest first. The control is restaged on what the real API allows: the second start is refused, the page's import ends, another starts before the page has heard of it | 06:46, the same run |
| R5 (P1), a lone carriage return | 06:34, the check of `2670383` answers «held» for a file in which Docker reads the COPY as part of the line before it | The files are read from their bytes, and any character other than printable ASCII and a line feed is refused by name | 06:35, refused; 07:07, 17 of 17 tests of the image check |
| R6 (P1), `COPY --link` to a destination without a slash | 06:34, «held» where Docker writes a file in place of the folder | Every flag of a COPY is refused: the committed Dockerfile copies without one | 06:35, refused; 07:07 |
| R17 (P2), a flag that is none (`--linkother`) | 06:34, «held» | The same refusal | 06:35, refused; 07:07 |
| R18 (P2), a control character before a keyword | 06:34, «held» | The same reading from bytes as for R5 | 06:35, refused; 07:07 |
| R19 (P3), a rule for a name that begins with two dots | 06:34, refused as «not a path inside the context» | A rule is refused where `.` or `..` is a whole name of it; a name that only begins with two dots is a name of the context | 06:35, held; 07:07 |
| R7 (P1), a control opens the file a record names | 06:50, the loading as written at `2670383`, given a record that names `../../playwright.config.ts`, opened 2313 bytes of that file | The two file names are the check's own (`REFERENCE_FILES`): the check and its controls open a reference under these names alone. A new control forges a record that names a file elsewhere and requires the refusal and that the file was not opened | 06:56, 38 of 38 controls of the visual check, with the pinned PDF |
| R9 (P2), parts that are no valid PNG | 06:50, the reader of `2670383` read 8 of 8 such files (no width, no height, an end that holds a byte, a pixel density of one byte before and after the pixels, in a unit PNG does not have, stated twice, after the pixels) | Each is refused by name. A pixel density is read once, before the pixels, nine bytes long, in unit 0 or 1 | 06:50, 0 of 8 read; 06:56 |
| R10 (P2), bytes after the packed pixels | 06:50, the reader of `2670383` read 3 of 3 (bytes in the same part, a second packed stream, bytes in a part of their own) | The unpacking reports how many bytes it took, and that must be the length of all pixel parts together | 06:50, 0 of 3 read; 06:56 |
| R13 (P2), the renderer control proves less than its title | Mutation, 06:51 and 07:00: with the system taken from the test process, the control of `2670383` passes when another control has asked before it. Its other half (a translated Node) cannot occur on this machine and was simulated: where the process says x64 and the browser arm, the old control fails on a correct helper | The control launches a browser of its own, makes `node:os` name another system, and holds the check's answer against what that browser tells the control itself (its user agent over a browser-level session, its client hints on a page) | 07:00, the new control fails under the mutation alone and after another control, and passes on the corrected helper |
| R14 (P2), the font control proves less where CI runs it | Mutation, 07:00: with the fonts not compared, the control of `2670383` passes on a renderer that differs otherwise (a viewport one pixel wider, standing in for CI's other system) and fails only on the references' renderer | The control first refuses a reading that is the references' in everything but the fonts it names, staged from the record and the reference files, so it is the same on every machine | 07:00, the new control fails under the mutation |

Counted from the logs: the reproduction of 06:50 read 11 of 11 invalid files on the reader of `2670383` and 0
of 11 on the corrected one. The new tests of the image check, run at 06:34 on the functions of `2670383`:
8 failed, 8 passed.

**The mutation runs, and one that was not as expected.** Each correction of the visual check was taken out of
the corrected helper in turn (the file named by the record, six kinds of PNG part, the bytes after the pixels,
the platform, the fonts) and the controls were run against each mutant. The first pass (06:58) ended with 15
runs, 1 not as expected: the new renderer control passed under the platform mutant when another control had
run before it. I looked for the cause before going on. It was in the mutant, not in the control: the mutant
read `node:os` through a dynamic import, whose copy of the module is made at first use, before the control
changes `os`, so that mutant never answered from the changed process. A second pass (07:00) with a mutant
that reads the module object the control changes ended with 16 runs, 0 not as expected. What the control
reaches is therefore narrower than its first title said, and its title and comment now say so: it shows that
the check does not answer from `node:os` as the process has it at the time of the call; a copy of those
functions taken earlier is not reached by it.

**One addition beyond the nineteen.** Reading the corrected image check again I found a case the review had
not named: a path of the checkout that is a link, or lies beneath one, was followed, so the check would have
read what the link points to and not what the build copies. Red at 07:07:26 (the new test on the check before
the change did not raise), green at 07:07:40. A link in the checkout is now refused by name.

**The three sentences.** The note's sentence on what is seen «while the row is read» (R2) now says that the
animations are asked for before the first screenshot and after the last, and that between two screenshots the
reading knows only what the document's changes and the next screenshot tell it. The helper's sentence on
other imports (R3) now says that an import the installation records beside the page's own fails the step, and
that one which starts after the step has read the record is not seen by it. The image check's docstring (R6)
no longer says that its reading of COPY was observed on Docker: it says that the check does not read a
Dockerfile as Docker does, lists the forms it reads, and names the one thing seen on built images (a rule
that matches a folder holds for what is in it).

**The image check, as Erhan asked for it.** It no longer imitates Docker. It reads the forms the committed
`deploy/analyst/Dockerfile` and `Dockerfile.dockerignore` are written in and refuses every other form with a
message that names it. Among the refused: a COPY with any flag; a destination that is not absolute; a
variable, a wildcard, quotes or a JSON list in a COPY; a file copied to a destination without a slash at its
end; a keyword the committed file does not use (ADD among them) or one in small letters; a here-document; a
parser directive other than the committed one; a character outside printable ASCII; a stage that does not
begin with an image pinned by digest and a name; two COPY that write to one place; and a link in the
checkout. A Dockerfile or an ignore file that needs another form fails the check on purpose, until the form
is added with a test of its own. The committed Dockerfile is unchanged. The check has 17 tests where it had
21: the cases that imitated Docker are replaced by cases of refusal.

### Checks on `c4ac7aa`

The gates ran on the staged tree `c2d5d1af18160acb77fd44068cf2b54311deb40c`, which is the tree of the commit
(`git rev-parse c4ac7aa^{tree}`).

| Check | Result |
|---|---|
| Pilot suite (`tools/commentary_rag`, offline), ended 07:11 UTC | 1919 passed, 0 skipped, 0 failed, 0 errors; 58 of 58 test files collected (JUnit); 17 of the tests the image check's |
| Ruff on `tools/commentary_rag` | clean |
| Console type check of the tests (`e2e/`, `e2e-live/`, the Playwright configurations) | 0 errors |
| Console `npm run lint`, `npm run build` | lint clean, build green |
| Console unit tests | 81 passed in 10 files |
| Console browser tests with the pinned PDF | 57 tests: 56 passed, 1 skipped (the screenshot capture for the documentation), 0 failed (JUnit). Among them the 38 controls of the visual check and the 9 of the import step |
| Console browser tests without the PDF, as CI runs them | 29 passed, 28 skipped by name (27 controls that need the PDF and the references' renderer, and the screenshot capture). 11 of the 38 controls of the visual check and all 9 of the import step run there |
| Live test on 127.0.0.1:3301 | 3 passed, twice (below) |
| `mkdocs build --strict`, `python3 tools/cas_check.py --ci` | both 0, with this page |
| Freeze line | no path under `versioning/` or `audit/`, no migration, no boundary test among the 8 paths of this correction |
| Admission, manifests, holdout, split, `services/`, the console's sources | untouched |

### Live runs on `c4ac7aa`

Against `tarifhub-4700` on 127.0.0.1:3301, the real Analyst API and the real originals. No import was started
and no model was called.

| Run (UTC) | What | Result |
|---|---|---|
| 2026-12-07 07:17 | the journey with the repaint test, on the staged tree | 3 passed in 7.3 s |
| 2026-12-07 07:47 | the same on the committed tree `c4ac7aa`, with its run record | 3 passed in 8.5 s; 32 of 32 repaints, none differing |

The installation's record of imports was read before the first run (07:17:10) and after it (07:42:44): the
same two jobs, `imp-20261206T194139Z-2d27cfc8` and `imp-20261206T171035Z-f9001054`, both done. The second run's
record: the page started no import (`started_by_this_page: false`) and shows the import
`imp-20261206T194139Z-2d27cfc8` at rest; the comparison on screen is `ba88b315d10f…`, the one that import
reports; the reading names nothing unsettled; the renderer is Chromium 149.0.7827.55 on macOS, arm, 64 bits,
with Inter and JetBrains Mono loaded; the page image is displayed at 726 x 1026.765625 CSS pixels at (533, 208);
the bytes behind the drawer's link hash to `ea19b151…8441` (1 836 367 bytes, status 200); 6107.35 stays
«zu prüfen». No two readings of the row on the same renderer differed in any run of this correction.

### The targeted recheck of `c4ac7aa`

One recheck of exactly the stated scope, as the decision asks, and no correction after it.

| | |
|---|---|
| Tool | codex-cli 0.171.0, `codex review` as `.claude/agents/codex-reviewer.md` gives it, sandbox read-only, approval never, memories off |
| Model and effort, as the run reported them | gpt-6.2-astra, reasoning effort ultra (as requested) |
| Session | `01a24f77-2d3d-7f22-a434-bc489d893a37` |
| When | 2026-12-07 07:45:39 to 07:52:27 UTC, exit 0 |
| Scope | the diff from `2670383996ea728d0bccf6993e90da29c780e9b9` to `c4ac7aa5a540a34e22cd664d8cf8b71912d7970e`, on two sanitized snapshots in a temporary comparison repository (snapshot commits `5fffef5e…` and `e212d00a…`, 190 of 1052 and 190 of 1056 files); 8 changed paths, the 8 of the correction. Targeted, not a review of the branch and not a release review. |
| Left out of the snapshots | the same as for the recheck of `27be2c3` above, this page and ADR-030 among it |
| What the brief says | the scope in Erhan's words and the three stated limits; that every finding is to be labelled inside or outside that scope and that the verdict counts the findings inside alone (FAIL where one of them is a P1); and what the change is meant to do, item by item. It holds no finding text and no verdict of an earlier review; the added lines of the diff were searched for such words before the run. |
| Input boundary | The reviewer's 20 commands all ran inside the comparison repository and all succeeded. None reads an `.env` file (two name the pattern only to leave such files out, one searches a `.gitignore` for the word), none reads a path outside the repository, none reaches the network, runs Docker or writes a file. Two are scripts of its own, run in memory: one in Node, and one in Python that executes the image check's functions with a stand-in for the lock's module. A third, a Node script handed over as a here-document, did not run: the read-only sandbox refused its temporary file. `HEAD` and an empty status were the same before and after, in the comparison repository and in the working tree. |
| Verdict | **FAIL**, stated as the brief asks: at the head of the summary and as the last line |

The reviewer's summary, verbatim: «The import step can accept a failed panel response or malformed job as evidence of rest, and the static image check can certify an absent manifest. `git diff --check` passed, synthetic read-only probes confirmed the image-check examples, and Node 22 confirmed the intended `engine.bytesWritten` behavior; browser, Docker and full test suites were not run under the review constraints.»

Its findings, verbatim (paths shortened; numbered S1 to S12 here, to tell them from the nineteen above; «INSIDE»
is the reviewer's own label for a finding inside the stated scope, and it gave that label to all twelve; a link
the reviewer set to a line of AGENTS.md is shown as it wrote it):

- **S1. [P1] Validate the panel's initial import response, not just its completion** (`apps/tarifguard/e2e-live/reported-comparison.ts:88-92`). INSIDE: the committed proxy can return a transient 502 to the panel after the reviewer's own request received a genuine 404 «Kein Import». A 502 response can finish normally, `ImportPanel` swallows the error, and its initially absent job panel satisfies `toHaveCount(0)`. If the API recovers before the click, the journey can pass despite treating the failed request as confirmation that there was no import. Validate the status and body of each mount response against the baseline before accepting the panel state.
- **S2. [P1] Reject unknown job statuses before declaring the installation at rest** (`apps/tarifguard/e2e-live/reported-comparison.ts:25-28`). INSIDE: a 200 response of `{"job_id":"x","status":"unknown"}` passes `asJob`, and `importAtRest` immediately returns it because the status is not `running`. The same malformed record passes the final history check. This is the invalid-answer case the new control is meant to distinguish from rest; its malformed fixture only tests a missing ID. Require a nonempty identity and one of the job states documented by `analyst_api.ImportJob`, including the valid terminal states `failed` and `interrupted`.
- **S3. [P1] Require a regular source file before counting a manifest as held** (`tools/commentary_rag/test_analyst_image.py:294-299`). INSIDE: `held_at` checks no filesystem metadata for a file named directly by COPY, and checks only `exists()` for a folder member. In a read-only probe, `misplaced(STAND_IN, PINNED)` returned `[]` although neither stand-in JSON file existed. With a folder COPY, a directory named `b.json` likewise counts as the manifest: Docker can copy the directory, but the lock cannot read manifest bytes from it. Check regular-file status in both branches and stage the positive control with actual synthetic files, as prescribed by \[AGENTS.md:9\](./AGENTS.md#L9).
- **S4. [P1] Check the exact spelling of paths copied from a macOS checkout** (`tools/commentary_rag/test_analyst_image.py:77-80`). INSIDE: on a case-insensitive checkout, `_in_checkout` accepts the requested spelling even when the directory entry has another name. With `COPY data /app/data`, an admitted `B.json` satisfies the host lookup for pinned `b.json`; `held_at` returns the requested lowercase name, but the Linux image contains only `B.json`. I confirmed that this checkout resolves a case-altered lookup for `holdout.py`. Compare each component with the actual directory-entry name rather than relying on host path resolution.
- **S5. [P2] Distinguish pixel density from pixel aspect ratio** (`apps/tarifguard/e2e-live/original-page.ts:551-555`). INSIDE: the new pHYs check accepts unequal X and Y densities, such as 1000 and 2000 with unit 0. That valid chunk specifies non-square pixels. A viewer honoring the aspect ratio can display a differently proportioned row, while `difference` reports zero against the same samples with square pixels. The committed controls use equal densities in both accepted fixtures. Either restrict the accepted densities to the square-pixel form these renderers produce, or narrow the README's claim to sample equality rather than viewer presentation.
- **S6. [P2] Validate restricted COPY forms before discarding earlier stages** (`tools/commentary_rag/test_analyst_image.py:185-192`). INSIDE: a pinned first stage containing `COPY --link anything /tmp/` followed by a valid final stage passes `misplaced`. `_instructions` recognizes the keyword, but `_last_stage` discards that instruction before `copies` checks the flag. Ignoring the earlier stage's output is correct; accepting its forbidden syntax contradicts the new contract that a flagged COPY anywhere is refused. Validate forms per stage, or explicitly limit that guarantee to the final stage.
- **S7. [P2] Apply the stated link restriction to copied folder members** (`tools/commentary_rag/test_analyst_image.py:19-22`). INSIDE: with the committed folder COPY and ignore rules, an additional `tools/commentary_rag/helper.py` symlink is an admitted copied path. The check examines the COPY source directory and the particular member `holdout.py`, never `helper.py`, so it accepts that checkout despite promising to refuse copied links. Either check admitted entries using metadata without following links, or state that only COPY operands and paths queried for the lock and manifests are checked.
- **S8. [P2] Reject an app directory too shallow for the lock's root lookup** (`tools/commentary_rag/test_analyst_image.py:273-276`). INSIDE: an accepted command with `--app-dir /pilot`, the module copied to `/pilot/holdout.py`, and the manifests copied under `/data/manifests/` returns no misplaced manifests. The check's two `dirname` calls saturate at `/`, but the actual `holdout.py` evaluates `HERE.parents[1]`; `/pilot` has only one parent, so the module raises `IndexError` before reading any manifest. Require two actual ancestors when validating the command's folder.
- **S9. [P2] Give each mocked import a consistent identity and creation time** (`apps/tarifguard/tests/mock-analyst.mjs:39-43`). INSIDE: while the second job is running, the new history endpoint puts it first but gives it the running fixture's December 2 creation time, older than the first completed job's December 3 creation time. When it finishes, its creation time changes and its `report.job_id` still names the first job. The real store orders by `created_at DESC` and preserves creation time; `edition_import.public_job` only exposes a report ID matching its job. Generate the mock metadata once per accepted POST so the history controls exercise a record the real API can return.
- **S10. [P2] Exercise the final history check on the no-click path** (`apps/tarifguard/e2e/reported-comparison-control.spec.ts:266-272`). INSIDE: this control starts the other job *before* forwarding the panel's mount request. The panel therefore shows a different ID, and `openAtRest` itself throws `BESIDE`; removing the final history check from `openAfterTheImport` would leave the control green. Stage the baseline response first, then let the other client complete an import before the history read while the panel still shows the baseline. The analogous opening-race control for `importOnThePage` also uses an already imported edition with no `import-start` button, so it does not cover the requested click-enabled opening race.
- **S11. [P3] Qualify the guarantee about what the panel sees on opening** (`apps/tarifguard/e2e-live/reported-comparison.ts:65-67`). INSIDE: another client can start after `importAtRest` returns but before the panel asks for `/imports/latest`. The panel can then be told of a running import it did not start; the new opening-race control deliberately stages exactly that. The guarantee is that the step refuses that race, not that the page never sees it.
- **S12. [P3] Do not promise a listed comparison for every terminal import** (`apps/tarifguard/e2e-live/reported-comparison.ts:180-183`). INSIDE: the real API can record a `failed` import with only an error report, or an `interrupted` import with no report. `openAfterTheImport` correctly treats either as at rest and can return it, but neither necessarily has a comparison for `expectComparisonOf` to open. Qualify the comment to cover jobs that actually report a comparison key.

**Assessment.** Four P1, six P2, two P3, and the reviewer places all twelve inside the stated scope. None is
corrected: Erhan's decision says to stop and report where a P1 inside the scope is open after the recheck.
The table reads each finding against the code of `c4ac7aa`. Two were also tried without changing anything:
S3 by the committed suite's own assertions and a look at the folder, S4 by one lookup on this checkout. None
was staged in a browser or built on Docker. I found no false alarm among them.

| Finding | What kind | Read against the code |
|---|---|---|
| S1 (P1) | the page's own answer is not read | holds by construction (`reported-comparison.ts:88-92`). The step requires that every request the page has made for the latest import was answered in full, and does not look at what the answer was. The panel takes a failed answer for none and drops the error (`ImportPanel.tsx:38-53`), so on an installation without an import a 502 to the page leaves the same panel as the documented 404. I could not construct a wrong pass from it by reading: an import that the failed answer would have named is either still running, and the page's own start is then refused with 409, or over, and the record of imports read at the end names it. Not staged. Where an import was at rest before the page opened, a failed answer leaves the panel without it, and the step fails with a message that blames another import. |
| S2 (P1) | a job in a state the API does not have is taken for rest | holds by construction (`asJob`, `importAtRest`): any text is accepted as a status, and everything but «running» counts as at rest. The console's own type names five states (`lib/analyst.ts:209`: running, done, partial, failed, interrupted). The control's malformed answer lacks the ID only. Whether the committed API can answer with another state was not looked into. |
| S3 (P1) | a manifest that is not in the checkout counts as held | confirmed by the committed suite itself: the stand-in's two manifests (`data/manifests/a.json` and `b.json`) do not exist in the checkout, and two tests assert that the check finds nothing misplaced for them (`test_analyst_image.py:434` and `:637`). For a file that a COPY names, `held_at` asks nothing of the checkout; for a file in a copied folder it asks only whether something of that name exists, a folder included. What Docker makes of a COPY whose file is missing was not built in this round. |
| S4 (P1) | another spelling of a name is taken for the name | confirmed on this checkout: it answers for `tools/commentary_rag/HOLDOUT.PY` although the folder has no entry of that spelling (macOS, a file system that does not tell capitals from small letters). `_in_checkout` asks the file system and not the folder's entries, so on such a checkout a manifest in a copied folder can count as held under a name the Linux image does not have. On a file system that tells them apart, CI's Linux runner among them, the lookup is exact. The committed Dockerfile copies the manifests by name, where no lookup happens at all (S3). |
| S5 (P2) | a pixel density that differs between the two directions is accepted | holds by construction (`original-page.ts:551-555`): the part's length and unit are checked, and its two densities are not compared. Such a part says that the pixels are not square. Whether a viewer in use shows such a file otherwise was not tried; the references are pinned by hash and the screenshots are Playwright's. The note's sentence that a file a viewer would show otherwise is refused is not shown for this case. |
| S6 (P2) | a form refused in the last stage is accepted in an earlier one | holds by construction (`_last_stage`): of an earlier stage the lines and keywords are read, and of its instructions only the FROM. Its files are not in the image, so the answer about the manifests is not wrong by it; the docstring's sentence that a COPY with a flag is refused holds for the last stage alone. |
| S7 (P2) | the sentence on links claims more than the code reads | holds. The docstring says that a path of the checkout that is a link, or lies beneath one, is refused; the code looks at the sources a COPY names and at the paths it asks for (the lock's module and the manifests), not at every file of a copied folder. The sentence is from the addition I made beyond the nineteen. |
| S8 (P2) | a command folder directly under the root | holds by construction: `misplaced` takes the root as two folders above the command's folder with `posixpath.dirname` twice, which stays at `/`, while the lock takes `HERE.parents[1]` (`holdout.py:63`), which such a folder does not have. The check would answer «held» for an image whose lock cannot be imported. The committed command names `/app/tools/commentary_rag`. |
| S9 (P2) | the mock lists jobs the real API cannot return | holds by reading (`tests/mock-analyst.mjs:39-43`): a job's two states come from two recorded fixtures, so a running job carries another creation time than it has when it is over, and its report names the first job's ID. The helper reads the order of the list and the IDs, so the controls' results do not rest on those fields; the list is newest first because the mock builds it so, not by the creation times. |
| S10 (P2) | two controls prove less than their titles | holds by reading (`reported-comparison-control.spec.ts:232-247` and `:266-273`): in both, the other import starts before the page's opening request is answered, so the page is told of it and `openAtRest` refuses. So no control fails without the reading of the installation's record at the end of `openAfterTheImport`: with that reading taken out the controls would stay green (read, not run as a mutation). The control of the race as the page opens uses an installation that has the edition, where the page offers no first import to start, so the path with a click is not staged for this race. |
| S11 (P3) | a sentence | holds: «so the page is never told of a running import it did not start» (`reported-comparison.ts:66-67`). Another client can start one between the wait for rest and the page's request. The step then refuses, which is what a control stages; the sentence says more. |
| S12 (P3) | a sentence | holds: the comment on `openAfterTheImport` says that the import's comparison is among those the page lists. An import that failed or was interrupted is at rest too and need not report a comparison; `expectComparisonOf` then fails with «the import reports no comparison», so nothing wrong passes by it. |

What the recheck did not report. It reported nothing against the statement of the scope and of the three limits,
against the reading of the row and its controls (the file names of R7, the renderer control of R13, the font
control of R14), or against the corrections of R5, R6 and R17 to R19 in the last stage of a Dockerfile, and it
confirmed on Node 22 that the unpacking reports the bytes it took as the correction of R10 takes them. It found
further cases beside others: S5 beside R9; S1 and S2 beside R11; S10, S11 and S12 beside R4 and R12; S9 beside
R16; S3, S4, S6 and S8 in the image check; and S7 in the addition on links.

What it means for the acceptance. On the console as committed and on the real installation the row is the
reference in every pixel, with the marks and without them, in every run, and none of the twelve findings says
otherwise. For the first time no P1 is in the visual check: the four are in the journey's import step (S1, S2)
and in the static check of the analyst image (S3, S4), which stand beside it. The outcome the decision asks for
is still not reached: a P1 inside the stated scope is open, so the work stops here and the tag is not set. Six
rounds of review have each found further cases (fourteen, seven, fifteen, fourteen, nineteen and twelve
findings). My reading, not a measurement: stating the scope closed the class of pages built against the
reading, which the last two rounds had turned on; what is left are bounded cases in two helpers that claim
more than they need to (an import step that vouches for every other client of the installation, and an image
check that vouches for every checkout). Whether to correct these twelve and recheck once more, to narrow what
those two helpers claim, or to stop was Erhan's decision. He decided for one last correction round:
[The last correction round](#the-last-correction-round-twelve-findings-corrected).

## The last correction round: twelve findings corrected

Erhan's decision of 2026-12-07 (08:12 UTC), in his words: «Correct all twelve as reported (S1 to S4, the six P2,
the two P3), red before green, with the least code that closes each; add nothing beyond them and add no new
refusal of your own. Then exactly one more targeted Codex recheck of the same scope (gpt-6.2-astra at ultra,
read-only) with a verdict line. This is the last correction round: whatever is still open after that recheck is
recorded as a stated limit in the evidence page and reference note, and you stop and report, with no further
round without my word. Tag change-analyst-4700-exact-2026-12-06 only on a PASS. No push, no change to PR #87,
3300 untouched.»

The correction is one local commit, `df3d6ec` (7 paths: 6 test files and fixtures of the console and
`tools/commentary_rag/test_analyst_image.py`). No console source, no service and no Dockerfile changes.

### What I said before the work, and where I departed from it

Before the work (08:15 UTC, in the Inbox thread) I named two things I would decide myself.

- For three findings the reviewer names two ways to close them: change the code, or narrow the sentence that
  claims too much (S5, S6, S7). I said I would take whichever needs less code.
- A finding that is only a sentence has no failing run to show. Its «red» is the reviewer's case as it stands,
  and the corrected sentence then says only what a test in the diff shows.

S6 and S7 are closed by the narrower sentence, with no new code, and a test asserts each limit as it stands.
Both are therefore limits of the image check now, listed under
[The limits this round leaves stated](#the-limits-this-round-leaves-stated).

**S5 is closed in code, and that departs from what I had said.** A narrower sentence needs no code at all,
and I chose a refusal of one line. My reason: the rule of the reading is that a part which says how the
pixels are to be shown is refused, and a narrower sentence would have had to except this one part from that
rule in the note, in the comment above the reader and in the control's title. The refusal is the first of
the two ways the reviewer names for S5, so it is not a refusal of my own, and it comes with two staged
cases. It is still more code than the least. If Erhan prefers the sentence, the line and its two cases come
out again.

**Three additions that no finding names, each made to show a finding red.** The mock answers one call the
real API does not have: `DELETE /api/v1/imports` makes it forget its imports. S1 can be staged as a wrong pass
only on an installation on which no import has run, and the mock of one test run holds the imports of the
tests before. The console forwards no DELETE (its proxy has GET and POST alone), so the control calls the
mock's own port. `recordedImports` is exported from the helper, so that a control can show that the record of
imports is read by the same rule as the latest import (the second sentence of S2). And the mock's records
have a control of their own (S9). None of the three is a check or a refusal of the journey.

### The twelve findings: shown red first, then corrected

«Red» is one of four things here, and the table says which. A control or a test that fails on the code of
`c4ac7aa` and passes now. A reproduction that runs the functions of `c4ac7aa` case by case and prints each
answer, then the same cases on the corrected functions. A mutation run, where the finding is that a control
proves less than its title and no failing run can exist (S10). Or, for a finding that is only a sentence
(S6, S7, S11, S12), no run at all: the reviewer's case as it stands. All logs are UTC-stamped, in the
session's scratch folder (`fix3/red`, `fix3/green`, `fix3/mut`).

| Finding | Shown red (2026-12-07 UTC) | The correction | Green |
|---|---|---|---|
| S1 (P1), a failed answer to the page as it opens is taken for «no import» | 08:28, the new control on the helper of `c4ac7aa`: the journey is told «Kein Import», the page's own question is answered 502 as the console's proxy answers when the API does not, and the step goes on, clicks and passes | Every answer the page got to its question for the latest import as it opened is read, status and body, by the rule the step's own request is read by. It must name the import that was the installation's latest before the page opened, in the same state, or be «Kein Import» where there was none | 08:31, 14 of 14 staged controls; the step fails before it clicks, and the page still offers the import |
| S2 (P1), a job in an unknown state counts as at rest | 08:28, the control of a failed status request with ten new answers on the helper of `c4ac7aa`: eight are taken (a job in the state «unknown», with an empty state, in the state «Done», and with an empty ID, each as the latest import and as an element of the record). The two with an ID that is no string were refused before | An answer is an import job only where its ID is a string that is not empty and its state is one of the five the API has (`analyst_api.ImportJob`: running, done, partial, failed, interrupted). The record of imports is read by the same rule | 08:31, all ten refused; a job in each of the five states is read |
| S3 (P1), a manifest that is no file counts as held | 08:25, case by case on the functions of `c4ac7aa`: a manifest the checkout lacks, copied by its name, is «held»; a folder named `b.json` in a copied folder is «held»; a folder named `holdout.py` counts as the lock's module. (A missing member of a copied folder was found before.) 08:26, today's tests on the functions of `c4ac7aa`: 3 failed (the tests of S3, S4 and S8), 16 passed | A manifest and the lock's module count only where the checkout holds them as files, in both forms of COPY. The tests run on a synthetic checkout made for each test, whose stand-in manifests are files that are there; the two tests of the committed files read the repository | 08:25, every case right; 19 of 19 tests |
| S4 (P1), another spelling satisfies the lookup on macOS | 08:25, on this checkout, which does not tell capitals from small letters: `B.json` for `b.json` in both forms of COPY, `Holdout.py` for the module, `Data` for `data`, each «held» | A path is looked up name by name, among the names each folder lists. A name the folder does not list is not there, whatever the file system opens | 08:25, every case right; 19 of 19. On CI's Linux runner the lookup was exact before, so the test can fail there for no earlier code |
| S5 (P2), two pixel densities that differ | 08:28, the PNG control with two new cases on the reader of `c4ac7aa`: a density that differs between the two directions is read, in both units | Such a part is refused («whose pixels are not square»). The note and the comment above the reader say so. Closed in code: see above | 08:31, both refused |
| S6 (P2), a COPY with a flag in a stage before the last | No run: a sentence. The reviewer's case stands (a first stage that holds `COPY --link anything /tmp/` is not refused) | The docstring says that the forms of COPY, WORKDIR and CMD are held to in the last stage alone; a stage before it is read for how it begins and for the form of its lines, and what its instructions say is not read. A test asserts that limit as it stands | the test passes: such a Dockerfile is answered, not refused |
| S7 (P2), a link among the other files of a copied folder | No run: a sentence. The reviewer's case stands (a link `helper.py` beside the lock's module is not looked at) | The docstring says which paths are looked up (the sources of the last stage's COPY, the lock's module, the pinned manifests) and that a link among what else a copied folder holds is not looked at. A test asserts that limit as it stands | the test passes: such a checkout is answered, not refused |
| S8 (P2), a command folder with only the root above it | 08:25, on the functions of `c4ac7aa`: `--app-dir /pilot` with the manifests under `/data/manifests/` is «held», although `holdout.py` has no folder two above it to read under | Such a command is refused («has only the root above it»). `--app-dir /srv/pilot` is read as before | 08:25, refused; 19 of 19 |
| S9 (P2), the mock's jobs change their identity | 08:28, the new control of the mock's records on the mock of `c4ac7aa`: a running job is not first by its creation time, it ends under another creation time than it began with, and its report names the first job, as do the reports of every later job of the run | The mock makes a job's ID and creation time once, when its start is accepted, writes its end once, names the job in its report and lists every job newest first | 08:31, the control passes |
| S10 (P2), two controls prove less than their titles | Mutation, 08:33: with the last reading of the record taken out of `openAfterTheImport`, the control of `c4ac7aa` stays green and the new control fails | A new control stages what the finding asks for: the page is answered with the installation's latest import as it was, and before that answer reaches the page another client's import has run to its end. The page shows the earlier import at rest, and only the record names the other. The second control named in the finding now runs on a page that offers the import, and requires that nothing was posted | 08:31, both pass on the corrected helper; 08:33, the helper put back, identical to the corrected file |
| S11 (P3), a sentence on what the page is told as it opens | No run: a sentence | The comment says that another client's import which starts after the step found the installation at rest and before the page asks is told to the page: the step does not prevent that, it refuses it | read against the control that stages exactly that |
| S12 (P3), a sentence on the comparison of an import at rest | No run: a sentence | The comment says that the returned import may have ended in any state, that its comparison is among those the page lists only where the import reports one, and that `expectComparisonOf` fails for an import that reports none | read against the code |

**What the mutation run does not show.** For the second half of S10 no mutant tells the earlier control from
the new one: with the checks of the page's opening taken out, both stay green, because the reading of the
record at the end refuses the other import in either. The new form covers the path on which the page offers a
button and asserts that the journey did not click it. It is no new proof that the opening's checks are needed.

**The image check.** It has 19 tests where it had 17: one for a manifest or module that is no file (S3) and
one for the spelling (S4). The cases of S6, S7 and S8 are added to tests that were there. Every test now runs
on files made for it.

### Checks on `df3d6ec`

The gates ran on the staged tree `52e0265b980870ace27a84bbbdd8492be4587695`, which is the tree of the commit
(`git rev-parse df3d6ec^{tree}`). They had run once before (08:35 to 08:44 UTC, all green) on a tree that
differed in two comments, one in the mock and one in the image check's tests, which I tightened on reading the
diff once more. The table gives the run on the final tree. The red, green and mutation runs above were made
before those two edits, which change no code.

| Check | Result |
|---|---|
| Pilot suite (`tools/commentary_rag`, offline), ended 08:49 UTC | 1921 passed, 0 skipped, 0 failed, 0 errors; 58 of 58 test files collected (JUnit); 19 of the tests the image check's |
| Ruff on `tools/commentary_rag` | clean |
| Console type check of the tests (`e2e/`, `e2e-live/`, the Playwright configurations) | 0 errors |
| Console `npm run lint`, `npm run build` | lint clean, build green |
| Console unit tests | 81 passed in 10 files |
| Console browser tests with the pinned PDF | 60 tests: 59 passed, 1 skipped (the screenshot capture for the documentation), 0 failed (JUnit). Among them the 38 controls of the visual check and the 12 of the import step |
| Console browser tests without the PDF, as CI runs them | 32 passed, 28 skipped by name (27 controls that need the PDF and the references' renderer, and the screenshot capture). 11 of the 38 controls of the visual check and all 12 of the import step run there |
| Live test on 127.0.0.1:3301 | 3 passed, twice (below) |
| `mkdocs build --strict`, `python3 tools/cas_check.py --ci` | both 0, with this page |
| Freeze line | no path under `versioning/` or `audit/`, no migration, no boundary test among the 7 paths of this correction |
| Admission, manifests, holdout, split, `services/`, the console's sources, the Dockerfile | untouched |

After the recheck the reference note changed once more, with this page: it now lists the ten limits below.
The note is under the console's folder, so the console's three gates ran again on the tree that holds it
(09:17 to 09:20 UTC): lint clean, build green, 81 unit tests passed, and of the browser tests as CI runs them
32 passed and 28 were skipped by name. No test, and neither the lint nor the build, reads the note. The pilot
suite was not run again: nothing under `tools/commentary_rag` changed after `df3d6ec`.

### Live runs on `df3d6ec`

Against `tarifhub-4700` on 127.0.0.1:3301, the real Analyst API and the real originals. No import was started
and no model was called.

| Run (UTC) | What | Result |
|---|---|---|
| 2026-12-07 08:44 | the journey with the repaint test, on the tree before the two comment edits | 3 passed in 9.3 s |
| 2026-12-07 08:54 | the same on the final tree, the tree of `df3d6ec`, with its run record | 3 passed in 8.5 s; 32 of 32 repaints, none differing |

The installation's record of imports was read before the first run (08:43:50), after it (08:44:38) and after
the second (08:55:14): the same two jobs each time, `imp-20261206T194139Z-2d27cfc8` and
`imp-20261206T171035Z-f9001054`, both done. The second run's record: the page started no import
(`started_by_this_page: false`) and shows the import `imp-20261206T194139Z-2d27cfc8` at rest; the comparison on
screen is `ba88b315d10f…`, the one that import reports; the reading names nothing unsettled; the renderer is
Chromium 149.0.7827.55 on macOS, arm, 64 bits, with Inter and JetBrains Mono loaded; the page image is
displayed at 726 x 1026.765625 CSS pixels at (533, 208); the bytes behind the drawer's link hash to
`ea19b151…8441` (1 836 367 bytes, status 200); 6107.35 stays «zu prüfen». No two readings of the row on the
same renderer differed in any run of this round. The containers of the installation on 3300 have the IDs and
creation times they had before the runs.

### The targeted recheck of `df3d6ec`

One recheck of the same scope, as the decision asks, and no correction after it.

| | |
|---|---|
| Tool | codex-cli 0.171.0, `codex review` as `.claude/agents/codex-reviewer.md` gives it, sandbox read-only, approval never, memories off |
| Model and effort, as the run reported them | gpt-6.2-astra, reasoning effort ultra (as requested) |
| Session | `01a24fb9-ed13-7832-9c0a-29a78aef7a9a` |
| When | 2026-12-07 08:58:34 to 09:08:57 UTC, exit 0 |
| Scope | the diff from `f1ba05ce73baef2d226932f8326969669f775bd3` to `df3d6ecae00d21cbe70a81e0b4f9011f55b3a008`, on two sanitized snapshots in a temporary comparison repository (snapshot commits `51651187…` and `e728f475…`, 190 of 1056 files each); 7 changed paths, the 7 of the correction. Targeted, not a review of the branch and not a release review. The base is the commit before the correction and not `c4ac7aa`: the commit between the two (`f1ba05c`) holds documents alone, among them one line of arc42 chapter 13, which the snapshots hold. With `c4ac7aa` as the base that line would have been in the diff. |
| Left out of the snapshots | the same as for the recheck of `27be2c3` above, this page and ADR-030 among it |
| What the brief says | the scope in Erhan's words and the three stated limits; that every finding is to be labelled inside or outside that scope and that the verdict counts the findings inside alone (FAIL where one of them is a P1); what the change is meant to do, item by item; and that chapter 13 gives the number of the pilot's tests as counted before this change and is brought up to date after the review. It holds no finding text and no verdict of an earlier review. |
| Input boundary | The reviewer's 23 commands all ran inside the comparison repository; 22 succeeded and one search found nothing. None reads an `.env` file (three name the pattern only to leave such files out), none reads a path outside the repository, none reaches the network, runs Docker or writes a file. Seven run an interpreter: three read a fixture as JSON, and four are scripts of its own, run in memory. Node runs the mock's source with a stand-in for the server, which opens no port, and with a clock the script sets. Python builds four one-page PDFs in memory and has the machine's `pdftoppm` render them to standard output, to see which pixel density it writes. Python reads the parts of the two reference files and runs three functions of the image check on a Dockerfile it writes in memory. And Python runs the image check on the committed Dockerfile and ignore file, with a stand-in for the lock's module. The comparison repository had the same HEAD and an empty status before and after the run, and so had the worktree. |
| Verdict | **FAIL**, stated as the brief asks: at the head of the summary and as its last line |

The reviewer's summary, verbatim: «The first mocked comparison now visibly attributes itself to an import that never ran. Read-only checks reproduced the provenance and ordering defects, confirmed both reference PNGs lack pHYs, and found no missing pin when checking the committed Dockerfile and ignore rules with the omitted ingestion source modeled as a directory. Browser, Docker, and full-suite behavior was not verified under the review restrictions; the working tree remained clean.»

Its findings, verbatim (paths shortened; numbered T1 to T8 here, to tell them from the twelve above; «INSIDE»
is the reviewer's own label for a finding inside the stated scope, and it gave that label to all eight; the
links the reviewer set to lines of AGENTS.md are shown as it wrote them):

- **T1. [P1] Use the creating mock job’s ID on its comparison** (`apps/tarifguard/tests/mock-analyst.mjs:49-50`). INSIDE: On a fresh mock, the first POST now generates a job ID, but both comparison endpoints still return `IMPORT.view.comparison.job_id` from the fixture. I reproduced this with the Node 22 handler: the only recorded job was `imp-20261207T100000Z-00000001`, while the comparison named `imp-20261203T194928Z-e6c76ca1`. `ComparisonOverview.tsx:71` displays that nonexistent job as “aus Import”. Before the change, the first job and its comparison agreed. Preserve the creating job’s ID and creation chronology on both the list and detail views, including when a later import reuses the comparison.
- **T2. [P2] Keep mock history ordered by the store’s sort keys** (`apps/tarifguard/tests/mock-analyst.mjs:45-50`). INSIDE: The new creation time comes from the wall clock, but `/imports` still returns reverse insertion order and `/imports/latest` still selects the last insertion. Moving the clock back ten seconds between two accepted POSTs produced a list ordered `09:59:50`, then `10:00:00`; `analyst_store.Store.jobs()` and `Store.job()` would put the `10:00:00` job first. Either keep generated timestamps monotonic or select records by `(created_at DESC, job_id DESC)` rather than assuming the two orders coincide.
- **T3. [P2] Verify that the no-start control reads import history** (`apps/tarifguard/e2e/reported-comparison-control.spec.ts:293-299`). INSIDE: The route holds the old answer for the page, but after the second job finishes, a fresh `page.request.get(.../latest)` names that second job too. A latest-only replacement for the history check could therefore throw the same diagnostic and pass this control without ever requesting `/imports`. The rejection text proves the step refused, not which endpoint supplied the evidence. Observe the history request as well as the rejection so the control fails when that read is removed (\[AGENTS.md:135\](AGENTS.md#L135)).
- **T4. [P3] Scope the comparison-list guarantee to its actual assertion** (`apps/tarifguard/e2e-live/reported-comparison.ts:195-199`). INSIDE: `openAfterTheImport` can return a job with a comparison key even when the page lists no comparisons. For example, the history and latest requests can succeed while the independent comparisons request fails; `app/change-analyst/page.tsx:69-78` then sets the list to `[]`. It is the subsequent `expectComparisonOf` call that verifies the reported comparison can be shown. That check depends on the key and the page, not on the job’s terminal status.
- **T5. [P3] Describe a competing import that has already ended** (`apps/tarifguard/e2e-live/reported-comparison.ts:74-76`). INSIDE: Another client can start an import after the initial read and have it finish or fail before the panel asks. In that case the page is told of a different **terminal** job, not a running one. The new ID/state comparison correctly refuses either case; the comment should describe that rule rather than promise which state the page sees.
- **T6. [P3] Stage the proxy’s actual unreachable-service response** (`apps/tarifguard/e2e/reported-comparison-control.spec.ts:392-393`). INSIDE: For an unreachable Analyst, the proxy calls `problem()`, which emits type `https://tarifhub.example/problems/upstream-unavailable`, includes `instance`, and prefixes the detail with `the Analyst API did not answer:`. The staged 502 instead uses `about:blank`, omits `instance`, and has a different detail. The current status-only rejection works, but a regression that rejected only the staged problem type could pass this control while accepting the proxy’s actual response.
- **T7. [P3] Narrow the documented guarantee about earlier stages** (`tools/commentary_rag/test_analyst_image.py:24-28`). INSIDE: Refusing final-stage `COPY --from` does not prove that nothing from an earlier stage enters the image. The committed Dockerfile itself uses `RUN --mount=from=uv`; a command that copies a mounted file into the runtime filesystem is accepted by this parser. Conversely, the parser does inspect earlier instruction text enough to reject even `RUN echo "<<"`, as I confirmed in memory. Describe the guarantee as one about the COPY operations the checker models, not stage isolation or complete indifference to earlier instruction text.
- **T8. [P3] Give the wrong-source manifest distinct synthetic bytes** (`tools/commentary_rag/test_analyst_image.py:425-427`). INSIDE: The fixture writes `{}` to both `data/manifests/c.json` and `other/c.json`. The negative control described as copying “other bytes” therefore stages an image with exactly the expected bytes at the pinned path. It verifies rejection of a different source pathname, but not the wrong-content scenario it describes. Distinct synthetic contents would exercise that scenario without opening a real manifest (\[AGENTS.md:9\](AGENTS.md#L9)).

Each read against the code after the run. Nothing was changed for it.

| Finding | Where it lies | My reading against the code |
|---|---|---|
| T1 (P1) | the mock, in this round's correction of S9 | holds, and this round made it. Before `df3d6ec` the mock's first job had the ID the fixture's comparison names. Now the mock makes each job's ID when its start is accepted, and the comparison still names the fixture's (`imp-20261203T194928Z-e6c76ca1`). The mocked console therefore shows «aus Import» with a job the mock's record does not hold. No test and no helper reads a comparison's job (searched in `e2e/`, `e2e-live/` and `tests/unit`), so no check answers otherwise for it. On a real installation the comparison's job is the store's. |
| T2 (P2) | the mock, the same correction | holds for a clock that goes back between two accepted starts: the mock lists its jobs in the order of their starts, the store by creation time and ID. With a clock that does not go back the two orders are one. Not observed in any run. |
| T3 (P2) | the new control of S10 | holds. My mutant took the reading of the record out altogether, and the control failed. A step that asked for the latest import once more in place of the record would refuse with the same words, since the other import is the latest by then, and the control would pass without the record ever being asked for. |
| T4 (P3) | the comment rewritten for S12 | holds: the page loads its list of comparisons by a request of its own, and where that request fails the list is empty (`app/change-analyst/page.tsx`). That the comparison can be opened is shown by `expectComparisonOf`; the comment gives the import's end as the reason. |
| T5 (P3) | the comment rewritten for S11 | holds: the other client's import can be over before the page asks, and the page is then told of another import at rest, not of a running one. The code refuses both, since it compares ID and state. The sentence names one. |
| T6 (P3) | the new control of S1 | holds: the staged 502 has the proxy's status and title, and another `type`, no `instance` and another `detail` than the proxy writes (`lib/problem.ts`). The step decides by the status, so the control passes for the reason it names. It is not the proxy's answer in every member. |
| T7 (P3) | the docstring narrowed for S6 | holds, in both directions. «Of a stage before it nothing is in the image» says more than the check shows: the committed Dockerfile itself mounts its first stage into a RUN of the last, and what a RUN does is not read. And «what its instructions say is not read» says less than the check does: a here-document in a stage before the last is refused. |
| T8 (P3) | the fixture enlarged for S3 | holds: the synthetic checkout writes the same two bytes to `data/manifests/c.json` and to `other/c.json`, and the test's comment says «other bytes». The test shows that a file from another folder does not count. It does not stage other bytes. |

What the recheck did not report. It reported nothing against the statement of the scope and of the three
limits, against the reading of the row and its controls, or against the code that corrects S1 and S2 in the
import step, S5 in the reading of a PNG, and S3, S4 and S8 in the image check. It confirmed that the two
reference files hold no pixel density and that the image check finds no pinned manifest missing for the
committed Dockerfile and ignore file. All eight findings lie in what this round added or rewrote: the mock's
records (T1, T2), two of the new controls (T3, T6), three of the rewritten sentences (T4, T5, T7) and the
enlarged fixture (T8).

What it means for the acceptance. On the console as committed and on the real installation the row is the
reference in every pixel, with the marks and without them, in every run, and none of the eight findings says
otherwise. The outcome the ticket asks for is not reached: the last recheck ended FAIL, with one P1 inside the
stated scope, and that P1 is a defect this round's own correction put into the mocked API. As the decision
says, nothing is corrected after it, the eight are recorded as stated limits below and in the reference note,
the tag is not set, and the work stops here. Seven rounds of review have each found further cases: fourteen,
seven, fifteen, fourteen, nineteen, twelve and eight findings, with seven, seven, four and one P1 in the last
four. My reading, not a measurement: over the last three rounds the cases have become fewer and their
priorities lower, and none of this round's eight is in the reading of the row. But every correction has added
code and sentences that the next review read, and this round's eight are all in its own additions.

### The limits this round leaves stated

Recorded on Erhan's decision of 2026-12-07 (08:12 UTC) that whatever is open after the last recheck is stated
as a limit and not corrected. The same list stands in the reference note
(`apps/tarifguard/e2e-live/reference/README.md`, «Limits of the helpers beside the reading»). The first eight
are the open findings of the recheck of `df3d6ec`. The last two are the sentences this round narrowed in place
of a change of code (S6, S7); the image check's docstring states them and a test asserts each.

| | The limit | From |
|---|---|---|
| 1 | **Corrected afterwards in `b035b79`.** As it stood: the first comparison the mocked API shows names the import of its fixture, and the mock's record of imports holds no job of that ID. The mocked console shows «aus Import» with a job its record does not list. No control reads a comparison's job. | T1 (P1) |
| 2 | **Corrected afterwards in `b035b79`.** As it stood: the mocked API lists its jobs in the order of their starts, the real store by creation time and ID. The two orders differ where the clock goes back between two starts. | T2 (P2) |
| 3 | **Corrected afterwards in `b035b79`.** As it stood: the control of an import that another starts and ends once a page that starts none has its answer shows that the step refuses. It does not show that the refusal comes from the record of imports: a step that asked for the latest import once more would refuse with the same words. | T3 (P2) |
| 4 | The comment above `openAfterTheImport` says the comparison of the returned import is among those the page lists because the page loaded its list when the import was over. The page's list is empty where its own request for it failed. That the comparison can be opened is shown by `expectComparisonOf`, not by that step. | T4 (P3) |
| 5 | The comment above `openAtRest` says that the page is told of a running import where another client starts one before the page asks. That import can also be over by then, and the page is told of another import at rest. The step refuses both. | T5 (P3) |
| 6 | The control of a failed answer to the page stages a 502 with the proxy's status and title. The other members of the body are not the proxy's. | T6 (P3) |
| 7 | The image check's docstring says that nothing of a stage before the last is in the image, and that what such a stage's instructions say is not read. Neither holds as written: a RUN of the last stage can mount an earlier stage, as the committed Dockerfile does, and what a RUN does is not read; and a here-document in an earlier stage is refused. What the check holds to is what the last stage's COPY writes. | T7 (P3) |
| 8 | The image check's control «a file of that name from another folder at the place the lock reads: other bytes» copies a file of the same bytes. It shows that a file from another folder does not count, not that other bytes are told apart. | T8 (P3) |
| 9 | The image check refuses a COPY with a flag in the last stage alone. | S6, narrowed |
| 10 | The image check refuses a link among the paths it looks up (the sources of the last stage's COPY, the lock's module, the pinned manifests), not among the other files of a copied folder. | S7, narrowed |

None of the ten is in the reading of the row, and none changes what the journey shows on the real
installation. The first three are a P1 and two P2 of an independent review: AGENTS.md says that open P1 and P2
findings block a merge, and stating them here did not lift that. Erhan decided on them the same day (09:40
UTC): the three were corrected, in [The correction of T1 to T3](#the-correction-of-t1-to-t3), and rows 4 to
10 stay stated limits. The reference note lists those seven.

## The correction of T1 to T3

**Erhan's decision (2026-12-07, 09:40 UTC)**, on the question what should happen with the eight recorded
findings. He chose «Correct T1, T2 and T3 only, red before green, then one targeted recheck of that
correction» and wrote, verbatim:

> Correct T1–T3 only, each red before green, in one local commit. No further Codex recheck; the tests are the
> proof. T4–T8 stay stated limits. Update the evidence page, then stop and report. Before the release review,
> AGENTS.md gets the new review contract (separate ticket).

I read the note as the instruction: it asks for no recheck where the label of the choice names one, and I told
him so before the work (09:45 UTC). **No review was run on this correction.** Its proof is the tests below,
and no independent reviewer has read it. AGENTS.md was not touched.

The correction is one commit, `b035b79912b5012499bc206c8178f2be5ea7f4db` (`b035b79`), on `5879e40`: three
paths, all test code (`tests/mock-analyst.mjs`, the new `tests/unit/mock-analyst.test.ts`,
`e2e/reported-comparison-control.spec.ts`). The import step's helper and the live test are unchanged.

| Finding | Red, before the correction | The correction | Green |
|---|---|---|---|
| T1 (P1) | The first test of the new unit test file, on the mock as committed in `5879e40` (09:48 UTC): «the comparison 2189a66b names the import imp-20261203T194928Z-e6c76ca1, and the record of imports holds imp-20261207T094838Z-00000001». That is the finding as reported. | A comparison of the mock takes the ID and the creation time of the import that stored it: the first import's for the first comparison, the second import's for the new one, in the list and in its view. In the real store a comparison is saved with the ID of the job that saves it (`analyst_store.save_comparison`). | With this correction alone the first test passed and the second still failed (09:49 UTC). Both pass on the corrected mock (09:52 UTC). |
| T2 (P2) | The second test of that file, on the same mock (09:48 UTC), with the clock set to 10:00:00, set back to 09:59:50 before the second import starts and to 09:59:40 before it ends: «the list is not in the order the store gives it». | The mock's clock never goes back (`now`), for the start of an import and for its end. Listing the import started last first is then the store's order (created_at DESC, job_id DESC). | Passes on the corrected mock (09:52 UTC). With the correction of T1 alone it still failed (09:49 UTC). |
| T3 (P2) | A mutation run (09:48 to 09:49 UTC): the helper with the reviewer's mutant (the latest import stands in for the record of imports, and the refusal's words stay the same) and the control as committed in `5879e40`: 1 passed. The control did not show that the record is read. | The control stages two imports of another client, one after the other, and requires the text of the refusal to name the earlier one. The latest import is the later of the two and does not name it. | The same mutant with the corrected control (09:50 UTC): failed, with «the refusal does not name the import that only the record of imports holds». With the helper put back byte for byte (no difference to `5879e40`): passed (09:51 UTC). |

**What I had said before the work, and what I did beyond it.** I had named the three ways above, the new unit
test file, and two consequences: the controls' staged «newer comparison» takes its time from the listed one (a
mocked comparison now has its import's time, and a fixed time of this morning would have made it newer by name
and older by time), and the notes that listed T1 to T3 as limits change with this page. Three things I had not
named:

- **A mock that records no import answers «Vergleich unbekannt» (404) for a comparison asked by its key.**
  Before, it served the fixture's comparison there, though its list was empty. The corrected mock takes a
  comparison's import from its record, and without this answer that request made the mock fail. Shown: the
  unit test without the answer timed out, with the mock's `TypeError` (09:52 UTC), and passes with it.
- **The end of an import is written with the same clock as its start.** Otherwise an import could end before
  it began when the clock goes back between the two. The second test asserts it.
- **The unit test file chooses the Node environment** by a comment at its head. Under the suite's default
  (jsdom) the mock could not read its fixtures: the first run failed there before any test ran.

One sentence of my announcement was wrong: I wrote that the earlier of the two staged imports is held by the
record of imports alone. On the mock a comparison can name it too, now that comparisons name their imports.
The control's comment says what holds and what the control asserts: the latest import does not name it, and
the record does.

**One line I saw after the commit and left as it is.** The message this control prints when that assertion
fails still says «the import that only the record of imports holds». Of the two things the control tells
apart (the latest import and the record of imports) that is so. On the mock a comparison names that import
as well, so the message says more than holds. It is one line of a test's failure message, the comment above
it is right, and the decision asks for one commit, so I did not change it. It is Erhan's to have reworded.

**What these tests show, and what they do not.**

- T1: asked directly after one, two and three imports, every comparison the mock lists names an import its
  record holds, is no older than that import and no younger than its end, and its view says the same; the
  third import reports the stored comparison, and the list then names the same two imports as before it. No browser test reads the line «aus Import» of
  the mocked console: the console prints there what the API answers (`ComparisonOverview.tsx`).
- T2: one case of a clock that goes back. In it the two imports get the same creation time, and the counter
  in the ID decides, as the store's second sort key does. The order under a clock that runs forward is the
  control of the mock's records in the browser tests, as before.
- T3: one mutant, the reviewer's. A step that read the record and decided by something else would not be told
  apart by this control.
- The test file runs the mock inside the test process on a free port. The browser tests start the same file
  as its own process, and all passed on it. None of them asks which import a comparison names, so for T1
  the mock as its own process is not asked.

### Checks on `b035b79`

Run on the working tree before the commit; the four files they depend on had the same hashes when the commit
was made.

| Check | Result |
|---|---|
| Unit tests (Vitest, counted from JUnit) | 83 passed in 11 files, 0 skipped: the 81 of before and the two new ones |
| Browser tests with the pinned PDF (JUnit) | 60 tests: 59 passed, 1 skipped (the screenshot capture). Among them 38 controls of the visual check and 12 of the import step |
| Browser tests as CI runs them, without the PDF | 32 passed, 28 skipped by name |
| Type check of `e2e`, `e2e-live` and the new unit test (a temporary tsconfig) | 0 errors |
| `npm run lint`, `npm run build` | green |
| Live journey on `tarifhub-4700` (127.0.0.1:3301), 10:00 UTC | 3 of 3 passed in 8.7 s; 32 of 32 repaints, none differing; the page started no import; the installation's record of imports was the same before (10:00:01) and after (10:00:32) |
| Pilot suite | not run again: nothing under `tools/` and no fixture changed after `df3d6ec`, so its result there stands (1921 passed) |
| Freeze line and `.env` | the three paths are neither |

After the commit only documents changed: this page, the note in ADR-030 and the reference note, which now
lists seven limits. The reference note is under the console's folder, so the console's three gates ran once
more on the tree that holds it (10:04 to 10:07 UTC): lint clean, build green, 83 unit tests passed, and of the
browser tests as CI runs them 32 passed and 28 were skipped by name. No test, and neither the lint nor the
build, reads the note.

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

For the third correction no import was started and no model was called. Live were the five runs of the journey
listed in its section and the two captures of the row, all against the stored import of 19:41 UTC. The two
reference screenshots are captures of that installation's display, approved by the curator against the PDF.
The controls and the repaint probe ran on the mocked console with page images rendered from the local pinned PDF.

For the correction after the recheck of `cc1cbf5` no import was started and no model was called. Live were
the two runs of the journey listed in its section, against the stored import of 19:41 UTC. Its controls ran
on the mocked console. The cases of the Docker check were built on the local Docker (BuildKit) as images
from scratch that hold stand-in files only; the analyst image was not rebuilt.

For the correction within the stated scope no import was started and no model was called. Live were the two
runs of the journey listed in its section, against the stored import of 19:41 UTC, and two readings of the
installation's record of imports. Its controls and reproductions ran on the mocked console and on a local
HTTP server of the control's own. The mutation runs changed the helper in the working tree and put it back;
the committed tree is the one the gates ran on. The tests of the image check read files and build nothing.

For the last correction round no import was started and no model was called. Live were the two runs of the
journey listed in its section, against the stored import of 19:41 UTC, and three readings of the
installation's record of imports. Its controls ran on the mocked console. The reproductions of the image
check ran its functions on synthetic files made for them, and its tests read files and build nothing. The
mutation run changed the helper in the working tree and put it back; the committed tree is the one the gates
ran on.

For the correction of T1 to T3 no import was started and no model was called, the Codex reviewer included.
Live were one run of the journey, against the stored import of 19:41 UTC, and two readings of the
installation's record of imports. The unit test ran the mock inside its own process; the control and the two
mutation runs ran on the mocked console. The mutant was put into the helper in the working tree and taken out
again, and the helper has no difference to `5879e40`.

## Open

What stands between this branch and a merge:

- **No revision of the 4700.00 checks has passed an independent review.** The review of `6603287` and the
  rechecks of `cc1cbf5`, `2670383`, `c4ac7aa` and `df3d6ec` are **FAIL**, and the rechecks of `0139103` and
  `27be2c3` stated no verdict.
- **The correction of T1 to T3 (`b035b79`) has not been reviewed at all.** Erhan decided on 2026-12-07
  (09:40 UTC) that no further Codex recheck follows it and that its tests are the proof. The one P1 and the
  two P2 of the recheck of `df3d6ec` are corrected by it; no reviewer has confirmed that.
- **The tag `change-analyst-4700-exact-2026-12-06` is not set.** It is for a PASS.
- Of the twelve findings of the recheck of `c4ac7aa`, ten are corrected in `df3d6ec` in code, in a control or
  in a sentence, and two (S6, S7) are stated limits of the image check. The recheck of `df3d6ec` reported
  nothing against the code that corrects S1 to S5 and S8, and nothing against the sentence of S7. It reported
  that a control of S1 (T6) and the fixture of S3 (T8) show less than they say, and further cases beside the
  others: T1 and T2 beside S9, T3 beside S10, T5 beside S11, T4 beside S12 and T7 beside S6.
- **Seven stated limits remain**, by Erhan's decisions of 2026-12-07: the five P3 of the recheck of `df3d6ec`
  (T4 to T8) and the two sentences of the image check narrowed in place of code (S6, S7). They are listed
  under [The limits this round leaves stated](#the-limits-this-round-leaves-stated) and in the reference
  note. Three of them are sentences of the reviewed code that still say more or less than the code does: the
  two comments of the import step (T4, T5) and the image check's docstring on a stage before the last (T7).
- **The release review of the whole stack is outstanding.** Erhan wrote that AGENTS.md gets a new review
  contract before it, as a separate ticket. That ticket is not part of this work, and AGENTS.md is unchanged
  here.
- CI on the pushed revision. Nothing is pushed.
- No further round is made without Erhan's word.

Not shown by this record:

- T4 to T8 were not staged by me. I read them against the code and changed nothing for them.
- For T1 to T3: what the tests show and do not show is listed under
  [The correction of T1 to T3](#the-correction-of-t1-to-t3).
- S5 is closed by a refusal in code where a narrower sentence would have needed no code. That departs from
  what I had said before that round and is Erhan's to keep or to have taken out.
- The test of S4 can fail for the earlier code only on a file system that does not tell capitals from small
  letters. On CI's Linux runner the lookup was exact before.
- For the second half of S10 no mutant tells the earlier control from the new one.
- The condition R15 names (two requests when the import panel mounts) was not observed, as the first half of
  finding 7 of the recheck of `cc1cbf5` was not reproduced: in three page loads on the development console
  and in the run on the mocked console the page asked once. The red of R15 is a staged second request. The
  first half of R13 (a Node that runs translated) cannot occur on this machine and was simulated.
- The renderer control reaches code that reads `node:os` at the time of the call. A copy of those functions
  taken earlier is not reached by it.
- On `tarifhub-4700` the journey took the path «the page starts no import», because July 2026 is imported
  there. The path with a click ran on the mocked console only.
- A screenshot is of one moment: the three limits stated under
  [The scope and the three stated limits](#the-scope-and-the-three-stated-limits).
- An import that runs its full 20 minutes while the test starts was not exercised. A dropped row, a reversed
  card and a repinned amendment were not staged.
- The frame of the mark applies to every mark of the viewer; it was looked at on page 25 only.
- One position, one page, one browser build, one renderer and one display size (any other is refused). The
  reason statuses of the local model are not judged here.

State of the work:

- Everything is local on the branch `t4700-real-journey`: after `f1ba05c` the commits `df3d6ec` (the twelve
  findings), `5879e40` (this page with the recheck of `df3d6ec`), `b035b79` (T1 to T3), and this page's updates
  after it. The two tags are as before; no tag is set for the exact check. Nothing was pushed, PR #87 is
  unchanged and stays a draft.
- The live test is not part of CI. CI runs the pilot suite, the console's unit tests (the two of the mocked
  API among them) and the controls that need neither the original nor the references' renderer: 11 of the 38
  controls of the visual check and the 12 of the import step.
- The analyst image of `tarifhub-4700` was built from `39b908a` and holds `liteparse_ocr.py` as it was
  before `0139103`. Nothing there runs that module; a rebuild would bring the image in line.
- `tarifhub-4700` is still running on 127.0.0.1:3301 (Phoenix on 6007) with its own volumes. It holds two
  import jobs and one comparison. Removing it is Erhan's call. The installation on 3300 was not touched.

### As this page stood before the third correction

Kept as written with `a7a96c5`. The list above supersedes it where the two differ.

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
