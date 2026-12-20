# Publication dates from the BAG page: every indexed document dated, and the date filter measured

Measurement record for checklist row Z-04 ([ADR-031](../adr/031-passage-index.md), second addendum of 2026-12-20). Interim report 1 promised, per source, «URL, Hash, Seite sowie Publikations-, Import- und Gültigkeitsdatum». The record of the same morning ([2026-12-20, the handbook](2026-12-20-index-handbook.md)) found a publication date for 1 of the 17 indexed documents, from title pages alone. This record dates all 17 from the BAG page that publishes them, as one archived capture of 28 July 2026 shows it, and measures what the dates change. Erhan admitted this capture on 2026-12-20 as the source of publication dates, and of nothing else. Captured on 2026-12-20 on the macOS host (Apple M1 Pro, Python 3.13.12), on SQLite, with the models from the local Hugging Face cache. No LLM call, no paid call (USD 0), no change to `db/` or `services/`. **The product is not switched:** `product_index.py` does not read the dates file, and it still indexes and searches the commentaries only.

## What was and was not done

| Done and measured here | Not done |
|---|---|
| A publication date for 17 of 17 indexed documents, each the date the BAG page prints beside that file, tied to the verified bytes by the size the page prints | A second source for the same dates: one capture only (see Limits) |
| A committed record of the 17 page entries, with the capture, its hash and the extraction rule | The fetched HTML: not committed |
| A new revision with the same sources and the same exclusions, at a new location; the existing indexes unchanged | A PostgreSQL run: SQLite only (Z1 showed PostgreSQL equal to SQLite in 87 of 87 rankings) |
| Default searches compared ranking by ranking with the revision of the morning; the publication filter counted per bound | The product index, and any answer with the handbook |

## The source and how it was read

- **The page:** `https://www.bag.admin.ch/de/analysenliste-al`, where the BAG lists the Analysenliste documents for download. Its links are the `source_url` of the manifests: the link of each of the 17 entries is byte for byte the manifest's URL.
- **The capture:** `https://web.archive.org/web/20260728131604/https://www.bag.admin.ch/de/analysenliste-al`, captured 2026-07-28 13:16:04 UTC by the Internet Archive. The live page was not opened, and no other capture: the live listing also announces changes effective from 2027, the sealed material of the protected evaluation, and the coordinator's check found no such document listed in this capture.
- **The fetched form:** the archive's unmodified bytes of this capture (`id_` after the timestamp), retrieved on 2026-12-20. The answer: status 200, no redirect, `Memento-Datetime: Tue, 28 Jul 2026 13:16:04 GMT`, body gzip-encoded, 258 377 bytes, SHA-256 `23b9aa65467f...`; decoded HTML 1 241 738 bytes, SHA-256 `023f439691af...`. Three fetches gave identical bytes. The normal form, which by the archive's design carries its banner and rewritten links, was not fetched.
- **Read by script only.** The document ids are the path segment after `/dam/de/sd-web/` in the manifests' URLs. For each id the script takes the one link that holds it and its four text parts: title, format, size, date. Nothing else of the page was printed or recorded. Of the rest only counts were taken: the page holds 115 links into `/dam/de/sd-web/`, 17 of them to the indexed documents; the string 2027 stands 15 times in the HTML, none of them in the 17 entries.
- **The record:** `data/manifests/index-dates/bag-al-page-2026-07-28.json` (`ea8e2fea9e76...`) holds the page and capture URLs, the timestamp, how the capture was fetched with both hashes, the extraction rule, and the 17 entries (link, title, format, size and date as printed), in the order their links stand on the page. A reader who fetches the same form can repeat the extraction and compare.

## The 17 dates

`data/manifests/index-dates/bag-al-index-dates.json` (`44116bea29a6...`) dates each document from the page: kind `publisher_page`, with the page and capture URLs, the timestamp, the document's link, the date and the size as printed. It pins the record by its SHA-256 (`page_records`). The bytes of the originals are those in the main checkout, each checked against its manifest hash.

