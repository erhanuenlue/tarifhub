# Z1 passage index: PostgreSQL/pgvector, incremental and revision-aware, measured on the dev cases

Measurement record for the Z1 passage index ([ADR-031](../adr/031-passage-index.md), accepted on 2026-12-12; when this page was written it was only proposed): the BAG commentaries in a revision-aware index in PostgreSQL with pgvector, ranked by the pilot's BM25, multilingual-e5 and RRF code, optionally re-scored by a local cross-encoder. Captured on 2026-12-02 on the macOS host (Apple M1 Pro, Python 3.13.12), against a disposable PostgreSQL 16.14 with pgvector 0.8.2 (a tmpfs database started for this run, removed afterwards), with the models from the local Hugging Face cache. No LLM call, no paid call (USD 0), no change to `db/` or `services/`. **Retrieval only: nothing here measures answers, extraction or citation faithfulness.**

## What was and was not done

| Done and measured here | Not done |
|---|---|
| The 14 November baseline reproduced from the hash-verified PDFs, compared case by case | A held-out test: the eight cases are the public dev cases D1 to D6, U1, U2 |
| A development snapshot of all 16 commentaries 2021 to 2026, ingested incrementally, under the frozen family split | Locked sources indexed: the path exists and is tested with a synthetic document only |
| Every dev case ranked in four modes, by BM25, dense, hybrid and hybrid plus reranker; parity with the in-memory pilot checked for every ranking | Documents other than commentaries (amendments, lists, handbook): no parser for them in the index yet |
| Coverage and omissions per document; latency per search | The reranker decision: the Z1 rule asks for the extended dev set, which does not exist yet (25 December 2026: the set exists and the decision is made, see the addendum at «Reranker» in [step 4](#step-4-retrieval-on-the-dev-cases)) |

## Sources and the split

- **2026:** the two commentaries of `data/manifests/bag-al.json` (January `0d335bd46ade...`, July `fe1856df9f7d...`).
- **2021 to 2025:** the 14 commentaries pinned in `data/manifests/bag-al-commentaries-2021-2023.json` and `data/manifests/bag-al-2024-2025.json`, every effective date on or before 2025-07-01. Fetched again from bag.admin.ch on 2026-12-02 into an empty folder: 14 of 14 answered HTTP 200 with exactly the pinned SHA-256 (2 769 832 bytes in all); nothing was extracted from the fetched copies. No other URL was fetched; the BAG page inventory and anything of 2027 were not used.
- **Locked material:** the shared family split was frozen at 2026-12-02T15:51:40Z (`split.json` SHA-256 `01c8f767473f...`). Its five test families map to five exclusion entries in four commentaries (2022-01-01, 2023-01-01, 2024-01-01, 2025-01-01): their sections and, in addition, every page on which a test family's sentences stand. The reserved sealed-2027 slot seals every source effective on or after 2027-01-01, without listing any of it. Until the split was frozen, a provisional list locked every pre-2026 commentary as a whole; it was replaced before any measurement.

## Step 1: the baseline reproduced

`run_eval.py` ran from a git archive of `39349c8` and was compared with `results/2026-11-14-retrieval-corrected.json`. Of the tool files the two records pin, `retrieval.py`, `evaluation.py` and `cases.json` are identical; `corpus.py` (`38a1572daf52` then, `f8abef121482` now, which adds the optional `editions` filter of ADR-029) and `run_eval.py` (`0426def70d8a` then, `ada4ccf0e23a` now) differ. The result is the same: settings that differ none; passages 0 removed, 0 added, 0 changed, 40 unchanged (same IDs, text and context hashes); every summary row and every case unchanged. Records: `results/2026-12-02-z1-baseline-reproduction.json` (`36629a73bdfc...`) and `results/2026-12-02-z1-baseline-reproduction-compare.json` (`0d964f42dc50...`).

## Step 2: incremental ingest of the real commentaries

| Step | Revision | Documents | Embeddings computed | Seconds |
|---|---|---|---|---|
| January 2026 only (a new file) | 1 published | 1 added | 11 | 2.0 |
| All 16 sources | 2 published, parent 1 | 15 added, January a duplicate | 119 | 11.0 |
| All 16 sources again | none (no change) | 16 duplicates | 0 | 1.2 |

Revision 2 holds 16 documents and 140 passages. The correction at the same URL and the old citation after it have no real case yet (no BAG document was corrected); the offline tests cover them.

## Step 3: coverage and omissions (revision 2)

| Edition | Pages | Passages | Pages without a passage, by reason |
|---|---|---|---|
| 2021-02-01 | 3 | 0 | front matter 2, table of contents 1 |
| 2021-07-01 | 4 | 0 | front matter 3, table of contents 1 |
| 2022-01-01 | 5 | 4 | front matter 1, table of contents 1, locked by the split 2 (pp. 4, 5) |
| 2022-07-01 | 6 | 17 | front matter 1, table of contents 1 |
| 2022-08-01 | 3 | 3 | front matter 1, table of contents 1 |
| 2023-01-01 | 5 | 10 | front matter 1, table of contents 1, locked by the split 1 (p. 5) |
| 2023-01-01-urgent | 3 | 4 | front matter 1, table of contents 1 |
| 2023-03-01 | 3 | 3 | front matter 1, table of contents 1 |
| 2023-07-01 | 4 | 8 | front matter 1, table of contents 1 |
| 2023-11-01 | 4 | 5 | front matter 1, table of contents 1 |
| 2024-01-01 | 6 | 12 | front matter 1, table of contents 1, locked by the split 1 (p. 6) |
| 2024-07-01 | 6 | 20 | front matter 1, table of contents 1 |
| 2025-01-01 | 4 | 4 | front matter 1, table of contents 1, locked by the split 1 (p. 3) |
| 2025-07-01 | 5 | 10 | front matter 1, table of contents 1 |
| 2026-01-01 | 5 | 11 | front matter 1, table of contents 1 |
| 2026-07-01 | 8 | 29 | front matter 1, table of contents 1 |

- No page lacked extractable text (all native PDF text), so no page was marked «nicht maschinell lesbar»; no document was skipped whole.
- The two 2021 commentaries have no numbered headings: the index holds them with zero passages, and a search over them returns the notice «keine Passagen» instead of an empty list (seen in the all-editions runs).
- The locked parts stayed out of the store, checked on the SQLite index of the final run: no stored passage of the four documents lies on a locked page or in or below a locked section, and the 130 embeddings are exactly the 130 distinct texts of the stored passages (none of a locked part).
- The 2022-08-01 commentary is not among the split's records, so no family of it can be test; it is development material here (a decision for Erhan, see the report).
- The 2026 passages are the baseline corpus: the same 40 passage IDs (11 and 29), each with the same text and context SHA-256 as `results/2026-11-14-retrieval-corrected.json` (checked on the SQLite index of the final run).

## Step 4: retrieval on the dev cases

Every ranking without the reranker was checked against `retrieval.Retriever` on the baseline corpus: **63 of 63 identical top-10 lists**. PostgreSQL and SQLite gave identical top-10 lists in all 87 rankings both ran. Top 5 scored, as the baseline; Recall@10 added.

- **edition_filter:** the case's target editions, as the baseline.
- **no_filter:** both 2026 editions, as the baseline.
- **as_of:** no edition filter, only the documents in force on the case's reference date (D1, D2, D4, U1, U2).
- **all_editions:** every edition of the development snapshot, 2021 to 2026, unfiltered.

The temporal error rate follows `temporal_cases.json`, frozen before the run (`b3ab2a946a9a...`): per top-5 hit of a case with a reference date, a validity error when the document is not in force on that date, and a role error when the case asks for a value (U1 only) and the hit is not an official amendment or list. In a corpus of commentaries every U1 hit is a role error, so the role part is 5 of 25 in every row.

| Method | Mode | Recall@5 (cases) | Recall@10 | MRR@5 | Both-edition coverage@5 (cases) | Wrong-edition@5 | Temporal error rate@5 | Validity errors | Role errors |
|---|---|---|---|---|---|---|---|---|---|
| bm25 | edition_filter | 0.875 (6) | 0.917 | 0.875 | 0.000 (1) | 0/35 | 5/25 = 0.200 | 0 | 5 |
| dense | edition_filter | 0.750 (6) | 0.917 | 0.708 | 1.000 (1) | 0/35 | 5/25 = 0.200 | 0 | 5 |
| hybrid | edition_filter | 0.833 (6) | 1.000 | 0.722 | 1.000 (1) | 0/35 | 5/25 = 0.200 | 0 | 5 |
| hybrid+rerank | edition_filter | 1.000 (6) | 1.000 | 1.000 | 1.000 (1) | 0/35 | 5/25 = 0.200 | 0 | 5 |
| bm25 | no_filter | 0.875 (6) | 0.917 | 0.875 | 0.000 (1) | 8/35 | 10/25 = 0.400 | 6 | 5 |
| dense | no_filter | 0.750 (6) | 0.917 | 0.617 | 1.000 (1) | 11/35 | 12/25 = 0.480 | 8 | 5 |
| hybrid | no_filter | 1.000 (6) | 1.000 | 0.681 | 1.000 (1) | 10/35 | 11/25 = 0.440 | 7 | 5 |
| hybrid+rerank | no_filter | 1.000 (6) | 1.000 | 1.000 | 1.000 (1) | 5/35 | 8/25 = 0.320 | 3 | 5 |
| bm25 | as_of | 0.833 (3) | 0.833 | 0.750 | n/a (0) | 0/25 | 5/25 = 0.200 | 0 | 5 |
| dense | as_of | 0.500 (3) | 0.833 | 0.417 | n/a (0) | 0/25 | 5/25 = 0.200 | 0 | 5 |
| hybrid | as_of | 0.667 (3) | 1.000 | 0.444 | n/a (0) | 0/25 | 5/25 = 0.200 | 0 | 5 |
| hybrid+rerank | as_of | 1.000 (3) | 1.000 | 1.000 | n/a (0) | 0/25 | 5/25 = 0.200 | 0 | 5 |
| bm25 | all_editions | 0.833 (6) | 0.875 | 0.756 | 0.000 (1) | 20/40 | 13/25 = 0.520 | 11 | 5 |
| dense | all_editions | 0.625 (6) | 0.792 | 0.408 | 0.000 (1) | 26/40 | 17/25 = 0.680 | 16 | 5 |
| hybrid | all_editions | 0.750 (6) | 0.875 | 0.528 | 0.000 (1) | 22/40 | 15/25 = 0.600 | 12 | 5 |
| hybrid+rerank | all_editions | 0.958 (6) | 1.000 | 0.917 | 1.000 (1) | 17/40 | 11/25 = 0.440 | 8 | 5 |

- **Baseline equality:** BM25, dense and hybrid in edition_filter and no_filter equal the baseline to the last digit (hybrid: 0.833 and 0.722 with the filter; 1.000, 0.681 and 10 of 35 wrong-edition passages without it).
- **D1** (the demo case): hybrid with the July filter ranks the two section 2.5 passages 6 and 7, so Recall@5 is 0 and Recall@10 is 1. With the reranker they are ranks 1 and 2, as P04 found on 2026-12-01.
- **Reranker** (`BAAI/bge-reranker-v2-m3`, max_length 512, top 20 re-scored): Recall@5 0.833 to 1.000 and MRR@5 0.722 to 1.000 with the filter; wrong-edition passages 10 to 5 of 35 without it. These are six AI-drafted dev cases, already used to correct the corpus. The Z1 rule (adopt the reranker when Recall@5 rises by at least 0.05 on the extended dev set and the temporal error rate does not rise) cannot be applied until that set exists.
  **25 December 2026:** the set exists now. On 76 frozen questions the mean Recall@5 is 0.985 for the hybrid and 0.982 with the reranker, and no passage of another edition can appear: the rule is not met and the reranker is not adopted ([search questions, in German](2026-12-25-search-questions/README.md#die-regel-vom-2-dezember-fur-den-reranker)).
- **as_of** keeps every older edition out: no validity error in any method. Its means cover three cases with evidence (D1, D2, D4), so they do not compare with the six-case rows.
- **all_editions** shows why the filter matters once older editions are indexed: hybrid Recall@5 drops to 0.750, 22 of 40 top-5 passages come from another edition, and 12 of 25 hits fail validity. The reranker recovers Recall@5 (0.958) but still leaves 17 of 40 from other editions.

## Latency

| Search | PostgreSQL mean (max), ms | SQLite mean (max), ms |
|---|---|---|
| hybrid, edition_filter | 55.2 (63.7) | 31.0 (44.8) |
| hybrid, all 16 editions | 95.2 (101.0) | 51.8 (64.1) |
| hybrid plus reranker, edition_filter | 1 446 (3 798) | not run |

Each search embeds its query with e5 on the M1 (mps); the first search of each query also pays for a new input shape (the BM25 rows, run first, show it). Model loading: e5 6.0 s, reranker 3.4 s.

## Tests

- Offline pilot suite with the new files: 1 103 passed, 0 skipped on the main tree; 1 201 passed on the export of `39349c8`.
- With `TARIFHUB_PG_TEST_URL` set to the disposable server: 1 219 passed, 0 skipped. The 18 index tests that open a database also ran on PostgreSQL, each in a scratch database dropped afterwards.
- Covered by tests:
  - a new file, a duplicate, a correction at the same URL, an old citation after the update;
  - an edition without passages, a page without text, a query over the model limit;
  - locked documents, sections and pages, a source locked later, the frozen-settings path, a refused ingest;
  - two concurrent ingests of one document. This test fails when the write lock is removed (checked once on SQLite).

## Limits

- **Dev cases only:** eight AI-drafted cases; one of them needs both editions (both-edition coverage rests on D6 alone); no held-out question.
- **Commentaries only:** amendments, full lists and the handbook have no parser in the index yet, so the role filter and the role part of the temporal error rate have one role to work with.
- **Publication dates:** not in the manifests; the field is null for every document.
- **The split's unit:** the exclusions follow the split's section and page keys, which come from a heuristic section assignment upstream; the page locks are the safeguard.

## Reproduce

```bash
UV_PROJECT_ENVIRONMENT=<venv> uv run --project services/ingestion --frozen --extra ai --extra dev \
  python -m pytest tools/commentary_rag -q                     # add TARIFHUB_PG_TEST_URL for the Postgres legs
HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT=<venv> uv run --project services/ingestion --frozen \
  --extra ai --extra dev python tools/commentary_rag/run_index_eval.py \
  --exclusions <exclusions.json> --reranker BAAI/bge-reranker-v2-m3 --out <record.json>
```

The exclusion list comes from the frozen split with `passage_index.exclusions_from_split`; the database URL is read from `TARIFHUB_PG_TEST_URL` (a disposable server only) and never recorded. Record: `results/2026-12-02-z1-passage-index.json` (`44734f889cb9...`, PostgreSQL run with the reranker, recorded 2026-12-02T16:33:58Z; settings hash `516ee11b08bc...`).

Added on 27 December 2026: words naming the tooling of an installation removed on 13 December 2026 were replaced in 1 line of this page. Nothing measured changed. Commit `49531197` holds the page before the edit.

Added on 27 December 2026, on parity with the in-memory pilot: two sentences of this page, "checked for every ranking" and "Every ranking without the reranker", leave out that the rankings over all editions were not part of that check. The 63 rankings compared are those with the edition filter, without a filter and at the reference date. No figure changes.
