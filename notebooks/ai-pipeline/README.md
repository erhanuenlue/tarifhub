# The AI pipeline in one notebook

[`TarifHub_AI_Pipeline.ipynb`](TarifHub_AI_Pipeline.ipynb) (in German) follows one question from the official PDF to the answer that code builds, in ten steps and through the project's own code. It holds the outputs of a real run, so reading it needs nothing. The full evaluation is in [another notebook](../z6-change-analyst/README.md).

## Start

Run the commands **in the folder that holds the project's README.md** (on the university's server: `projektarbeit/`).

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then open a new terminal.

   Windows, in PowerShell:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   macOS and Linux:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. Fetch what is missing. First uv loads the Python packages and shows its own progress; then the script says before each further download what comes and how big it is.

   ```bash
   uv run --project services/ingestion --frozen --extra ai --with-requirements notebooks/ai-pipeline/requirements.txt python notebooks/ai-pipeline/vorbereiten.py
   ```

3. Open the notebook, then choose «Run» and «Run All Cells» in the menu.

   ```bash
   uv run --project services/ingestion --frozen --extra ai --with-requirements notebooks/ai-pipeline/requirements.txt jupyter lab notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb
   ```

| | Download | On the disk | Command 2, first time | All cells without a key |
|---|---|---|---|---|
| Windows | 2.7 GB | 4.4 GB | 2 to 3 min | 2.5 to 3.5 min |
| Linux | 5.4 GB, of it 3.0 GB Python packages (the lock file brings PyTorch's CUDA packages) | 7.7 GB | 1.5 min | 2 to 2.5 min |
| macOS | 2.6 GB | 3.3 GB | not measured, most of it was there | 45 s |

Measured on 28 December 2026, Windows and Linux on GitHub's runners with an empty cache and their fast connection, macOS on an M1 Pro. The search model is 2.3 GB of each download.

## What runs with what

| You have | Computed on your computer | Cost |
|---|---|---|
| the three commands | steps 1 to 5, 9 and 10; 6 to 8 show the stored run | none |
| [Ollama](https://ollama.com) with `qwen3:4b-instruct-2507-q4_K_M` (2.5 GB) and `qwen3.5:9b-q4_K_M` (6.6 GB) | also 6, 7 and the code's part of 8; a small model reads along in 4 | none |
| `ANTHROPIC_API_KEY` | also 6, 7 and the code's part of 8, with Claude | about USD 0.15 a run |
| `OPENAI_API_KEY` beside one of the two | also the AI checks of 8 | about USD 0.50 to 0.60 more for Claude's draft, USD 0.15 for the local model's |

Keys go into the file `.env` that the [project's README](../../README.md) describes; the third command then begins with `uv run --env-file .env`. A step that cannot run or fails says why and shows its stored output, labelled as stored.

## Where it ran (28 December 2026)

- **macOS 15.8.3, Apple M1 Pro:** everything above, also in Jupyter Lab from a folder whose path holds a space.
- **Windows Server 2025 and Ubuntu 26.04, x86-64, on GitHub's runners** ([workflow](../../.github/workflows/pipeline-notebook.yml)): command 2; Jupyter Lab, up to a started kernel; all cells without a key and without Ollama, run by `ausfuehren.py`. Passages, comparison key, word ranking and answer equal the stored ones. **No real language model was asked there:** a test sends the project's real route scripted replies instead.
- **Not tried:** a Windows laptop, Linux on ARM, WSL 2.

Native Windows lacks file locks (`fcntl`) and cannot open a folder as a file; two project modules need that. On Windows only, [`pipeline.py`](pipeline.py) puts locks inside the notebook's one process in their place. The cost books they protect belong to that process alone, and what is computed does not change.
