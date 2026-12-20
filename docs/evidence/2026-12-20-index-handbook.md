# The handbook in the passage index: publication dates, date filters, and what the handbook changes on the dev cases

Measurement record for checklist row Z-04 ([ADR-031](../adr/031-passage-index.md), addendum 2026-12-20). Interim report 1 promised that the passage index filters by source role and by publication, import and validity date, and that it imports the «Handbuch zur Analysenliste» (AL handbook, version 2.0). Until now only the commentary role was indexed and the publication date was null for every document. This record shows the handbook in a new index revision beside the 16 commentaries, the publication dates and where they come from, the new search filters, and two measurements on the public dev cases. Captured on 2026-12-20 on the macOS host (Apple M1 Pro, Python 3.13.12), on SQLite, with the models from the local Hugging Face cache. No LLM call, no paid call (USD 0), no change to `db/` or `services/`. **The product is not switched:** it still indexes and searches the commentaries only.

*Later the same day: the publication dates of this page are superseded by the dates the BAG page prints for each of the 17 documents, and the handbook's 2026-07-01 is its issue date, not its publication date: [2026-12-20, dates from the BAG page](2026-12-20-index-dates.md).*

## What was and was not done

| Done and measured here | Not done |
|---|---|
| The handbook cut into 81 citable passages by its own headings, page and section kept, within the token budget | A second handbook edition: one edition exists, so the handbook's validity end is never exercised on real data |
| A publication date for every indexed document where its own title page states one, with the quote; null and the check made for the others | The BAG web pages that publish the documents: not consulted (see Publication dates) |
| Search filters by role, publication date, recording date and validity, each with tests | The product index: `product_index.py` still takes the commentaries only and searches `roles=["kommentar"]` |
| A new revision with all development-eligible sources, at a new location; the existing indexes unchanged | A PostgreSQL run: this measurement ran on SQLite only (Z1 showed PostgreSQL equal to SQLite in 87 of 87 rankings) |
| The commentary rankings compared with the commentary-only revision, and what the handbook changes, counted per ranking and per case | Any held-out question: the eight cases are the public dev cases D1 to D6, U1, U2 |

## Sources

All documents are read as their manifests pin them, hash-verified before any page is read. The commentaries are the 16 of the Z1 record ([2026-12-03](2026-12-03-z1-passage-index.md)). The handbook is listed in `data/manifests/bag-al.json` as a supporting document (it belongs to no edition).

| Edition or label | Role | SHA-256 | Pages | Passages in revision 2 | Publication date |
|---|---|---|---|---|---|
| 2021-02-01 | kommentar | `a7c96207da38...` | 3 | 0 | null |
| 2021-07-01 | kommentar | `c76525fc43e0...` | 4 | 0 | null |
| 2022-01-01 | kommentar | `b78ec1085364...` | 5 | 4 | null |
| 2022-07-01 | kommentar | `2e6597805068...` | 6 | 17 | null |
| 2022-08-01 | kommentar | `54035bcea99d...` | 3 | 3 | null |
| 2023-01-01 | kommentar | `84e9faeba521...` | 5 | 10 | null |
| 2023-01-01-urgent | kommentar | `cea4474d4e30...` | 3 | 4 | null |
| 2023-03-01 | kommentar | `46df5eae462b...` | 3 | 3 | null |
| 2023-07-01 | kommentar | `3757f895997a...` | 4 | 8 | null |
| 2023-11-01 | kommentar | `23247baa8e6e...` | 4 | 5 | null |
| 2024-01-01 | kommentar | `b0517c510d68...` | 6 | 12 | null |
| 2024-07-01 | kommentar | `3e3e9017c4ae...` | 6 | 20 | null |
| 2025-01-01 | kommentar | `aa16093c7b5b...` | 4 | 4 | null |
| 2025-07-01 | kommentar | `ae9e480c177c...` | 5 | 10 | null |
| 2026-01-01 | kommentar | `0d335bd46ade...` | 5 | 11 | null |
| 2026-07-01 | kommentar | `fe1856df9f7d...` | 8 | 29 | null |
| handbuch-v2.0 | handbuch | `ba54b9249691...` | 20 | 81 | 2026-07-01 |