| Edition or label | Document id | Date as printed | Publication date | Size as printed | Bytes of the original | AS publication on the title page | Page date against the AS date |
|---|---|---|---|---|---|---|---|
| 2021-02-01 | `wSAkNxpS90s5` | 18. März 2021 | 2021-03-18 | 304.54 kB | 304 542 | AS 2021 44, Nr. 11 vom 26. Januar 2021 | **51 days later, after the amendment took effect on 2021-02-01** |
| 2021-07-01 | `M7xIXAXqhTFl` | 25. Juni 2021 | 2021-06-25 | 170.80 kB | 170 796 | AS 2021 392 vom 25 Juni 2021 | same day |
| 2022-01-01 | `e5D8kW3qmfPg` | 23. Dezember 2021 | 2021-12-23 | 332.07 kB | 332 071 | AS 2021 885 und 886, Nr. 203 vom 17. Dezember 2021 | **6 days later** |
| 2022-07-01 | `eGN04VvYS3vy` | 23. Juni 2022 | 2022-06-23 | 486.14 kB | 486 139 | AS 2022 369 vom 23. Juni 2022 | same day |
| 2022-08-01 | `RlJy7aAqUU6f` | 24. August 2022 | 2022-08-24 | 205.35 kB | 205 354 | AS 2022 371 vom 23. Juni 2022 | **62 days later, after the amendment took effect on 2022-08-01** |
| 2023-01-01 | `w7OsaUM9LIwQ` | 22. Dezember 2022 | 2022-12-22 | 163.94 kB | 163 940 | AS 2022 840 vom 22 Dezember 2022 | same day |
| 2023-01-01-urgent | `1nkLkL726ycP` | 27. Dezember 2022 | 2022-12-27 | 55.29 kB | 55 292 | AS 2022 858 vom 27. Dezember 2022 | same day |
| 2023-03-01 | `GGUmWtf3tYik` | 20. Februar 2023 | 2023-02-20 | 53.06 kB | 53 060 | AS 2023 75, Nr. 27 vom 17. Februar 2023 | **3 days later** |
| 2023-07-01 | `kTgiv8VUDAIm` | 26. Juni 2023 | 2023-06-26 | 213.16 kB | 213 162 | AS 2023 313 vom 23. Juni 2023 | **3 days later** |
| 2023-11-01 | `ugLbCOyBn6Rt` | 25. Oktober 2023 | 2023-10-25 | 185.11 kB | 185 111 | AS 2023 603 vom 25. Oktober 2023 | same day |
| 2024-01-01 | `M10rHsjTEvKJ` | 19. Dezember 2023 | 2023-12-19 | 150.72 kB | 150 717 | AS 2023 807 vom 19. Dezember 2023 | same day |
| 2024-07-01 | `ZgI8A0wqAPPC` | 24. Juni 2024 | 2024-06-24 | 79.95 kB | 79 953 | AS 2024 303 vom 24. Juni 2024 | same day |
| 2025-01-01 | `wNImkldiaydS` | 23. Dezember 2024 | 2024-12-23 | 160.87 kB | 160 870 | AS 2024 788 vom 23. Dezember 2024 | same day |
| 2025-07-01 | `8dMJK4PMfF-t` | 25. Juni 2025 | 2025-06-25 | 208.82 kB | 208 825 | AS 2025 419 vom 25. Juni 2025 | same day |
| 2026-01-01 | `0qHwQnPwQLSf` | 19. Dezember 2025 | 2025-12-19 | 235.86 kB | 235 862 | AS 2025 851 vom 19. Dezember 2025 | same day |
| 2026-07-01 | `4UyRNXXha5kI` | 24. Juni 2026 | 2026-06-24 | 206.60 kB | 206 596 | AS 2026 336 vom 24. Juni 2026 | same day |
| handbuch-v2.0 | `OawJfMSeS6na` | 11. Juni 2026 | 2026-06-11 | 542.25 kB | 542 252 | none | its title page prints «Ausgabe vom 1. Juli 2026» |

