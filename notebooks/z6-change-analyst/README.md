# Z6 notebook: costs, tokens, latency and traces of the Change Analyst

Submission copy of the executed notebook `TarifHub_ChangeAnalyst_Z6.ipynb` (German, CAS AI Engineering, goal Z6),
with every input it reads in `daten/`. It needs no repository code, no service and no network.

- `daten/native-runs/`, `daten/standalone-runs/`: one record per run as the Change Analyst API writes it
  (`TARIFHUB_ANALYST_RUNS/<run_id>.json`), from TarifHub (native) and from the standalone Compose installation.
  That installation was removed on 13 Dec 2026 ([ADR-030](../../docs/adr/030-change-analyst-api.md) addendum); its runs stay as recorded.
- `daten/books/`: the product books of the agent runs (local model at USD 0; Claude since the afternoon of
  2026-12-02, on Erhan's budget decision).
- `daten/books-research/`: copies of the research books committed in `tools/commentary_rag/results/`
  (Phases 2 to 4), for the cost comparison.
- `daten/phoenix-spans-*.json`: the spans read back from Phoenix's REST API, one trace per run ID.
- `daten/live-tests/`: the reports of the live browser tests; `daten/bilder/`: their screenshots.
- `daten/demo-run/`: a real demo run of the edition import (ADR-035) on a fresh standalone installation:
  the editions, both import jobs (the first and its repetition on unchanged files), the persisted
  comparison with every affected position's brief, the automatic checks against the originals (workbook
  cells, served document hashes, each reason quote on its page), one agent answer on the passage index
  and the Phoenix spans. Captured with `demo_export.py` (standard library only) through the console's
  proxy, as the browser reads them:

  ```bash
  python demo_export.py --console http://127.0.0.1:3300 --phoenix http://127.0.0.1:6006 --agent 6107.35
  ```

- `daten/replay-2026-12-03/summary.json`: an offline replay of the July 2026 import through the code of
  2026-12-03 (the reason roles, the content link, the per-change status), with the local model's saved
  readings of 2 December instead of a model call; a regression check of the rules, not a measurement of a
  model. Section 11 of the notebook reads it; sections 7 and 8 carry dated corrections of that day.

Run records hold only public BAG material (the AL editions of 2026 and their commentaries) and the
answers generated from it; no credential, no private case and no local path.

Execute it again from a fresh kernel, in place:

```bash
cd notebooks/z6-change-analyst
uv run --no-project --with nbclient --with nbformat --with ipykernel python ausfuehren.py
```

`ausfuehren.py` runs every cell with nbclient, writes the outputs back and exits non-zero on any error.