Passages per role: kommentar 140 (as in Z1), handbuch 81, together 221 in revision 2. The exclusion list is the one Z1 used: derived from the frozen family split (`split.json` `01c8f767473f...`, list content `6aa7c8d26d24...`), status frozen, sealed from 2027-01-01. The split names no part of the handbook, so the list locks nothing in it by section or page; the seal and any future entry by its hash apply to it exactly as to a commentary.

## The handbook cut

`tools/commentary_rag/handbook_passages.py` reads the handbook with `pdftotext -layout`, because the plain reading order separates some headings from their text. It cuts by the handbook's own headings:

- The table of contents (pages 2 and 3) lists 52 headings to three levels, each with its printed page. A line at the left margin that begins with the next listed number and carries the listed title's words is that heading, and it must stand on the listed page. A title may run on over lines in its own column and in another word order (heading 6.14 prints «Ärzte und Ärztinnen» where the table lists «Ärztinnen und Ärzte»).
- A numbered heading deeper than the table lists is taken when it is the first child or the next sibling of the heading before it: 10 such headings (3.2.2.1 to 3.2.2.3, 3.2.3.1 and 3.2.3.2, 7.1.1.1 and 7.1.1.2, 7.1.2.1 to 7.1.2.3).
- Every other line is text, also a line at the margin that begins with a number out of turn (a sentence on page 11 begins «2018 trat»).
- A line at the margin holding only the next footnote number opens the page's footnotes; each of the 4 footnotes (pages 14 and 19) is a passage of its own, without a section. A passage without a section is locked whenever any section of its document is (fail closed).
- The printed page number must equal the PDF page; it is the passage's page label.

All 52 listed headings were found in order, with no problem: page 1 is front matter, pages 2 and 3 the table of contents, pages 4 to 20 yield the 81 passages (53 whole sections of a page, 22 parts split at sentences, 2 at words, 4 footnotes). Text is divided as the commentaries' text is (`corpus._chunks`), and a piece over the token budget refuses the cut instead of being shortened. With the e5 tokenizer the passages hold 16 to 255 tokens; the budget is 256 and the model limit 512, so no passage is cut off by the model. (The tokenizer's warning «521 > 512» in the console comes from counting a whole block before it is divided, not from any embedded passage.) Passage keys, embeddings and revisions follow ADR-031: a passage key is `ba54b9249691/p<page>/s<section>/<piece>/<text hash>`, a footnote's `.../s-/fn<n>/...`; the 81 passages needed 80 new embeddings (two footnotes print the same text).

Ingest admits the role `handbuch` for a document of kind `handbook_pdf` only, and the role `kommentar` for a `commentary_pdf` only; any other pairing refuses the whole ingest.

## Publication dates

`data/manifests/index-dates/bag-al-index-dates.json` (`0daab489ea11...`) states, for each of the 17 indexed documents, the publication date and where it is printed, or null and what was checked. A date comes from a primary source only, the document's own dated title page, never from an effective date or a file time. The file is strict: a date without its quote, a quote that prints another date, an unknown key or a document without an entry refuses; at ingest, every quote must stand on page 1 of the verified bytes. The manifests themselves are unchanged, because their loaders refuse unknown fields.

- **Handbook:** 2026-07-01, from its title page: «Ausgabe vom 1. Juli 2026».
- **The 16 commentaries:** null. Each title page was read: every date it prints belongs to the amendment it comments on (the amending ordinance, its entry into force and, where printed, its publication in the official compilation AS), and none is a date of the commentary's own publication. Documents without a publication date: the commentaries of 2021-02-01, 2021-07-01, 2022-01-01, 2022-07-01, 2022-08-01, 2023-01-01, 2023-01-01-urgent, 2023-03-01, 2023-07-01, 2023-11-01, 2024-01-01, 2024-07-01, 2025-01-01, 2025-07-01, 2026-01-01 and 2026-07-01.
- The BAG web pages that publish the documents were not consulted: their listing pages also announce changes effective from 2027, the sealed material the protected evaluation must not see, and no BAG page with a publication date was already on record.

