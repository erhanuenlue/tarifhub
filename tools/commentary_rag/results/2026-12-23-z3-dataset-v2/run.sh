#!/usr/bin/env bash
# The runs of the Z3 V1/V2 comparison, each arm once: base, V1 seeds 0 to 2, V2 seeds 0 to 2.
# Frozen in extractor_v2_freeze.json before the first training. Usage, from the repository root:
#   results/2026-12-23-z3-dataset-v2/run.sh <runs folder>   (holds data-v1/ and data-v2/)
# The commands of train and generate are those of the repeat run of 12 December 2026; only --data differs.
set -euo pipefail

REPO=$(cd "$(dirname "$0")/../../../.." && pwd)
TOOLS=$REPO/tools/commentary_rag
MODEL=mlx-community/Qwen3-4B-Instruct-2507-4bit
CAP=2374
export HF_HUB_OFFLINE=1
ENV=(uv run --no-project --python 3.12 --with mlx-lm==0.32.2 --with mlx==0.32.5 --with transformers==5.25.1 --with numpy==2.5.5)
cd "$1"
# Before anything is written: the frozen files, the code and all files of both datasets.
python3 -I "$TOOLS/extractor_v2_decision.py" --v1 data-v1 --v2 data-v2
mkdir -p logs

versions() {
    "${ENV[@]}" python -c 'import sys, importlib.metadata as m
print("Python", sys.version.split()[0], *(f"{p} {m.version(p)}" for p in ("mlx-lm", "mlx", "mlx-metal", "transformers", "numpy", "huggingface-hub", "safetensors", "tokenizers")), sep=", ")'
}

# One measured step: wait for a quiet machine (at most 20 minutes), log time, load and the heaviest
# other process, run it once. An output that exists is never written again.
step() {
    local name=$1 out=$2
    shift 2
    if [[ -e $out ]]; then
        echo "refused: $out exists, every arm runs once" >&2
        exit 1
    fi
    local waited=0
    while awk -v l="$(sysctl -n vm.loadavg | awk '{print $2}')" 'BEGIN { exit !(l >= 3) }' && ((waited < 1200)); do
        sleep 15
        waited=$((waited + 15))
    done
    {
        echo "== $name | start $(date -u +%Y-%m-%dT%H:%M:%SZ) | load $(sysctl -n vm.loadavg) | waited ${waited}s"
        ps -Aceo pcpu,comm -r | sed -n 2,4p
    } >>logs/load.txt
    caffeinate -i "$@" >"logs/$name.stdout" 2>"logs/$name.stderr"
    echo "== $name | end $(date -u +%Y-%m-%dT%H:%M:%SZ)" >>logs/load.txt
}

{
    echo "commit $(git -C "$REPO" rev-parse HEAD)"
    versions
} >logs/environment.txt
cmp <(git -C "$REPO" status --porcelain) /dev/null || { echo "refused: the work tree is not clean" >&2; exit 1; }

RUN=("${ENV[@]}" python)
step base-generate base/dev-answers.jsonl "${RUN[@]}" "$TOOLS/extractor_mlx.py" generate --model $MODEL \
    --items data-v2/dev.jsonl --max-tokens $CAP --out base/dev-answers.jsonl
step base-spans base/spans.jsonl "${RUN[@]}" "$TOOLS/extractor_v2_runs.py" spans --model $MODEL \
    --data data-v2 --version v2 --max-tokens $CAP --out base/spans.jsonl
for version in v1 v2; do
    for seed in 0 1 2; do
        dir=$version/adapter-seed-$seed
        step "$version-train-seed-$seed" "$dir" "${RUN[@]}" "$TOOLS/extractor_mlx.py" train --model $MODEL \
            --data "data-$version" --seed "$seed" --max-tokens $CAP --out "$dir"
        step "$version-generate-seed-$seed" "$dir/dev-answers.jsonl" "${RUN[@]}" "$TOOLS/extractor_mlx.py" generate \
            --model $MODEL --adapter "$dir" --items "data-$version/dev.jsonl" --max-tokens $CAP --out "$dir/dev-answers.jsonl"
        step "$version-spans-seed-$seed" "$dir/spans.jsonl" "${RUN[@]}" "$TOOLS/extractor_v2_runs.py" spans \
            --model $MODEL --adapter "$dir" --data data-v2 --version v2 --max-tokens $CAP --out "$dir/spans.jsonl"
        step "$version-train-answers-seed-$seed" "$dir/train-answers.jsonl" "${RUN[@]}" "$TOOLS/extractor_v2_runs.py" train-answers \
            --model $MODEL --adapter "$dir" --data "data-$version" --version "$version" --max-tokens $CAP --out "$dir/train-answers.jsonl"
    done
done
versions >>logs/environment.txt
echo "== done | $(date -u +%Y-%m-%dT%H:%M:%SZ)" >>logs/load.txt
