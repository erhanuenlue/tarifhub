# Z6 notebook: costs, tokens, latency and traces of the Change Analyst, with Z4 and Z5

The executed German notebook `TarifHub_ChangeAnalyst_Z6.ipynb` documents the CAS AI Engineering project work
on the inherited base (commit 530f850). All inputs for goal Z6 are in `daten/`. The notebook needs no repository
code, service, key or network. No cell calls a model.

Section 0 lists the origin of each output except that of section 9.1, an addendum that names its own. Each **Herkunft:** line identifies recorded model runs, deterministic
code, human judgements or replays of saved readings. The notebook marks missing measurements explicitly.
No output comes from mock mode. The notebook scans every JSON and JSONL data file for a mock flag and finds none.

**21 Dec 2026.** The notebook preserves the product runs of 2 Dec. After [PR #183](../../docs/evidence/2026-12-15-verify-display.md)
and [PR #220](../../docs/evidence/2026-12-20-evidence-answer.md) changed how answers are shown, [PR #224](../../docs/evidence/2026-12-20-agent-live/README.md)
recorded twelve LIVE runs on 20 Dec. Section 15 shows the eight product answers built by code and four comparison
answers written by a model. LIVE records contact with the API that day. P05 and P07 used no model, and P01 and P03
used one only for ordering. Section 13.1 records Erhan's findings without assigning causes. Section 14.1 sums usage by
model. The two paths measure different time intervals. No collector ran,
and the four agent cells, each run once, do not establish an advantage over simple search.

Section 16 covers the [repeated search comparison on 21 Dec](../../docs/evidence/2026-12-21-search-ways/README.md).
The six questions ran three times per route and search way in fixed order. Simple search made no model call.
The LIVE agent found all supporting passages for more displayed sentences in 9 of 18 Claude runs and 0 of 18
local runs. It also fetched more passages: given as many, the simple search closes 22 of the 27 gaps that Claude closed 25 of,
and 12 of them on the local route. All 36 agent runs preserved the answer. Simple search remains the default. Section 17 lists the limits.

**23 Dec 2026.** Section 9.1 adds the comparison of the LoRA adapters on data set V2, corrected by hand, with those on V1
([evidence](../../docs/evidence/2026-12-23-z3-dataset-v2.md)): not decidable by the rule fixed before the training. The outputs
of all other cells are the ones of 21 Dec, except that section 0 now counts 138 data files instead of 137.

**31 Dec 2026.** Sections 7 and 13 now distinguish runs from answers and section 13 also gives the LoRA results on V2.
The notes clarify the spans, judge calls, missing verdicts and second rating, the search comparison at equal passage counts
and the measurements since 21 Dec. Sections 0 and 14 show the new names of the two evidence copies.
After execution the outputs of all other cells are unchanged.

**1 Jan 2027.** Sections 0, 1, 3, 5, 7 and 17 now separate the 37 agent runs of 2 Dec from the 36 that called a model and the 27
that ended with an answer; one local run was refused before its model call. Section 3 gives the times of all runs and of those
with an answer. Section 7 says how it counts the 12 runs recorded before the check existed. Sections 8.1 and 8.4 look for duplicates
in the second and the fourth import; until then only the fourth was checked. The start explains the words used most, and some headings
and notes on origin are corrected. No recorded value changed, and after execution the outputs of all cells outside sections 0, 1, 2, 3,
5, 8.1, 8.4 and 13 are unchanged.

The two copies end in `.txt` because their relative links lead to pages beside the originals. To follow the links, open the
[Z4 record](../../docs/evidence/2026-12-11-z4-primary-run.md) or the [LIVE record](../../docs/evidence/2026-12-20-agent-live/README.md).

- `daten/native-runs/` and `daten/standalone-runs/` hold one record per run as the Change Analyst API writes it
  (`TARIFHUB_ANALYST_RUNS/<run_id>.json`). The 2 Dec 2026 records come from native TarifHub and from
  the standalone installation, removed on 13 Dec 2026 ([ADR-030](../../docs/adr/030-change-analyst-api.md) addendum).
- `daten/agent-live-2026-12-20/` contains byte copies from the [evidence folder](../../docs/evidence/2026-12-20-agent-live/README.md).
  Section 0 verifies all twelve `answers/*.json` files and `manifest.json` against their SHA-256 entries in
  `stored-runs.json`. Section 15 checks the cell table and both judgement tables against the archived `README.md.txt`
  and counts Erhan's ticks in `sheet-erhan.md` using `sheet-key.json`. A repeated unit carries the same judgement.
  Erhan knew the system and was the only rater. The sheet was not blinded.
  The server calculated USD 1.299791 from reported usage at recorded prices: USD 0.379640 for Claude from `tools/commentary_rag/pricing.json`,
  USD 0.920151 for the checks of both routes from `claim_verifier.json` and `judge_v2.json` beside it, and USD 0 for the local model.
  The comparison answers include tokens and cost per writing call, but only the elapsed time for the cell.
  The original books, raw run files and screenshots for 20 Dec are outside the submission.
- `daten/search-ways-2026-12-21/` holds byte copies of `manifest.json` and `counts.json` from
  [PR #239](../../docs/evidence/2026-12-21-search-ways/README.md). Section 0 verifies both hashes.
  Section 16 joins the 72 planned IDs to the per-run measurements, excluding the three dry runs.
  The answer comparison and Erhan's two sets of ratings come from the saved counts. To reproduce those
  from the original answers and sheets, run `python3 docs/evidence/2026-12-21-search-ways/scripts/recount.py`
  from the repository root. The notebook itself needs only `daten/`.
- `daten/z3-dataset-v2-2026-12-23/report.json`: a byte copy of the report in
  `tools/commentary_rag/results/2026-12-23-z3-dataset-v2/`, written from the recorded answers of 23 Dec 2026 (counts and scores,
  sentence IDs and positions, no sentence). Section 9.1 checks its SHA-256 and computes the differences again.
- `daten/books/`: the product books of the agent runs (local model at USD 0; Claude since the afternoon of
  2026-12-02, on Erhan's budget decision).
- `daten/books-research/`: copies of the research books committed in `tools/commentary_rag/results/`
  (Phases 2 to 4), for the cost comparison. The books of Phases 3 and 4 record no model; `research-models.json` beside
  them names it for every settled call, as the committed result files of the same runs record it next to the response
  hash. `research_models.py` (standard library only) derives that file from the repository and writes only hashes,
  model IDs and file names, no question, answer or passage text; the notebook asserts that it covers every settled call
  of both books.
- `daten/phoenix-spans-*.json`: the spans read back from Phoenix's REST API, one trace per run ID.
- `daten/live-tests/`: the reports of the live browser tests; `daten/bilder/`: the three of their screenshots that the
  notebook shows. All nine are in [`docs/img/change-analyst/`](../../docs/img/change-analyst/).
- `daten/demo-run/`: a real demo run of the edition import (ADR-035) on a fresh standalone installation,
  2 Dec 2026: the editions, the import jobs (the first and its repetitions on unchanged files), the persisted
  comparison with every affected position's brief, the automatic checks against the originals (workbook
  cells, served document hashes, each reason quote on its page), one agent answer on the passage index
  and the Phoenix spans. Captured with `demo_export.py` (standard library only) through the console's
  proxy, as the browser reads them.
- `daten/replay-2026-12-03/summary.json`: an offline replay of the July 2026 import through the code of
  2026-12-03 (the reason roles, the content link, the per-change status), with the local model's saved
  readings of 2 December instead of a model call; a regression check of the rules, not a measurement of a
  model. Section 10 of the notebook reads it; sections 7 and 8 carry dated corrections of that day.
- `daten/z4/2026-12-11-z4-primary-run.md.txt`: a byte copy of `docs/evidence/2026-12-11-z4-primary-run.md`, the
  published aggregates of the protected Z4 run and of the control of planted errors. Sections 11 to 14 read its
  run, judge, variant, usage and cost tables and name the line each value comes from; they read no per-family range
  and no per-question count.
- `daten/z4/2026-12-09-z4-primary-v1-usage.json`: a byte copy of the usage file of the protected run in
  `tools/commentary_rag/results/`, which `tools/commentary_rag/z4/z4_usage.py` wrote from the local run folder on
  20 Dec 2026 and, after a correction of its checks and with the same figures, again on 21 Dec 2026: per variant and in total the generator's cells, calls, tokens, cost, latency and searches, and per judge
  model its calls, tokens, cost and seconds, sums only. Section 11.1 shows it and asserts that the variants sum to the
  total, that the totals give the page's cost and cell counts and that the page's tables carry the same values;
  section 14 takes the main run's five rows from it.
- `daten/z4/2026-12-20-z4-primary-v1-causes.json`: a byte copy of the counts per cause in
  `tools/commentary_rag/results/`: Erhan's assignment of 20 Dec 2026, post hoc, of one cause each to the five answers
  of the protected run a person had rated other than `ja` by 20 December 2026 (the four `teilweise` of E1 and X58), written by
  `tools/commentary_rag/z4/z4_causes.py count` from his local sheet, with the definitions he used and the sheet's
  SHA-256; counts over the five together only. Since 21 Dec 2026 it also holds, over the three answers assigned to
  Retrieval together, how many lacked a passage their question's sources name, how many had every one and how many have
  no passage key to look for (0, 0 and 3). Section 13 shows the counts beside the extractor errors the run counted.
- `daten/z4/2026-12-08-z4-smoke/`: byte copies of the smoke run's `summary.json` and both books from
  `tools/commentary_rag/results/2026-12-08-z4-smoke/`: the same command on the invented development set, the only
  committed Z4 books themselves, from which section 11.2 sums each call again, as an illustration beside the main
  run's sums.

Models whose outputs the notebook shows, by exact ID:

| Where | Model |
|---|---|
| Change Analyst agent, local route (2 Dec 2026) | `qwen3:4b-instruct-2507-q4_K_M` (Ollama) |
| Section reading of the demo import (2 Dec 2026) | `ollama/qwen3:4b-instruct-2507-q4_K_M`, prompt `section-reader-4` |
| Change Analyst agent, Claude route (2 Dec 2026); Z4 generator; research Phase 2 | `claude-opus-5-5` |
| Search, ordering and comparison answers, local route (20 Dec 2026) | `qwen3:4b-instruct-2507-q4_K_M` |
| Search, ordering and comparison answers, Claude route (20 Dec 2026) | `claude-opus-5-5` |
| Agent search, local route (21 Dec 2026) | `qwen3:4b-instruct-2507-q4_K_M` (Ollama) |
| Agent search, Claude route (21 Dec 2026) | `claude-opus-5-5` (high effort) |
| Comparison source checks (20 Dec 2026) | `openai/gpt-6-luna`, `openai/gpt-6.3-astra` |
| Comparison second check (20 Dec 2026) | `gpt-6.3-astra` (provider `openai`, account `second check V1b`) |
| Z4 judges, protected run and control (9 to 11 Dec 2026) | `openai/gpt-6.2-astra`, `gemini/gemini-4-carbon`, `openai/gpt-6-luna`, `typesafe/jev-1.14.0` |
| Z4 smoke run judges (8 Dec 2026) | `openai/gpt-6.2-sol`, `gemini/gemini-4-neon`, `openai/gpt-6-luna`, `typesafe/jev-1.14.0` |
| LoRA experiment on V1 and V2 (23 Dec 2026), section 9.1 | `mlx-community/Qwen3-4B-Instruct-2507-4bit`, alone and with LoRA adapters |
| Research Phases 3 and 4 (19 to 29 Nov 2026) | `claude-opus-5-5`: not recorded in their books; the committed result files record it next to the response hash of every settled call (26 and 76), read through `daten/books-research/research-models.json` |

Run records hold only public BAG material (the AL editions of 2026 and their commentaries) and the
answers generated from it; no credential, no private case and no local path. The Z4 files hold counts, hashes
and costs only: no question, answer or passage of the protected set.

To check that the notebook runs, execute it from a fresh kernel, from the repository root. The executed copy goes to the
file named by `--out`; the tracked notebook stays unchanged:

```bash
(cd notebooks/z6-change-analyst && uv run --no-project --with nbclient --with nbformat --with ipykernel python ausfuehren.py --out "${TMPDIR:-/tmp}/tarifhub-z6.ipynb")
```

`ausfuehren.py` runs every cell with nbclient on the files in `daten/` and exits non-zero on any error. Without `--out` it
rewrites the tracked notebook in place with the new outputs:

```bash
(cd notebooks/z6-change-analyst && uv run --no-project --with nbclient --with nbformat --with ipykernel python ausfuehren.py)
```

Dated note (20 Dec 2026) on `demo_export.py`: it last ran on 2 Dec 2026, against the standalone installation, and wrote
the files in `daten/demo-run/`. It has not run since and has never run against the native start. Without `--out` it
writes into `daten/demo-run/` and replaces the files recorded on 2 Dec 2026, so try it with a scratch folder: start the
Change Analyst natively (root `README.md`, "Start", and
[`docs/agents/change-analyst.md`](../../docs/agents/change-analyst.md), section "Start"), run the July 2026 import and its
repetition, then run the line below from the repository root. Phoenix is optional (without it the spans are not exported
and the run records still stand):

```bash
(cd notebooks/z6-change-analyst && python3 demo_export.py --out "${TMPDIR:-/tmp}/tarifhub-demo-run" --console http://localhost:3000 --phoenix http://127.0.0.1:6006 --agent 6107.35)
```

To derive the model file of the research books again (it changes only when the books or the result files change):

```bash
(cd notebooks/z6-change-analyst && python3 research_models.py)
```