The handbook belongs to no edition. The dates file files it under the label `handbuch-v2.0`, valid from 2026-07-01, the date its title page gives as its issue. **This is an assumption:** no source states when the handbook takes effect. An edition filter selects it on the editions it is in force on (from the first effective date of the edition), and validity now runs within a role: a document ends where the next document of the same role starts, so the handbook ends no commentary and no commentary ends the handbook. For a revision of commentaries alone this is the validity of before.

## Search filters

`PassageIndex.search` takes, besides `editions` and `as_of`:

- `roles`: only the documents of these roles (existing). Without `roles` the search takes every role but the supporting ones: the handbook is searched only when `roles` names it, so a revision with the handbook answers a search without roles as a revision without it would;
- `published_by`: leaves out the documents published after that date. A document without a known publication date stays, as unknown, unless `publication_known=True` asks for known dates only (which also applies alone);
- `recorded_by`: only the documents the index first recorded on or before that date (UTC).

A new filter that leaves no document comes back with the notice `no_documents`, and so does any selection that no other notice explains (an edition label of the handbook with `roles=["kommentar"]`, or the handbook on an edition it is not in force on): never an empty list without a reason. With the default arguments the search selects what it selected before. The offline tests cover each filter: a role filter returns only that role; a publication bound leaves out a later document, keeps the null dates and drops them only when known dates are asked for; a recording bound separates two ingests a day apart; the defaults and bounds that every document meets return exactly the default search; and a revision with the handbook returns, with `roles=["kommentar"]` and without roles, the commentary-only revision's hits to the last score.

## Step 0: the baseline reproduced

`run_index_eval.py` ran on the unmodified code (commit `c87d855`) against a commentary-only revision, with the reranker and the exclusion list above. All 16 summary rows equal the Z1 table of [2026-12-03](2026-12-03-z1-passage-index.md) (Recall@5, Recall@10, MRR@5, both-edition coverage, wrong-edition passages, temporal, validity and role errors), and the index rankings equal `retrieval.Retriever`'s in 63 of 63. The Z1 record file is not in the repository, so the comparison is with its published table. Record: `baseline-record.json` (`0fac2c730a4a...`, settings `984f6cdaeaad...`).

## Measurement a: the commentary rankings are unchanged

The new revision holds the 16 commentaries and the handbook. Searched with `roles=["kommentar"]`, every dev ranking was compared with the baseline record's ranking of the same case, mode and method (the top 10 passages, by locator and passage key, in order):

- **116 of 116 rankings are equal**; in all 116 the component scores are equal too. No ranking is missing on either side.
- All 16 summary rows equal the baseline's, and the parity with `retrieval.Retriever` holds in 63 of 63.

## Measurement b: commentaries and handbook

The same 116 rankings with `roles=["kommentar", "handbuch"]`. The dev cases' evidence is commentary passages only, so a handbook passage never counts as evidence: Recall@5 and MRR@5 move only when commentary passages move. A handbook passage in the top 5 counts as a wrong-edition passage wherever that measure is defined, since its label is never a target edition.

