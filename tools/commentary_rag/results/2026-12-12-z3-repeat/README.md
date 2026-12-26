# Z3 change extractor: repeat run of 2026-12-12

This folder holds the measurement logs of a **repeat run of 2026-12-12** of the Z3 LoRA experiment
of 2 December 2026 (`docs/evidence/2026-12-03-z3-change-extractor.md`). It is never the original
run: the run folder of 2 December 2026 was not kept. Same input, same settings, same seeds, same
commands; nothing was tuned or changed. Train and dev only: no test item, no 2027 material.
The comparison with the numbers reported for the original run is in the evidence document,
section "Repeat run of 12 December 2026". Issue #151.

## Machine and environment

- Apple M1 Pro (10 cores), 32 GB, macOS 15.8.3; the machine type the evidence document names for the original run. Local only, USD 0, no provider and no paid call.
- `HF_HUB_OFFLINE=1 uv run --no-project --python 3.12 --with mlx-lm==0.32.2 --with mlx==0.32.5 --with transformers==5.25.1 --with numpy==2.5.5` (uv 0.11.4). All four pins resolved; resolved versions: mlx-lm 0.32.2, mlx 0.32.5, mlx-metal 0.32.5, transformers 5.25.1, numpy 2.5.5, huggingface-hub 2.7.0, safetensors 0.8.0, tokenizers 0.23.3, Python 3.12.13. The dev report ran under the system Python 3.12.13 (`python3 -I`).
- Base model `mlx-community/Qwen3-4B-Instruct-2507-4bit` at revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b`. The local Hugging Face cache no longer held it, so it was **downloaded again on 2026-12-12** (that revision only, 13 files). `model.safetensors` (2,263,022,417 bytes) SHA-256 `2a73c6c248601ab904e035548abd8e6abb65ea27dcb5f342fb0a8910eb44173f`; `config.json` `574349e5a343236546fda55e4744a76e181f534182d7dc60ff1bad7e7a502849`; `tokenizer.json` `aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4`. The Hub's `main` pointed at the same commit that day; the runs pass the repository id, which the offline cache resolves to that commit. The SHA-256 of the original run's weight file was not recorded, so the two downloads are known to be the same revision, not compared byte for byte.

## Input

`records.json` of the probe records build (`tools/commentary_rag/probe_records/`) SHA-256
`f7055d0197e08eb13509485bdc8f35d875baa55cde996da927e4f64dadd794df`, kept outside every git work tree
and checked by hash only. `freeze_split.py verify` passed. `extractor_dataset.py build` wrote, before
any training: `train.jsonl` `74d949b3e15a6780f563a83d9bde191856b82f5b34bfe7370df2a2ffe2d689d1`,
`dev.jsonl` `ec19f0fdea62766c67dedfcc018737523e7c0904afc7fb01cccc0b943016456c`, `counts.json`
`cb616ca9e1ec70137adea259977445188105b7bbc4ffe9423c0947f0f26c40fc`, the hashes the evidence document states.

## Commands

The first two from the repository root; the others from the runs folder, with `<repo>` the repository,
`<data>` the dataset and `ENV` the `uv run` line above. Relative paths, so the written configurations
name no host folder.

```bash
python3 -I tools/commentary_rag/split/freeze_split.py verify
python3 -I tools/commentary_rag/extractor_dataset.py build --records <build>/records.json --out <data>
caffeinate -i $ENV python <repo>/tools/commentary_rag/extractor_mlx.py generate --model mlx-community/Qwen3-4B-Instruct-2507-4bit \
  --items <data>/dev.jsonl --max-tokens 2374 --out base/dev-answers.jsonl
for seed in 0 1 2; do
  caffeinate -i $ENV python <repo>/tools/commentary_rag/extractor_mlx.py train --model mlx-community/Qwen3-4B-Instruct-2507-4bit \
    --data <data> --seed "$seed" --max-tokens 2374 --out adapter-seed-"$seed"
  caffeinate -i $ENV python <repo>/tools/commentary_rag/extractor_mlx.py generate --model mlx-community/Qwen3-4B-Instruct-2507-4bit \
    --adapter adapter-seed-"$seed" --items <data>/dev.jsonl --max-tokens 2374 --out adapter-seed-"$seed"/dev-answers.jsonl
done
python3 -I <repo>/tools/commentary_rag/extractor_dev_report.py --data <data> --runs . --out dev-report.json
```

## Load on the machine

The run waited until the fresh-start review of #152 had finished (its closing comment was found
at 16:32:21 CET). Then the load average was 1.73, 13.45, 31.91 (1, 5, 15 minutes), the tail of
that review. Ten containers of two idle analyst stacks stayed up for the whole run
(`tarifhub-4700-*` and `tarifhub-change-analyst-*`: analyst console, api, db, ollama, phoenix
each), together 6.6 percent CPU at the gate; the containers' virtual machine held its memory throughout. No
other heavy job ran; the top processes before each step were desktop apps and tools at under 9 percent CPU,
except the containers' virtual machine process at 33.6 percent before seed 1.

| Step (2026-12-12, CET) | Load average 1, 5, 15 min | Heaviest other process |
|---|---|---|
| base generation, 16:32:44 | 1.85, 12.54, 31.05 | language server 8.7 % |
| training seed 0, 16:33:23 | 1.43, 11.10, 29.67 | the containers' virtual machine 6.6 % |
| training seed 1, 16:41:34 | 1.46, 3.21, 17.22 | the containers' virtual machine 33.6 % |
| training seed 2, 16:49:39 | 1.40, 1.73, 10.36 | window server 5.5 % |
| after the last generation, 16:57:45 | 2.41, 2.34, 7.09 | PDF reader 2.2 % |

The original run's load was not recorded.

## Files

| File | Written by |
|---|---|
| `adapter-seed-<n>/train-log.json` | `extractor_mlx.py train`: settings, wall time, peak MLX memory, every loss report (train every 10 iterations, validation before and after) and the adapter's SHA-256 |
| `adapter-seed-<n>/adapter_config.json` | `extractor_mlx.py train` |
| `base/dev-answers.meta.json`, `adapter-seed-<n>/dev-answers.meta.json` | `extractor_mlx.py generate` |
| `dev-report.json` | `extractor_dev_report.py` (metrics and counts only; it holds no sentence text) |
| `SHA256SUMS` | every file of the runs folder, adapter weights, dev answers and console logs included |

Not committed: the adapter weights, the dev answers (they hold model text about dev sentences) and
the console logs. They stay in the runs folder outside the repository; `SHA256SUMS` pins them.
`0000198_adapters.safetensors` is mlx-lm's checkpoint at the last iteration and equals
`adapters.safetensors`.

Added on 27 December 2026: words naming the tooling of an installation removed on 13 December 2026 were replaced in 4 lines of this page. Nothing measured changed. Commit `49531197` holds the page before the edit.
