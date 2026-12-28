# The AI pipeline in one notebook

[`TarifHub_AI_Pipeline.ipynb`](TarifHub_AI_Pipeline.ipynb) (in German) follows one question from the official PDF to the answer: passages, vectors, index, search, the agent, the model's draft, the check of each statement, and the answer that code builds. Its cells call the project's own code. It opens with stored outputs of a real run, so reading it needs nothing. The full evaluation is in [another notebook](../z6-change-analyst/README.md).

## Start

Run the commands **in the folder that holds the project's README.md** (on the university's server that is `projektarbeit/`). They are the same on every system.

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then open a new terminal.

   Windows, in PowerShell:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   macOS and Linux:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. Fetch what is missing. Before each download the script says what it is and how big.

   ```bash
   uv run --project services/ingestion --frozen --extra ai --with-requirements notebooks/ai-pipeline/requirements.txt python notebooks/ai-pipeline/vorbereiten.py
   ```

3. Open the notebook and choose «Run All Cells» in the menu «Run».

   ```bash
   uv run --project services/ingestion --frozen --extra ai --with-requirements notebooks/ai-pipeline/requirements.txt jupyter lab notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb
   ```

Download, disk space and time per system: to be measured on the runners.

## What runs with what

| You have | Steps computed on your computer | Shown from the stored run | Cost |
|---|---|---|---|
| nothing but the three commands | 1 to 5, 9, 10 | 6 to 8 | none |
| [Ollama](https://ollama.com) with `qwen3:4b-instruct-2507-q4_K_M` (2.5 GB) and `qwen3.5:9b-q4_K_M` (6.6 GB) | also 6, 7 and the code's part of 8, with the local model; in step 4 a small model reads the commentary | the two AI checks of 8 | none |
| `ANTHROPIC_API_KEY` | also 6, 7 and the code's part of 8, with Claude | the two AI checks of 8 | about USD 0.17 a run |
| `OPENAI_API_KEY` beside one of the two | also the AI checks of 8 | nothing | about USD 0.53 more |

Keys go into a file `.env` in the same folder, one line per key as the [project's README](../../README.md) describes; then put `--env-file .env` right after `uv run` in the third command. A failed step says why and then shows its stored output. Every output is labelled as computed now or stored.

## Where it ran

To be filled in from the runs.

To run it without Jupyter Lab: `ausfuehren.py` in place of `vorbereiten.py` in the second command. The tests are in [`test_pipeline.py`](test_pipeline.py), the stored outputs in [`gespeichert/`](gespeichert/).