Compared in 17 of 17: the ids are those of the manifests; each link is the manifest's `source_url`; each date equals the one the coordinator read on 20 Dec 2026; each printed size is the byte length of the original divided by 1000 and rounded to two decimals. The one exact half, 208 825 bytes, is printed 208.82 kB, so the size check accepts either rounding at a half (`printed_size_fits`, `tools/commentary_rag/passage_index.py:345`).

**What the title pages print.** The column «AS publication» is what each commentary's title page (page 1, read by script, only the lines naming the AS) gives as the publication of the amendment in the official compilation. Every date there belongs to the amendment, none to the commentary itself, as the record of the morning found. Each entry of the dates file keeps this in its `checked` text, so that earlier check is not lost.

## The five commentaries whose page date differs from the AS date

- **Three to six days later (3):** 2022-01-01 (6 days), 2023-03-01 (3), 2023-07-01 (3). The page dates the commentary a few days after the AS publication of the amendment, still before the amendment took effect.
- **After the amendment took effect (2):** 2021-02-01 (page 18 March 2021, in force 1 Feb 2021) and 2022-08-01 (page 24 Aug 2022, in force 1 Aug 2022). A file dated after its amendment took effect cannot be one published before it. By the coordinator's reading, these two are later versions the BAG put in place of an earlier one; one capture shows one file per link, so this record cannot show an earlier file.
- The dates are recorded as the page shows them and not corrected toward the AS date. **The date means: when the BAG published this file,** the file whose bytes the index holds.

## The handbook's two dates

- **Publication date: 2026-06-11**, the date the page prints beside the file.
- **Issue date: 2026-07-01**, «Ausgabe vom 1. Juli 2026» on its title page. It stays the start of the handbook's validity, still an assumption: no source states when the handbook takes effect. The dates file keeps the label `handbuch-v2.0`, the title, the effective date and that date's title-page quote; ingest still finds the quote on page 1.
- The morning's record recorded 2026-07-01 as the handbook's publication date. That was its issue date.

## How a date from the page is checked

- **Loader** (`load_index_dates`, `passage_index.py:610`): a page-sourced date is admitted only when the record it names is pinned by SHA-256 in `page_records` and its bytes have that hash, the record is of the same capture (page URL, capture URL, timestamp), it holds an entry for the document's link, and that entry prints the same date and size. The printed date must be one German date and exactly the publication date. The record is strict (`PageEntry`, `PageRecord`, lines 416 to 495): unknown keys, two entries for one link, a link without its document id, a size not of the form `235.86 kB` refuse. The page is admitted for publication dates only: an effective date still needs its title-page quote. Only the loader's result dates a source: a dates file parsed past it dates none.
- **Sources** (`with_dates` and `supporting_sources`, lines 699 and 738): a page entry listed at another link than the document's manifest URL refuses; each source takes the page record its date relies on (path and pinned SHA-256).
- **Ingest** (`_page_date_problems`, `passage_index.py:361`): the ingest reads the pinned page record again, checks its SHA-256 and the entry, and the printed size must fit the length of the verified bytes; a source without its record refuses. Any of these refuses before anything is written. A title-page quote is still checked on page 1.
- **A changed date** (`_check_stored_dates`, line 1823): an index that holds another publication date for the same bytes refuses the ingest (see Step 0), checked before the document is read and again inside the publishing transaction, under the write lock (line 1730), so an ingest that records the same bytes meanwhile cannot make the date a duplicate.
- **Selection** (`select_documents`, line 2585): the documents a search with given filters ranks, from their metadata alone, with the same notices; a document without passages counts.

