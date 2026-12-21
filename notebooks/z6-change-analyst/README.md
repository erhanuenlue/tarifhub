# Z6 notebook: costs, tokens, latency and traces of the Change Analyst, with Z4 and Z5

Submission copy of the executed notebook `TarifHub_ChangeAnalyst_Z6.ipynb` (German, CAS AI Engineering, goal Z6;
project work on the inherited base, commit 530f850), with every input it reads in `daten/`. It needs no repository
code, no service, no key and no network, and no cell calls a model.

Section 0 of the notebook lists the origin of every output, read from the data files, and a line **Herkunft:**
above each output repeats it: a real model run (exact model ID, date, run ID), work without a model (deterministic
code or Erhan's human reference E1), a replay of saved readings, or mock. No output comes from mock mode; the
notebook scans every data file for a mock flag and finds none.

Dated note (20 Dec 2026): the product runs in the notebook are those of 2 Dec 2026; the answer path changed afterwards
with PR #183 (15 Dec 2026, [evidence](../../docs/evidence/2026-12-15-verify-display.md)), PR #220
([evidence](../../docs/evidence/2026-12-20-evidence-answer.md)) and PR #224
([evidence](../../docs/evidence/2026-12-20-agent-live/README.md)), both of 20 Dec 2026, and the notebook shows no runs of
that later answer path.

- `daten/native-runs/`, `daten/standalone-runs/`: one record per run as the Change Analyst API writes it
  (`TARIFHUB_ANALYST_RUNS/<run_id>.json`), from TarifHub (native) and from the standalone installation.
  Dated note: the standalone runs were recorded on 2 Dec 2026 in the Docker Compose installation, which was removed on 13 Dec 2026 ([ADR-030](../../docs/adr/030-change-analyst-api.md) addendum); they stay as recorded.
- `daten/books/`: the product books of the agent runs (local model at USD 0; Claude since the afternoon of
  2026-12-02, on Erhan's budget decision).
- `daten/books-research/`: copies of the research books committed in `tools/commentary_rag/results/`
  (Phases 2 to 4), for the cost comparison. The books of Phases 3 and 4 record no model; `research-models.json` beside
  them names it for every settled call, as the committed result files of the same runs record it next to the response
  hash. `research_models.py` (standard library only) derives that file from the repository and writes only hashes,
  model IDs and file names, no question, answer or passage text; the notebook asserts that it covers every settled call
  of both books.
- `daten/phoenix-spans-*.json`: the spans read back from Phoenix's REST API, one trace per run ID.
- `daten/live-tests/`: the reports of the live browser tests; `daten/bilder/`: their screenshots.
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
- `daten/z4/2026-12-11-z4-primary-run.md`: a byte copy of `docs/evidence/2026-12-11-z4-primary-run.md`, the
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
  of the protected run a person did not rate `ja` (the four `teilweise` of E1 and X58), written by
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
| Z4 judges, protected run and control (9 to 11 Dec 2026) | `openai/gpt-6.2-astra`, `gemini/gemini-4-carbon`, `openai/gpt-6-luna`, `typesafe/jev-1.14.0` |
| Z4 smoke run judges (8 Dec 2026) | `openai/gpt-6.2-sol`, `gemini/gemini-4-neon`, `openai/gpt-6-luna`, `typesafe/jev-1.14.0` |
| Research Phases 3 and 4 (19 to 29 Nov 2026) | `claude-opus-5-5`: not recorded in their books; the committed result files record it next to the response hash of every settled call (26 and 76), read through `daten/books-research/research-models.json` |

Run records hold only public BAG material (the AL editions of 2026 and their commentaries) and the
answers generated from it; no credential, no private case and no local path. The Z4 files hold counts, hashes
and costs only: no question, answer or passage of the protected set.

Execute the notebook again from a fresh kernel, in place, from the repository root:

```bash
(cd notebooks/z6-change-analyst && uv run --no-project --with nbclient --with nbformat --with ipykernel python ausfuehren.py)
```

`ausfuehren.py` runs every cell with nbclient, writes the outputs back and exits non-zero on any error.

Dated note (20 Dec 2026) on `demo_export.py`: it last ran on 2 Dec 2026, against the standalone installation, and wrote
the files in `daten/demo-run/`. It has not run since and has never run against the native start. Without `--out` it
writes into `daten/demo-run/` and replaces the files recorded on 2 Dec 2026, so try it with a scratch folder: start the
Change Analyst natively (root `README.md`, quick start, and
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