| Method | Mode | Commentaries: Recall@5 (cases) | MRR@5 | Temporal errors@5 | Wrong-edition@5 | With the handbook: Recall@5 (cases) | MRR@5 | Temporal errors@5 | Wrong-edition@5 |
|---|---|---|---|---|---|---|---|---|---|
| bm25 | edition_filter | 0.875 (6) | 0.875 | 5/25 = 0.200 | 0/35 | 0.875 (6) | 0.742 | 5/25 = 0.200 | 2/35 |
| dense | edition_filter | 0.750 (6) | 0.708 | 5/25 = 0.200 | 0/35 | 0.708 (6) | 0.625 | 5/25 = 0.200 | 2/35 |
| hybrid | edition_filter | 0.833 (6) | 0.722 | 5/25 = 0.200 | 0/35 | 0.917 (6) | 0.681 | 5/25 = 0.200 | 2/35 |
| hybrid+rerank | edition_filter | 1.000 (6) | 1.000 | 5/25 = 0.200 | 0/35 | 1.000 (6) | 1.000 | 5/25 = 0.200 | 1/35 |
| bm25 | no_filter | 0.875 (6) | 0.875 | 10/25 = 0.400 | 8/35 | 0.875 (6) | 0.875 | 10/25 = 0.400 | 11/35 |
| dense | no_filter | 0.750 (6) | 0.617 | 12/25 = 0.480 | 11/35 | 0.708 (6) | 0.589 | 12/25 = 0.480 | 15/35 |
| hybrid | no_filter | 1.000 (6) | 0.681 | 11/25 = 0.440 | 10/35 | 0.917 (6) | 0.667 | 11/25 = 0.440 | 11/35 |
| hybrid+rerank | no_filter | 1.000 (6) | 1.000 | 8/25 = 0.320 | 5/35 | 1.000 (6) | 1.000 | 8/25 = 0.320 | 7/35 |
| bm25 | as_of | 0.833 (3) | 0.750 | 5/25 = 0.200 | 0/25 | 0.833 (3) | 0.483 | 5/25 = 0.200 | 0/25 |
| dense | as_of | 0.500 (3) | 0.417 | 5/25 = 0.200 | 0/25 | 0.500 (3) | 0.417 | 5/25 = 0.200 | 0/25 |
| hybrid | as_of | 0.667 (3) | 0.444 | 5/25 = 0.200 | 0/25 | 0.833 (3) | 0.528 | 5/25 = 0.200 | 0/25 |
| hybrid+rerank | as_of | 1.000 (3) | 1.000 | 5/25 = 0.200 | 0/25 | 1.000 (3) | 1.000 | 5/25 = 0.200 | 0/25 |
| bm25 | all_editions | 0.833 (6) | 0.756 | 13/25 = 0.520 | 20/40 | 0.750 (6) | 0.722 | 14/25 = 0.560 | 20/40 |
| dense | all_editions | 0.625 (6) | 0.408 | 17/25 = 0.680 | 26/40 | 0.458 (6) | 0.375 | 17/25 = 0.680 | 27/40 |
| hybrid | all_editions | 0.750 (6) | 0.528 | 15/25 = 0.600 | 22/40 | 0.750 (6) | 0.486 | 15/25 = 0.600 | 22/40 |
| hybrid+rerank | all_editions | 0.958 (6) | 0.917 | 11/25 = 0.440 | 17/40 | 0.958 (6) | 0.917 | 11/25 = 0.440 | 17/40 |

What moved, per question. A commentary passage is counted as displaced from the top k when it is in the commentary-only top k and not in the top k with the handbook. A commentary can also leave for another commentary: the handbook passages take places in the BM25 and dense lists that RRF fuses, and BM25's term statistics change with the pool. The counts are rankings (modes times methods) of each case; D3, D5 and D6 have no `as_of` ranking.

| Case | Rankings | A handbook passage in the top 5 | A commentary passage left the top 5 | Both | A handbook passage in the top 10 | A commentary passage left the top 10 | Both |
|---|---|---|---|---|---|---|---|
| D1 | 16 | 0 | 5 | 0 | 4 | 12 | 4 |
| D2 | 16 | 0 | 5 | 0 | 0 | 7 | 0 |
| D3 | 12 | 12 | 12 | 12 | 12 | 12 | 12 |
| D4 | 16 | 0 | 0 | 0 | 0 | 1 | 0 |
| D5 | 12 | 7 | 7 | 7 | 8 | 8 | 8 |
| D6 | 12 | 4 | 6 | 4 | 9 | 10 | 9 |
| U1 | 16 | 0 | 7 | 0 | 0 | 8 | 0 |
| U2 | 16 | 0 | 6 | 0 | 0 | 6 | 0 |
| **All** | **116** | **23** | **48** | **23** | **33** | **64** | **33** |

- In 23 of 116 rankings a handbook passage entered the top 5 (35 handbook passages in all), and in each of them a commentary passage left the top 5. In 25 further rankings a commentary passage left the top 5 with no handbook passage in it.
- At 10: a handbook passage in 33 rankings (97 handbook passages), a commentary passage left in 64.
- Nothing here says whether a handbook passage answers a dev question better or worse than the commentary passage it displaced: the dev cases have no handbook evidence. That needs cases with handbook evidence first.