Tests (`tools/commentary_rag/test_passage_index.py`, lines 1497 to 1730): a date without its pinned record, a record of another capture, an entry with another date or size, an unknown key, a link elsewhere, a size off by 10 bytes either way at ingest, a dates file parsed past the loader, a source without its record, a record changed after loading, a changed date, an undated ingest of the same bytes in between, the size rule on the real sizes, and the selection. Fourteen rules were reverted in turn (the pin, the hash, the capture, the date, the size in the record and at ingest, the link in both loaders, the printed date, the changed date, the loader's mark, the record at ingest, its hash there, the check under the lock); each made a test fail.

## Step 0: what a date stated later did to an indexed document

A document row, with its publication date, is written once per SHA-256 (ADR-031). Before this change an ingest of the same bytes with a new date reported a duplicate, published nothing and refused nothing: the index kept the old date without a word, and a search read that. So `handbook-r2.db` still holds what it was built with: 16 documents with null and the handbook with 2026-07-01 (read-only query on 2026-12-20). A changed date now refuses the ingest, «a changed date needs a new index, not an ingest», and the dates reach the index through a new one.

## Measurement a: the default searches rank as before

The new revision (`index-dates-r2.db`, built by the code after the review correction) was built from the same development-eligible sources (16 commentaries and the handbook) with the same exclusion list (frozen, content `6aa7c8d26d24...`) and the same settings (`33ac9f5055d4...`) as `handbook-r2.db`. Every dev ranking, with default arguments for the date filters, was compared with the record of `handbook-r2.db` (`handbook-record-r2.json`) of the same role set, case, mode and method, by passage and order (`run_index_eval.py --same-as`):

- `roles=["kommentar"]`: **116 of 116 rankings equal**, the component scores too in 116.
- `roles=["kommentar", "handbuch"]`: **116 of 116 rankings equal**, the scores too in 116.
- No ranking missing on either side. The commentary-only rankings also equal the baseline of the morning in 116 of 116, the parity with `retrieval.Retriever` holds in 63 of 63, the displacement counts are those of the morning (23 rankings with a handbook passage in the top 5), and the 16 summary rows of each role set are equal but for the latencies.

## Measurement b: the publication filter separates the documents

Among the 17 documents of the new revision (both roles), the documents a selection keeps (`select_documents`, a document without passages included; `run_index_eval.py --published-by`):

| Filter | Documents selected | Left out |
|---|---|---|
| `published_by="2022-06-30"` (between 2022-06-23 and 2022-08-24) | 4 of 17 | the 13 published from 2022-08-24 on |
| `published_by="2023-12-31"` (between 2023-12-19 and 2024-06-24) | 11 of 17 | the 6 published from 2024-06-24 on, the handbook among them |
| `published_by="2026-06-15"` (between the handbook, 2026-06-11, and 2026-07-01's commentary, 2026-06-24) | 16 of 17 | the commentary of 2026-07-01 |
| `publication_known=True` | 17 of 17 | none |

In `handbook-r2.db` 16 of 17 documents carry no date (read-only query); by the filter's rule, tested offline, a bound keeps such a document as unknown and `publication_known=True` leaves it out. These counts say which documents a date filter selects; they say nothing about ranking quality or answers.

## The existing indexes and the new one

- **Unchanged** (SHA-256 and row counts before and after this work): `baseline.db` (`700957cca061...`; 16 documents, 130 embeddings, 140 passages, 2 revisions) and `handbook-r2.db` (`55668d3aaa0f...`; 17 documents, 210 embeddings, 221 passages, 2 revisions), in `evidence-raw/2026-12-20-index-handbook/` beside the checkout.
- **New:** `evidence-raw/2026-12-20-index-dates/index-dates-r2.db` (`22e148a27917...`), outside the repository. Revision 1 holds January 2026, revision 2 all 17 documents (221 passages, 210 embeddings); a repeated ingest of all 17 published nothing and embedded nothing. All 17 documents of revision 2 carry the page's date (read-only query). Record: `index-dates-record-r2.json` (`cba3cb20f58c...`, recorded 2026-12-20T16:01:06Z at branch commit `4512bd4` of this change), console `index-dates-console-r2.txt`, in the same folder. `index-dates.db` (`ec6acd3e49c7...`) and `index-dates-record.json` (`815e7ba99ec1...`, 15:30:53Z, branch commit `a3799ec`) are the first run, before the review correction: the same 232 rankings with the same scores, the same counts and the same 17 dates. They stay outside the repository because they list the locked parts of the split.

## Review

One read-only Codex review (model `gpt-6.3-astra`, reasoning effort `ultra`, codex-cli 0.179.0) of `ed85e83..f90c94f` against the ticket's acceptance criteria (the 17 dates traceable to the committed record, the strict loader, no ranking change with default arguments and no locked or sealed document let in, the separation by publication date, no page text beyond the 17 entries, the product unchanged, the documentation backed), with the diff and its neighbouring code and manifests; no original, no exclusion list, no record, no web page. It found the 17 assignments, the pin and the counts 4, 11, 16 and 17 consistent, and reported three findings, none with a reproduction on the pinned data:

- **A dates file parsed past the loader** (P2): `IndexDates.model_validate_json` accepted the dates file without its page record, `with_dates` took its dates, and ingest checked only the size. **Correction** (`4512bd4`): only a dates file read with `load_index_dates` dates a source, each source carries the pinned record, and ingest reads that record again. Test `test_ingest_admits_a_page_date_only_with_its_pinned_record_checked`: red before (no refusal), green after.
- **Two ingests at once** (P2): an undated ingest of the same bytes publishing between the dated ingest's check and its transaction turned the new date into a duplicate. **Correction** (`4512bd4`): the comparison runs again under the write lock. Test `test_a_date_stated_while_another_ingest_records_the_bytes_undated_is_refused`: red before (no refusal), green after.
- **The measurements and the product index** (P3): the limits said every published measurement read through the product index, which `run_index_eval.py` does not. **Correction:** the limit and row Z-04 now say that the product searches through the product index and that only `run_index_eval.py` with `--dates` reads the dates file.

**Recheck of the corrections only** (`f90c94f..61bbe9d`; model `gpt-6.3-astra`, reasoning effort `ultra`, codex-cli 0.179.0, read-only, with the changed files, the dates file, the page record and the three manifests): all three resolved, no new defect against the criteria. The recheck could not compare the printed sizes with the originals, which were not in its checkout; this record compares them in 17 of 17.

## Limits

- **One capture.** Every date comes from one archived copy of the page, of 28 July 2026. The coordinator saw the same dates for 10 and 13 of the commentaries in two older captures of the former BAG page (2023-12-10 and 2025-02-11); those were not fetched here, because Erhan's admission covers this one capture.
- **The BAG's date for this file, not proof of first publication.** Two commentaries carry a date after their amendment took effect: the date of the file in place, not of the first file.
- **SQLite only** for this record; no PostgreSQL run.
- **The handbook's validity is still assumed:** valid from its issue date, with no end, no source states when it takes effect.
- **The product is not switched.** `product_index.py`, through which the product searches commentary passages, does not read the dates file, so the product's searches are unchanged; of the index measurements only `run_index_eval.py` with `--dates` reads it, as the handbook record and this record do. Switching the product is Erhan's decision.
- **Dev cases only** for measurement a; no result on answers with the handbook or on whether a date filter helps an answer.

## Reproduce

```bash
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python -m pytest tools/commentary_rag -q
curl -sS -o capture.html.gz 'https://web.archive.org/web/20260728131604id_/https://www.bag.admin.ch/de/analysenliste-al'
shasum -a 256 capture.html.gz
gzip -dc capture.html.gz | shasum -a 256
HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python tools/commentary_rag/run_index_eval.py --exclusions <exclusions.json> --sqlite <index-dates.db> --reranker BAAI/bge-reranker-v2-m3 --dates data/manifests/index-dates/bag-al-index-dates.json --handbook --roles kommentar --roles kommentar,handbuch --baseline <baseline-record.json> --same-as <handbook-record-r2.json> --published-by 2022-06-30 --published-by 2023-12-31 --published-by 2026-06-15 --out <index-dates-record.json>
```

The two hashes must be the record's `body_sha256` and `html_sha256`; the extraction rule is the record's `extraction`. The exclusion list and the two earlier records are those of the record of the morning; the database file must not exist before its run.
