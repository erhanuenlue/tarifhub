# The search library: transformers 5.11.0 against 5.25.1

*State of this page: the rule is written, nothing is measured yet. The search runs on transformers 5.11.0.*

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