## The existing index and the new one

- **Unchanged:** the product store the analyst API opens by default (`tarifhub-analyst-store.db` in the temporary folder, an earlier unprefixed index with 2 documents, 40 passages and one revision; SHA-256 `32e36384aeb4...` before and after) and the baseline revision of step 0 (`baseline.db`, 16 documents, 140 passages, 130 embeddings, 2 revisions; SHA-256 `700957cca061...` before and after). No product index of the current schema (`analyst_index_v3`) exists on this machine.
- **New:** `handbook-r2.db`, a SQLite file in the folder `evidence-raw/2026-12-20-index-handbook/` beside the checkout, outside the repository, built by the code after the review corrections. Revision 1 holds January 2026 (11 passages), revision 2 all 17 documents (221 passages, 210 embeddings for 210 distinct texts); the development pointer is at revision 2. A repeated ingest of all 17 published nothing and embedded nothing. No stored passage of the four documents the list locks in part lies in a locked part. One commentary passage there continues a section whose heading may stand on a locked page: it is stored without its section title (see Review). `handbook.db` in the same folder is the first run, at commit `db4476d` before the corrections; it carried that title.
- Records: `handbook-record-r2.json` (`03a845bec90b...`, recorded 2026-12-20T11:44:22Z at commit `6b83161`, settings `33ac9f5055d4...`), `handbook-record.json` of the first run (`d70f2a2f43cc...`, 11:13:52Z) and `baseline-record.json`, in the same folder. Both runs give the same 116 rankings in each measurement, the same summary rows and the same displacement counts; only the latencies differ. They stay outside the repository because they list the locked parts of the split.

## Tests

- Offline: `test_handbook_passages.py` (the cut: headings by the table of contents, run-on titles, out-of-turn numbers, footnotes, a missing or misplaced heading, a page number printed wrong, the token budget, one real PDF in layout), `test_passage_index.py` (role by kind, the handbook beside the commentaries, the seal and whole, section and page locks on the handbook path, the dates file, quotes on the title page, each filter, unchanged commentary rankings and defaults) and `test_run_index_eval.py` (a measurement by role set, the ranking comparison and the displacement counts).
- Six rules were reverted in turn to see the tests fail (the footnote lock, validity within a role, the supporting-document edition rule, and the three review corrections below); each made a test fail.
- The full offline suite on this machine (with the BAG originals): 4616 passed and 1 failed at commit `46cdf3c`. The failure was `test_liteparse_ocr.py`, whose diagnostic reads every JSON file directly in `data/manifests/` as a manifest: the dates file stood there. It moved to `data/manifests/index-dates/`, and the test passes. At commit `33f8ab3`: 4624 passed, 0 skipped, on this machine with the originals and in a clean clone without them and with an empty Hugging Face cache, as the CI job runs. After the targeted fix, at commit `a45580c`: 4626 passed, 0 skipped.

## Review

One read-only Codex review (model `gpt-6.3-astra`, reasoning effort `ultra`, codex-cli 0.179.0) of commit `46cdf3c` against the ticket's acceptance criteria, with the diff, the changed and neighbouring code, the manifests, the dates file, the handbook and page 1 of each indexed document; no other page of a commentary, no exclusion list and no record. It reported three findings; one correction round followed, and one recheck of the correction only (same model and effort, of commit `fdee10e`). For the two items that recheck left open, Erhan authorised a targeted fix on 2026-12-20 and one more recheck of the fix commits only:

