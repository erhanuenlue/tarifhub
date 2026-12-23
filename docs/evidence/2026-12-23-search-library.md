# The search library: transformers 5.11.0 against 5.25.1

The search of the Change Analyst runs on transformers 5.25.1 since the merge commit of
[pull request #253](https://github.com/erhanuenlue/tarifhub/pull/253) (23 December 2026). Until then it was 5.11.0.

**Is the search worse with the new version? No.** On the same Mac, on the same day and with the same data both versions
gave the same vectors, the same scores and the same rankings, down to the last digit. All points of the rule below hold.
No index has to be built again.

transformers is the library that runs the two search models: the embedding model `intfloat/multilingual-e5-large`, which
turns a passage and a question into vectors, and the reranker `BAAI/bge-reranker-v2-m3`, which is used in measurements
only. The upgrade was due because a security advisory (CVE-2026-145808, severity HIGH) covers every version before 5.25.0.
It concerns the command `transformers serve`, which this project does not run, so the scanner had an exception for it in
`.trivyignore`. That file held nothing else and is gone.

Every run is a live run of the local models, made on 23 December 2026 between 00:10 and 00:24 Swiss time (the records carry
UTC, 22 December from 23:10): Apple M1 Pro, models on the GPU (`mps`), offline except for the download of the native
start, no paid call. The data are the public development cases, not the frozen questions.

## Before and after

Six of the eight development cases have expected passages; the means are over these six, and only commentaries are searched.
**Recall@5** is the share of a case's expected text places that the first five results cover, **Recall@10** the first ten.
**MRR@5** is 1 divided by the rank of the first expected passage, and 0 when none is among the first five. The last column
counts the first five results of every case that can hit a wrong edition: all eight over every edition from 2021 to 2026
(40 passages), and seven with the edition filter (35), where D6 is left out because it asks for both editions of 2026.

| Search | Version | Recall@5 | Recall@10 | MRR@5 | Passages from another edition |
|---|---|---:|---:|---:|---:|
| BM25, with the edition filter | 5.11.0 | 0.875 | 0.917 | 0.875 | 0 of 35 |
| BM25, with the edition filter | 5.25.1 | 0.875 | 0.917 | 0.875 | 0 of 35 |
| dense (e5), with the edition filter | 5.11.0 | 0.750 | 0.917 | 0.708 | 0 of 35 |
| dense (e5), with the edition filter | 5.25.1 | 0.750 | 0.917 | 0.708 | 0 of 35 |
| hybrid, with the edition filter | 5.11.0 | 0.833 | 1.000 | 0.722 | 0 of 35 |
| hybrid, with the edition filter | 5.25.1 | 0.833 | 1.000 | 0.722 | 0 of 35 |
| hybrid with reranker, with the edition filter | 5.11.0 | 1.000 | 1.000 | 1.000 | 0 of 35 |
| hybrid with reranker, with the edition filter | 5.25.1 | 1.000 | 1.000 | 1.000 | 0 of 35 |
| BM25, over all editions | 5.11.0 | 0.833 | 0.875 | 0.756 | 20 of 40 |
| BM25, over all editions | 5.25.1 | 0.833 | 0.875 | 0.756 | 20 of 40 |
| dense (e5), over all editions | 5.11.0 | 0.625 | 0.792 | 0.408 | 26 of 40 |
| dense (e5), over all editions | 5.25.1 | 0.625 | 0.792 | 0.408 | 26 of 40 |
| hybrid, over all editions | 5.11.0 | 0.750 | 0.875 | 0.528 | 22 of 40 |
| hybrid, over all editions | 5.25.1 | 0.750 | 0.875 | 0.528 | 22 of 40 |
| hybrid with reranker, over all editions | 5.11.0 | 0.958 | 1.000 | 0.917 | 17 of 40 |
| hybrid with reranker, over all editions | 5.25.1 | 0.958 | 1.000 | 0.917 | 17 of 40 |

These are the figures of [3 December](2026-12-03-z1-passage-index.md) again, whose table also has the modes left out here.
The product searches with the edition filter, hybrid, without the reranker.

## The rule, written before any number

This section was committed before any number of the new version existed on this Mac. What was known by then: a trial on
Linux without the real models. A small random XLM-RoBERTa model gave bit-identical vectors and cross-encoder scores with
both versions there. The wording below is not changed afterwards.

BEFORE is the base's lock (5.11.0), AFTER is 5.25.1, both on this Mac, on the same day, with the same code, originals and
models.

- **0. Control.** BEFORE reproduces what is on record: the 48 rankings of
  `tools/commentary_rag/results/2026-11-14-retrieval-corrected.json` and the 16 summary rows of
  `docs/evidence/2026-12-03-z1-passage-index.md`. If it does not, the cause lies outside the library: stop, report, change
  nothing.
- **1. Same input.** Passages, their IDs and the token count of every passage and question are equal.
- **2. Not worse.** In both development measurements below, for every case, mode, method and role set: Recall@5,
  Recall@10, MRR@5 and the both-edition coverage are not lower, and passages from a wrong edition, temporal, validity and
  role errors are not more.
- **3. Recorded product results stay valid.** For the six product questions the first ten passages of the hybrid ranking
  are the same, in the same order, as in `docs/evidence/2026-12-21-search-ways/rankings.json`, in all four combinations of
  old and new index with recorded (old) and newly computed question vectors.
- **4. The inherited semantic search keeps its published figures:** the self-check of
  `services/serving/tests/fixtures/record_e5_eval_corpus.py` passes on AFTER.
- **5.** The suites, the native start from nothing and every required CI check are green, `security` without any exception.

All hold: the upgrade lands. One fails: it does not. Then both locks and `.trivyignore` stay as on main, and only the page
with the finding and its data lands. No second version, no other setting and no changed rule after seeing results. A run
that broke for a technical reason may be repeated; say so on the page.

Reported, decides nothing: how many full rankings are identical and which differ from which rank on; the largest
difference between an old and a new vector and between reranker scores; and for the search queries the agent wrote in the
stored runs under `docs/evidence/`, whether the first ten passages are the same. Those queries have no expected passages,
so they cannot show better or worse.

### How each point is read

Written in the same commit, so that no reading is chosen after a result.

- **The two development measurements** are `run_eval.py` (8 public development cases, 48 rankings) and `run_index_eval.py`
  (the passage index of 17 documents, the same 8 cases, 116 rankings for each of the role sets `kommentar` and
  `kommentar,handbuch`).
- **Point 0** holds when all 48 rankings list the same passages in the same order with the same metrics, and when every
  figure of the 16 rows is the same as printed there: three decimals for the means, exact counts for the errors. That
  table has no role set with the handbook, so it is compared with the role set `kommentar`.
- **Point 1** covers the passages of both measurements and of the product index, the 8 case questions and the 6 product
  questions. A passage is equal when its ID, its text (SHA-256) and its token count are equal.
- **Point 2** compares each single ranking with its counterpart, on the exact figures, without a tolerance. The first
  measurement does not record Recall@10; it is computed from its full rankings with the formula of the second. A metric
  that is undefined for a case must be undefined both times.
- **Point 3**: the recorded question vectors are those of `tools/commentary_rag/evidence_queries.json`, the new ones are
  computed on AFTER and written nowhere near that file. The old index is a copy of the one behind the measurement of
  21 December, the new one comes from the product's own import on AFTER.
- **Point 4** holds when the recorder ends with its own message that the self-check passed.
- **Point 5**: the native start from nothing holds when the download, the start without a key and the import of the
  comparison January to July 2026 succeed, and when the evidence answer for 4700.00 with its search equals the one of
  BEFORE in sentences, approvals and passages.

## The result of each point

The rule was committed as
[48505bec](https://github.com/erhanuenlue/tarifhub/commit/48505bec1a2c6a506110895606f3c5ee93ec1233) at 00:09. The new
version was locked at 00:17
([7f78343b](https://github.com/erhanuenlue/tarifhub/commit/7f78343b2c90b26388a131c8195ff68dd1090752)), and its first
record was written at 00:18. No run broke. One was made twice on 5.11.0: the product rankings, first to try the script on
the old index alone, then on both indexes. Only the second is kept and counted here.

| Point | Result | What was seen |
|---|---|---|
| 0. Control | holds | 48 of 48 recorded rankings with the same scores and metrics, 16 of 16 rows of 3 December. Beyond the rule, 232 of 232 rankings of the [record of 20 December](2026-12-20-index-dates.md), with the same scores |
| 1. Same input | holds | 40 passages of the first measurement, 221 of the second and 43 of the product index equal in ID, text and token count; 8 and 6 questions with the same token count |
| 2. Not worse | holds | no metric differs in any of the 48 and 232 rankings |
| 3. Recorded product results | holds | the first ten are the recorded ones for 6 of 6 questions in each of the four combinations, and so is every later rank |
| 4. Inherited search | holds | the self-check passed: MRR@5 0.681 and Recall@5 0.833 with the passage prefix, 0.597 and 0.917 with the query prefix, 12 questions over 1 279 records |
| 5. Suites, native start, CI | holds | on 5.25.1: commentary suite 4 971 tests passed, none skipped; ingestion 360 and serving 127 tests, none failed, 4 and 2 skipped (five need a PostgreSQL server, one a Linux file system). Native start: below. CI: the checks of pull request #253 green, `security` with no ignore file in the tree |

The native start ran in a fresh clone with an empty model cache and empty databases: `scripts/analyst provision` fetched 8
originals and 9 model files through the new major version of huggingface-hub, the API started without a key, and
the import of July 2026 built the comparison `c0df10eba550`, the same as with 5.11.0. The evidence answer for 4700.00
with its search is the same in every field except its own number and time: one value, eight approved commentary sentences
and ten ranked passages. Both imports read the commentary's sections with the local model through Ollama.

## How much was identical

Reported, decides nothing. No ranking differs, so there is no first differing rank to name.

| Compared, 5.11.0 with 5.25.1 | Identical |
|---|---:|
| Full rankings of the first measurement | 48 of 48 |
| Top tens of the second measurement | 232 of 232 |
| Full rankings of the product questions, against the record of 21 December | 24 of 24 |
| Agent's stored search queries on the old index, full rankings | 27 of 27 |
| Agent's stored search queries on the new index, full rankings | 27 of 27 |
| Vectors, development index | 210 of 210 |
| Vectors, product index | 42 of 42 |
| Vectors, product questions and agent queries | 33 of 33 |
| Vectors, inherited search | 1303 of 1303 |

| Compared, 5.11.0 with 5.25.1 | Result |
|---|---:|
| Largest difference of a bm25 score | 0.0 in 2320 pairs |
| Largest difference of a dense score | 0.0 in 2320 pairs |
| Largest difference of a rrf score | 0.0 in 2320 pairs |
| Largest difference of a rerank score | 0.0 in 580 pairs |

A vector counts as identical when all its 1024 numbers are the same, for passages as stored in the index (float32), for
questions as computed, and for the inherited search as its recorder rounds them (8 decimals). `rrf` is the fused score of
the hybrid search, `rerank` the reranker's score of the ten passages each reranked search returned. The 27 search queries are
the different ones the agent's model wrote in the runs stored under `docs/evidence/`. The agent of the evidence answer
stores no query by design, so its 61 counted searches of 21 December cannot be asked again.

What did differ:

- **Replacement kernels.** The new version may load faster model parts from the Hugging Face Hub, and this is on by
  default. On this Mac the embedding model carries the switch, but no part of it was replaced, and in a check with the
  network open every request went to the model's own repository. `scripts/analyst start` keeps the search offline anyway. The
  reranker was not checked with the network open.
- **Packages.** Both lock files moved the same ones. Changed: transformers 5.11.0 to 5.25.1, huggingface-hub 1.19.0 to
  2.8.0, tokenizers 0.22.2 to 0.23.3, hf-xet 1.5.1 to 1.8.2, click 8.4.1 to 8.5.1. New: kernels 0.19.3, httpx2 and
  httpcore2 2.18.1, httpx2-jsfetch 1.0 (not installed on a Mac), truststore 0.10.5, tomlkit 0.15.3. torch 2.12.0 and
  sentence-transformers 5.6.1 stayed.

## What was not repeated

These results keep their date and transformers 5.11.0. Nothing here measures them again:

- the 20 frozen questions of Z4 ([11 December](2026-12-11-z4-primary-run.md));
- the earlier phases: [retrieval](2026-11-14-commentary-retrieval.md), [answers](2026-11-15-commentary-generation.md),
  [phase 3](2026-11-21-phase3-E-comparison.md) and phase 4 ([ADR-027](../adr/027-coverage-decision.md));
- the live runs of [20 December](2026-12-20-agent-live/README.md);
- the search comparison of [21 December](2026-12-21-search-ways/README.md) with its 72 runs. Its recount needs the lock
  file of that day and now reads the copy beside it,
  [uv.lock-2026-12-21.txt](2026-12-21-search-ways/uv.lock-2026-12-21.txt).

The commands on those pages install what the lock says today. To repeat one of them with its own library, check out the
commit it names, or `9e61ad89`, the main this measurement started from, and install from there.

**Main moved between the measurement and the landing.** #254 changed `agent_search.py` and `analyst_api.py`, #250 the
approval sheet and `evidence_answer.py`. No ranking file, no function of `analyst_api.py` this measurement calls and no
Python lock changed. After #254 only the 48 rankings of the first measurement, the product rankings and the 33 question
vectors were checked again, with both versions and the same result. The 232 rankings of the second measurement were not
repeated, and nothing was computed again after #250. The answer for 4700.00 described above, with its eight sentences, is
the one before #250, which [shows thirteen](2026-12-23-section-sentences.md).

## If you already have an installation

- Run `scripts/analyst repair` once after the update. Until then the existing environment keeps 5.11.0, and nothing says so.
- An existing index stays valid and is not built again. Its settings name the model and its revision, not the library
  version, so the index takes questions embedded with either version. That was measured: old index with new question
  vectors, new index with recorded ones.
- `tools/commentary_rag/evidence_queries.json`, the recorded question vectors of the simple search, is unchanged.

## What this does not show

- Eight development cases and six product questions on one Mac say that this change did no harm there. They are no new
  proof of search quality.
- Nothing here says anything about answers, except that the evidence answer for 4700.00 is the same.
- Another processor, a CPU or another graphics card may round differently. Only this Mac's GPU was measured.

## Run it again

`record.json` holds, for every ranking, its case, mode, method and role set, the metrics before and after, and whether the
order is the same, and the counts of the suites and of the native start. This recounts the table at the top, the two
tables of what was identical, points 0 to 4, the suites and the native start, without a model:

```sh
python3 docs/evidence/2026-12-23-search-library/scripts/recount.py
```

The measurements need the originals under `data/raw/`, both models in the Hugging Face cache and two environments, one
from the lock of `9e61ad89` and one from today's (`uv sync --project services/ingestion --frozen --extra ai --extra dev
--extra trace` with `UV_PROJECT_ENVIRONMENT` set). Call each environment's own Python, because `uv run` without `--no-sync`
first moves an environment to the lock of the moment:

```sh
export HF_HUB_OFFLINE=1
<venv>/bin/python tools/commentary_rag/run_eval.py --out <new record.json>
<venv>/bin/python tools/commentary_rag/run_index_eval.py --exclusions <exclusions.json> --sqlite <new file.db> \
  --out <new record.json> --reranker BAAI/bge-reranker-v2-m3 --handbook \
  --dates data/manifests/index-dates/bag-al-index-dates.json --roles kommentar --roles kommentar,handbuch
<venv>/bin/python docs/evidence/2026-12-23-search-library/scripts/product_rankings.py \
  --index old=<copy of a store> --index new=<store of a fresh import> --out <new file.json>
<venv>/bin/python docs/evidence/2026-12-23-search-library/scripts/inherited_search.py .scratch/<new file.json>
```

The exclusion list is the one the frozen split implies (`passage_index.exclusions_from_split`; any other is refused). The
native start is described in [Change Analyst: commands for agents](../agents/change-analyst.md), section Start.

| File | What it holds |
|---|---|
| [record.json](2026-12-23-search-library/record.json) | the measured figures, and time, version and SHA-256 of each raw record |
| `tools/commentary_rag/results/2026-12-23-retrieval-transformers-5.11.0.json` and `...-5.25.1.json` | the two records of the first measurement |
| [product_rankings.py](2026-12-23-search-library/scripts/product_rankings.py), [inherited_search.py](2026-12-23-search-library/scripts/inherited_search.py) | the product's rankings and the inherited search, one environment per call |
| [collect.py](2026-12-23-search-library/scripts/collect.py), [recount.py](2026-12-23-search-library/scripts/recount.py) | the raw records made into `record.json`, and the recount |

The raw records of the second measurement stay outside the repository, because they name parts of the older commentaries
that are locked for the final evaluation.
