"""MLX training and greedy generation for the Z3 extractor, on Apple silicon (P06, P13).

Runs in a scratch environment with mlx-lm, never in the offline suite (mlx exists only on
Apple silicon; the tests do not import this module):

    uv run --no-project --offline --with mlx-lm==0.32.2 python \\
        tools/commentary_rag/extractor_mlx.py train --model <mlx dir> --data <dataset dir> \\
        --seed 0 --max-tokens <cap> --out <adapter dir>
    uv run --no-project --offline --with mlx-lm==0.32.2 python \\
        tools/commentary_rag/extractor_mlx.py generate --model <mlx dir> [--adapter <dir>] \\
        --items <dataset dir>/dev.jsonl --max-tokens <cap> --out <answers.jsonl>

Every prompt comes from :func:`change_extractor.render`. A training example is the prompt's tokens
followed by the completion's tokens, and the loss covers the completion only (mlx-lm's offset
is the prompt length); generation feeds the same prompt tokens, so training and inference see
identical inputs. Decoding is greedy (mlx-lm's default sampler, argmax) with one token cap.
Hyperparameters are fixed in ``HP`` before the first run (P13's, three epochs); nothing is chosen
on dev. Training reads train-family sentences with at most 3 codes only; generation from the
command line reads dev-family sentences only (the role guard of :mod:`extractor_dataset`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import resource
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_dataset as ds


@dataclass(frozen=True)
class Hyperparameters:
    """LoRA settings, fixed before the first Z3 run (those of P13's spike)."""

    rank: int = 8
    scale: float = 20.0
    dropout: float = 0.0
    num_layers: int = 8
    learning_rate: float = 1e-4
    batch_size: int = 1
    epochs: int = 3
    max_seq_length: int = 2048


HP = Hyperparameters()


def read_items(path: Path) -> list[dict]:
    """Dataset items from a JSONL file."""

    return [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def guarded(items: list[dict], roles: set[str]) -> list[dict]:
    """The items, each checked against the frozen split's role guard."""

    guard = ds.RoleGuard(ds.load_split())
    for item in items:
        guard.require(item["sentence_id"], roles)
    return items


def encode(
    tokenizer: object, item: dict, max_tokens: int
) -> tuple[list[int], int, bool]:
    """Training tokens and loss offset of one item, and whether they equal the whole string's
    tokens (a tokenizer merge across the prompt/target boundary would make them differ)."""

    rendering = ce.render(
        item["edition"], item["sentence"], max_tokens=max_tokens, target=item["target"]
    )
    prompt = tokenizer.encode(rendering.prompt, add_special_tokens=False)
    completion = tokenizer.encode(rendering.completion, add_special_tokens=False)
    whole = tokenizer.encode(rendering.text, add_special_tokens=False)
    return prompt + completion, len(prompt), whole == prompt + completion


def train(
    model_path: str, data_dir: Path, seed: int, max_tokens: int, out_dir: Path
) -> dict:
    """Train one LoRA adapter on the primary train items; validation loss on dev, reported only."""

    import mlx.core as mx  # noqa: PLC0415 - Apple-silicon scratch env only
    import mlx.optimizers as optim  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415
    from mlx_lm.tuner.callbacks import TrainingCallback  # noqa: PLC0415
    from mlx_lm.tuner.trainer import TrainingArgs  # noqa: PLC0415
    from mlx_lm.tuner.trainer import train as mlx_train  # noqa: PLC0415
    from mlx_lm.tuner.utils import linear_to_lora_layers  # noqa: PLC0415
    from mlx_lm.utils import load  # noqa: PLC0415

    train_items = [
        i
        for i in guarded(read_items(Path(data_dir) / "train.jsonl"), {"train"})
        if i["primary"]
    ]
    valid_items = [
        i
        for i in guarded(read_items(Path(data_dir) / "dev.jsonl"), {"dev"})
        if i["primary"]
    ]
    random.seed(seed)
    np.random.seed(seed)
    mx.random.seed(seed)
    started = time.perf_counter()
    model, tokenizer = load(model_path)
    encoded_train = [encode(tokenizer, i, max_tokens) for i in train_items]
    encoded_valid = [encode(tokenizer, i, max_tokens) for i in valid_items]
    train_set = [
        (tokens, offset) for tokens, offset, _ in encoded_train
    ]  # mlx-lm wants pairs
    valid_set = [(tokens, offset) for tokens, offset, _ in encoded_valid]
    model.freeze()
    lora = {"rank": HP.rank, "dropout": HP.dropout, "scale": HP.scale}
    linear_to_lora_layers(model, HP.num_layers, lora)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    iters = HP.epochs * len(train_set) // HP.batch_size
    config = {
        "fine_tune_type": "lora",
        "num_layers": HP.num_layers,
        "lora_parameters": lora,
        "model": model_path,
        "seed": seed,
        "iters": iters,
        "hyperparameters": asdict(HP),
        "train_items": len(train_set),
        "valid_items": len(valid_set),
    }
    (out_dir / "adapter_config.json").write_text(
        json.dumps(config, indent=1) + "\n", encoding="utf-8"
    )

    class Log(TrainingCallback):
        """Collects the reported losses."""

        def __init__(self) -> None:
            self.train: list[dict] = []
            self.valid: list[dict] = []

        def on_train_loss_report(self, train_info: dict) -> None:
            self.train.append({k: float(v) for k, v in train_info.items()})

        def on_val_loss_report(self, val_info: dict) -> None:
            self.valid.append({k: float(v) for k, v in val_info.items()})

    log = Log()
    args = TrainingArgs(
        batch_size=HP.batch_size,
        iters=iters,
        val_batches=-1,
        steps_per_report=10,
        steps_per_eval=iters,
        steps_per_save=iters,
        adapter_file=str(out_dir / "adapters.safetensors"),
        max_seq_length=HP.max_seq_length,
    )
    mlx_train(
        model=model,
        optimizer=optim.Adam(learning_rate=HP.learning_rate),
        train_dataset=train_set,
        val_dataset=valid_set,
        args=args,
        training_callback=log,
    )
    adapter = out_dir / "adapters.safetensors"
    summary = config | {
        "wall_s": round(time.perf_counter() - started, 1),
        "peak_mlx_gb": round(mx.get_peak_memory() / 1e9, 2),
        "max_rss_gb": round(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2
        ),
        "token_boundary_mismatches": sum(
            not ok for _, _, ok in encoded_train + encoded_valid
        ),
        "longest_example_tokens": max(len(t) for t, _ in train_set),
        "adapter_sha256": hashlib.sha256(adapter.read_bytes()).hexdigest(),
        "losses": {"train": log.train, "valid": log.valid},
    }
    (out_dir / "train-log.json").write_text(
        json.dumps(summary, indent=1) + "\n", encoding="utf-8"
    )
    return summary


def generate_items(
    model_path: str, adapter: Path | None, items: list[dict], max_tokens: int
) -> list[dict]:
    """Greedy answers for ``items`` with the base model or the base plus one adapter."""

    import mlx.core as mx  # noqa: PLC0415 - Apple-silicon scratch env only
    from mlx_lm.generate import stream_generate  # noqa: PLC0415
    from mlx_lm.utils import load  # noqa: PLC0415

    mx.reset_peak_memory()
    model, tokenizer = load(model_path, adapter_path=str(adapter) if adapter else None)
    answers = []
    for item in items:
        rendering = ce.render(item["edition"], item["sentence"], max_tokens=max_tokens)
        prompt = tokenizer.encode(rendering.prompt, add_special_tokens=False)
        started = time.perf_counter()
        text, last = "", None
        for response in stream_generate(
            model, tokenizer, prompt, max_tokens=rendering.decoding.max_tokens
        ):
            text += response.text
            last = response
        answers.append(
            {
                "sentence_id": item["sentence_id"],
                "text": text,
                "finish_reason": last.finish_reason if last else None,
                "prompt_tokens": last.prompt_tokens if last else len(prompt),
                "generation_tokens": last.generation_tokens if last else 0,
                "wall_s": round(time.perf_counter() - started, 3),
            }
        )
    peak = round(mx.get_peak_memory() / 1e9, 2)
    for answer in answers:
        answer["peak_mlx_gb_run"] = peak
    return answers


def main(argv: list[str] | None = None) -> int:
    """CLI: ``train`` one seed, or ``generate`` answers for dev items."""

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["train", "generate"])
    parser.add_argument("--model", required=True)
    parser.add_argument("--max-tokens", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--data", type=Path, help="dataset dir (train)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--adapter", type=Path, help="adapter dir (generate)")
    parser.add_argument("--items", type=Path, help="dev items JSONL (generate)")
    args = parser.parse_args(argv)
    if args.command == "train":
        summary = train(args.model, args.data, args.seed, args.max_tokens, args.out)
        print(json.dumps({k: v for k, v in summary.items() if k != "losses"}, indent=1))
        return 0
    items = guarded(read_items(args.items), {"dev"})
    started = time.perf_counter()
    answers = generate_items(args.model, args.adapter, items, args.max_tokens)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        "".join(json.dumps(a, ensure_ascii=False) + "\n" for a in answers),
        encoding="utf-8",
    )
    meta = {
        "model": args.model,
        "adapter": str(args.adapter) if args.adapter else None,
        "items": len(answers),
        "max_tokens": args.max_tokens,
        "wall_s": round(time.perf_counter() - started, 1),
        "max_rss_gb": round(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2
        ),
        "peak_mlx_gb": answers[0]["peak_mlx_gb_run"] if answers else None,
        "prompt_sha256": hashlib.sha256(ce.SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
        "template_sha256": ce.template_sha256(),
    }
    args.out.with_suffix(".meta.json").write_text(
        json.dumps(meta, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(meta, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