- **A section title from a locked page** (P1, reproduced with a lock on a handbook page that the frozen list does not have): a passage continuing its section on the next page carried the heading printed on the locked page. A kept passage now carries no section title when a locked page lies between the text before its section and its own page (fail closed: a title printed on an open page may be withheld too). On the frozen list this applies to one commentary passage; titles are not ranked, so no ranking changes. An automated check of the correction found that a heading at the foot of a locked page above a page without text fell outside the first span; the span now starts at the text before the section. **Recheck: not resolved in one case.** A footnote counts as that text, so a heading at the foot of a locked page, followed by a page holding only footnotes, still falls outside the span (a failing test on a synthetic handbook with a lock the frozen list does not have). The frozen list locks nothing in the handbook, and no commentary passage lacks a section, so the case does not arise on the pinned data. **Fix** (`ffa475d`): only a passage with a section moves the page from which a heading may stand; a footnote stands below the text of its page. The recheck's layout is now a test (`test_a_page_of_footnotes_hides_no_heading_on_a_locked_page`): red before the fix (`('2.1', 'Vertrauliches Detail') == ('2.1', None)` failed), green after.
- **A search without roles took the handbook** (P2): on a revision with the handbook it ranked handbook passages among the commentaries. A supporting role is now searched only when named. **Recheck: resolved.**
- **An empty selection without a notice** (P3): the handbook's label with `roles=["kommentar"]`, or the handbook on an edition it is not in force on. It now comes with `no_documents`. **Recheck: resolved for these cases, not where no document is selectable at all** (a `permitted` that refuses every document, or a revision whose only document a whole lock withdraws): such a search still returned no hit and no notice, as before this change. **Fix** (`a45580c`): it now returns `no_documents` («Keine Dokumente in Revision N, die diese Suche lesen darf.»). Test `test_a_search_with_no_document_to_read_says_so`: red before the fix (`[] == ['no_documents']` failed), green after.
- **The dates file:** its move out of the folder `liteparse_ocr` reads: **Recheck: resolved.**
- **Recheck of the fix commits** (`ffa475d` and `a45580c` only; model `gpt-6.3-astra`, reasoning effort `ultra`, codex-cli 0.179.0, read-only, on their diff from `4978996` with the touched files, the handbook cutter and the commentary parser): both items resolved, no new defect against the criteria (commentary rankings and hits unchanged, locked material kept out, product search unchanged apart from the handbook's import-report reason), no P1.

## Limits

- **One handbook edition, its validity assumed:** valid from its issue date, with no end; no second edition tests the end on real data.
- **The product is not switched.** `product_index.py` indexes the commentaries only and searches `roles=["kommentar"]`. Switching it is Erhan's decision and more than one line there: its `ingest` would take the supporting handbook with the dates file, `IndexRetriever.rank` would search `roles=["kommentar", "handbuch"]`, the product cut (`product_passages.cut`, written for the commentaries) would have to leave the handbook's passages as they are, the holdout lock would have to admit the handbook's label, and the changed cut needs a new product schema. Its import report now says of the handbook «im Passagenindex erfasst (Rolle handbuch), im Produktindex noch nicht» (`a45580c`). Erhan decided on 2026-12-19 that the product keeps the commentaries only until after the demo.
- **Dev cases only,** eight AI-drafted cases without handbook evidence; the displacement counts say what moved, not whether it helps.
- **SQLite only** for this record, e5 on the M1 (mps).
- **A lock added after a passage was first stored** withholds that passage's title only in a new index: the index keeps a stored passage as it is. The frozen exclusion list adds no lock.
- **Publication dates** come from title pages only; the commentaries' own publication dates would need the BAG page that publishes each, which was not consulted.

## Reproduce

```bash
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python -m pytest tools/commentary_rag -q
HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python tools/commentary_rag/run_index_eval.py --exclusions <exclusions.json> --sqlite <baseline.db> --reranker BAAI/bge-reranker-v2-m3 --out <baseline-record.json>
HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python tools/commentary_rag/run_index_eval.py --exclusions <exclusions.json> --sqlite <handbook.db> --reranker BAAI/bge-reranker-v2-m3 --dates data/manifests/index-dates/bag-al-index-dates.json --handbook --roles kommentar --roles kommentar,handbuch --baseline <baseline-record.json> --out <handbook-record.json>
```

The first run uses the code before this change (commit `c87d855`); the second the code of this change. The exclusion list comes from the frozen split with `passage_index.exclusions_from_split`; neither database file may exist before its run.
