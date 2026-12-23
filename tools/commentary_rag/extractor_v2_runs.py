"""The two generations of the V1/V2 comparison that ``extractor_mlx.py`` does not offer.

Training and the development answers run with ``extractor_mlx.py``, unchanged. This script adds the two
diagnostics fixed in ``extractor_v2_decision.py``, in the same scratch environment and with the same
prompt, model and greedy decoding:

* ``train-answers``: an adapter's answers for its own training sentences (at most three codes);
* ``spans``: for each gold entry of the development items, the model gets the correct answer up to
  ``"beleg":[`` and writes the two numbers.

    $ENV python extractor_v2_runs.py train-answers --model <id> --adapter <dir> --data <own dir> \\
        --version <v1 or v2> --max-tokens 2374 --out <dir>/train-answers.jsonl
    $ENV python extractor_v2_runs.py spans --model <id> [--adapter <dir>] --data <V2 dir> \\
        --version v2 --max-tokens 2374 --out <dir>/spans.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_mlx as mlx
import extractor_v2_decision as dec

SPAN_TOKENS = 16  # two offsets of at most four digits, a comma and the bracket


def write_spans(
    model_path: str, adapter: Path | None, items: list[dict], max_tokens: int
) -> list[dict]:
    """The two numbers per gold entry, greedy, until the closing bracket."""

    from mlx_lm.generate import stream_generate  # noqa: PLC0415 - scratch env only
    from mlx_lm.utils import load  # noqa: PLC0415

    model, tokenizer = load(model_path, adapter_path=str(adapter) if adapter else None)
    out = []
    for item in items:
        prompt = ce.render(item["edition"], item["sentence"], max_tokens=max_tokens)
        head = tokenizer.encode(prompt.prompt, add_special_tokens=False)
        whole = tokenizer.encode(item["target"], add_special_tokens=False)
        for index, prefix in enumerate(dec.span_prefixes(item)):
            start = tokenizer.encode(prefix, add_special_tokens=False)
            text = ""
            for response in stream_generate(
                model, tokenizer, head + start, max_tokens=SPAN_TOKENS
            ):
                text += response.text
                if "]" in text:
                    break
            out.append(
                {
                    "sentence_id": item["sentence_id"],
                    "index": index,
                    "text": text,
                    "tokens_as_trained": whole[: len(start)] == start,
                }
            )
    return out


def main(argv: list[str] | None = None) -> int:
    """CLI: ``train-answers`` or ``spans``."""

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["train-answers", "spans"])
    parser.add_argument("--model", required=True)
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--version", choices=dec.VERSIONS, required=True)
    parser.add_argument("--max-tokens", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    dec.verify_freeze()
    started = time.perf_counter()
    if args.command == "train-answers":
        items = [i for i in dec.load_data(args.data, args.version, "train") if i["primary"]]
        answers = mlx.generate_items(args.model, args.adapter, items, args.max_tokens)
    else:
        items = dec.load_data(args.data, args.version, "dev")
        answers = write_spans(args.model, args.adapter, items, args.max_tokens)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        "".join(json.dumps(a, ensure_ascii=False) + "\n" for a in answers),
        encoding="utf-8",
    )
    meta = {
        "command": args.command,
        "model": args.model,
        "adapter": str(args.adapter) if args.adapter else None,
        "version": args.version,
        "items": len(items),
        "answers": len(answers),
        "wall_s": round(time.perf_counter() - started, 1),
    }
    if args.command == "spans":
        meta["other_tokens_than_trained"] = sum(
            not a["tokens_as_trained"] for a in answers
        )
    args.out.with_suffix(".meta.json").write_text(
        json.dumps(meta, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(meta, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
