# Z3 change extractor: V1 against data set V2, runs of 2026-12-23

This folder holds the measurement logs of the comparison of V1 and V2
([evidence page](../../../../docs/evidence/2026-12-23-z3-dataset-v2.md)). V2 is the training and development data with
Erhan's hand judgements. The rule was frozen before the first training
([`extractor_v2_freeze.json`](../../extractor_v2_freeze.json)). Live runs of local models on training and development
sentences only: no test item, no 2027 material, no provider, USD 0. Each arm ran once.

## Machine and environment

- Apple M1 Pro (10 cores), 32 GB, macOS 15.8.3, the machine type of the
  [repeat run of 12 December](../2026-12-12-z3-repeat/README.md).
- `HF_HUB_OFFLINE=1 uv run --no-project --python 3.12 --with mlx-lm==0.32.2 --with mlx==0.32.5 --with transformers==5.25.1 --with numpy==2.5.5`
  (uv 0.11.4), the pins of 12 December. Resolved before the first run and after the last (`logs/environment.txt`): mlx-lm 0.32.2,
  mlx 0.32.5, mlx-metal 0.32.5, transformers 5.25.1, numpy 2.5.5, huggingface-hub 2.8.0, safetensors 0.8.0, tokenizers
  0.23.3, Python 3.12.13. On 12 December huggingface-hub was 2.7.0; everything else is the same.
