# Z6 notebook: costs, tokens, latency and traces of the Change Analyst

Submission copy of the executed notebook `TarifHub_ChangeAnalyst_Z6.ipynb` (German, CAS AI Engineering, goal Z6),
with every input it reads in `daten/`. It needs no repository code, no service and no network.

- `daten/native-runs/`, `daten/standalone-runs/`: one record per run as the Change Analyst API writes it
  (`TARIFHUB_ANALYST_RUNS/<run_id>.json`), from TarifHub (native) and from the standalone Compose installation.
- `daten/books/`: the product books of the agent runs (local model at USD 0; Claude since the afternoon of
  2026-12-02, on Erhan's budget decision).
- `daten/books-research/`: copies of the research books committed in `tools/commentary_rag/results/`
  (Phases 2 to 4), for the cost comparison.
- `daten/phoenix-spans-*.json`: the spans read back from Phoenix's REST API, one trace per run ID.
- `daten/live-tests/`: the reports of the live browser tests; `daten/bilder/`: their screenshots.

Run records hold only public BAG material (the AL editions of 2026 and their commentaries) and the
answers generated from it; no credential, no private case and no local path.

Execute it again from a fresh kernel, in place:

```bash
cd notebooks/z6-change-analyst
uv run --no-project --with nbclient --with nbformat --with ipykernel python ausfuehren.py
```

`ausfuehren.py` runs every cell with nbclient, writes the outputs back and exits non-zero on any error.