- Base model `mlx-community/Qwen3-4B-Instruct-2507-4bit` at revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b`, from the local cache.
  `model.safetensors` has the SHA-256 of 12 December, `2a73c6c248601ab904e035548abd8e6abb65ea27dcb5f342fb0a8910eb44173f`, before
  the runs and after them.
- Code: commit `4651dcf983b3270239c4005873433c3f78ca40c8` of [pull request #256](https://github.com/erhanuenlue/tarifhub/pull/256),
  committed at 10:47:46 UTC. The first run began at 10:47:52 UTC, the first training at 10:49:27 UTC. The independent review
  before the training did not see this commit, the one after the runs did (see the evidence page).

## Input

`records.json` of the [records build](../../probe_records/README.md), SHA-256
`f7055d0197e08eb13509485bdc8f35d875baa55cde996da927e4f64dadd794df`, built outside every git work tree and checked by its hash. The
two data sets were built from it before the freeze:

| File | V1 | V2 |
|---|---|---|
| `train.jsonl` | `74d949b3e15a6780f563a83d9bde191856b82f5b34bfe7370df2a2ffe2d689d1` | `457b5a37815147a6f72d79eb0a3dd6dc78a751e5b1ce32d700439ba1066e2445` |
| `dev.jsonl` | `ec19f0fdea62766c67dedfcc018737523e7c0904afc7fb01cccc0b943016456c` | `f6e05e83ddb769a2c0667c9cb9b0545588efa530706f115d5ce7a1777c95d263` |
| `counts.json` | `cb616ca9e1ec70137adea259977445188105b7bbc4ffe9423c0947f0f26c40fc` | `dc62b3190a518cecc4ad6b18587bee7e2406c6a105374743e2e801b31f648073` |

## Commands

**First step, added on 31 December 2026.** Cache the base model before running offline. From any folder, download
the revision used here (about 2.3 GB). `run.sh` asks for the model without a revision, so the offline lookup needs
the cache's `main` reference. The second step sets it to this revision even if the Hub's branch has moved.
Use a separate `HF_HOME` for all steps including `run.sh` if you want to keep an existing reference.

```bash
REV=50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b
uvx --python 3.12 --from huggingface-hub==2.8.0 hf download mlx-community/Qwen3-4B-Instruct-2507-4bit --revision "$REV"
R="${HF_HOME:-$HOME/.cache/huggingface}/hub/models--mlx-community--Qwen3-4B-Instruct-2507-4bit"
mkdir -p "$R/refs" && printf %s "$REV" > "$R/refs/main"
shasum -a 256 "$R/snapshots/$REV/model.safetensors"
```

Check the SHA-256 against the one above. With an empty cache the download matched it and the offline lookup
found this revision after the reference was set.

`<runs>` is a folder outside the repository that holds `data-v1/` and `data-v2/` (built as the evidence page says).

```bash
tools/commentary_rag/results/2026-12-23-z3-dataset-v2/run.sh <runs>
python3 -I tools/commentary_rag/extractor_v2_decision.py --v1 <runs>/data-v1 --v2 <runs>/data-v2 --runs <runs> --out <runs>/report.json
```

`run.sh` refuses changed inputs and an output that exists, so no arm runs twice. Its commands for training and generation are those
of 12 December; only `--data` differs. V1 was also scored on its own reference, from a folder `v1-own/` that links `base/` and
the V1 adapters under the names the older report expects:

```bash
python3 -I tools/commentary_rag/extractor_dev_report.py --data <runs>/data-v1 --runs <runs>/v1-own --out <runs>/v1-on-its-own-reference.json
```

## Load on the machine

`run.sh` waits before each step until the one-minute load is below 3 and logs time, load and the three heaviest other processes
(`logs/load.txt`). It never had to wait. The highest one-minute load before a step was 1.92, before the first one. Before every
training the heaviest other process was the terminal, at 6.5 to 10.7 percent CPU. The highest value before any step was 36.3
percent, for a short system process before the span step of V2 seed 0.

| Training (UTC) | Load average 1, 5, 15 min | Wall time | Peak MLX memory | Process memory |
|---|---|---|---|---|
| V1 seed 0, 10:49:27 | 1.10, 1.79, 2.99 | 473.1 s | 4.83 GB | 2.64 GB |
| V1 seed 1, 11:00:26 | 0.99, 0.99, 1.84 | 469.8 s | 4.83 GB | 2.63 GB |
| V1 seed 2, 11:11:09 | 0.61, 0.64, 1.17 | 470.0 s | 4.83 GB | 2.64 GB |
| V2 seed 0, 11:21:55 | 0.84, 1.01, 1.15 | 465.2 s | 4.83 GB | 2.64 GB |
| V2 seed 1, 11:32:34 | 0.60, 0.75, 0.92 | 464.9 s | 4.83 GB | 2.65 GB |
| V2 seed 2, 11:43:50 | 1.06, 0.83, 0.81 | 465.3 s | 4.83 GB | 2.63 GB |

## Files

| File | Written by |
|---|---|
| `run.sh` | the frozen order of the runs |
| `report.json` | `extractor_v2_decision.py`: the verdict, all scores, both diagnostics (sentence IDs and positions, no sentence) |
| `v1-on-its-own-reference.json` | `extractor_dev_report.py` on V1's files; the scores and counts of the report of 12 December; run times, peak process memory and the names of the adapter folders differ |
| `v1/`, `v2/` with `adapter-seed-<n>/` | `extractor_mlx.py`: `train-log.json`, `adapter_config.json`, `dev-answers.meta.json`; `extractor_v2_runs.py`: `spans.meta.json`, `train-answers.meta.json` |
| `base/` | the same two generations for the base model |
| `written-spans.json`, `not-judged.json` | `extractor_v2_recount.py --from-runs`: how often each span was written; the entries of the sentences nobody judged |
| `sheet-check.json` | `extractor_sheet_check.py`: V1's unchanged positions in the three language sheets |
| `logs/load.txt`, `logs/environment.txt`, `logs/after-runs.txt` | `run.sh`; the check of code, inputs and model after the last run |
| `SHA256SUMS` | every file of the runs folder, the data files, adapter weights and answers included |

Not committed: the data files, the adapter weights and the answers, which hold sentences or model text about them. They stay in the
runs folder outside the repository; `SHA256SUMS` pins them.
