"""Portable path for the Z3 adapter: fused GGUF served by llama.cpp, checked against MLX.

mlx-lm cannot write GGUF for qwen3 (P12), so the adapter takes this route:

1. fuse the adapter into the base and dequantize (mlx-lm, Apple silicon):
   ``python -m mlx_lm.fuse --model <mlx dir> --adapter-path <adapter> --save-path <fused> --dequantize``
2. convert the fused Hugging Face checkpoint to GGUF with llama.cpp's converter, in the Linux
   ARM64 image ``ghcr.io/ggml-org/llama.cpp:full`` (``--convert <fused> --outtype q8_0``);
3. serve it with ``llama-server`` from the same image and send each dev sentence's prompt, rendered by
   :func:`change_extractor.render`, to ``/completion`` in raw mode with greedy decoding.

:func:`compare` counts how many exported answers equal the native MLX answers, as text and as parsed
records. The commands themselves run in the evidence script, not in the offline tests.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce


def completion_request(item: dict, max_tokens: int) -> dict:
    """The llama-server ``/completion`` body: the rendered prompt as raw text, greedy decoding."""

    rendering = ce.render(item["edition"], item["sentence"], max_tokens=max_tokens)
    return {
        "prompt": rendering.prompt,
        "n_predict": rendering.decoding.max_tokens,
        "temperature": 0.0,
        "top_k": 1,
        "seed": 0,
        "cache_prompt": False,
        "stream": False,
    }


def llama_server_answers(
    base_url: str, items: Sequence[dict], max_tokens: int, timeout_s: float = 600.0
) -> list[dict]:
    """Answers from a running llama-server for ``items``, in the shape of the MLX answers."""

    answers = []
    for item in items:
        body = json.dumps(completion_request(item, max_tokens)).encode("utf-8")
        request = urllib.request.Request(
            f"{base_url}/completion",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        started = time.perf_counter()
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            reply = json.loads(response.read().decode("utf-8"))
        answers.append(
            {
                "sentence_id": item["sentence_id"],
                "text": reply["content"],
                "finish_reason": "length"
                if reply.get("stop_type") == "limit" or reply.get("stopped_limit")
                else "stop",
                "prompt_tokens": reply.get("tokens_evaluated"),
                "generation_tokens": reply.get("tokens_predicted"),
                "wall_s": round(time.perf_counter() - started, 3),
            }
        )
    return answers


def generate_request(item: dict, model: str, max_tokens: int) -> dict:
    """The Ollama ``/api/generate`` body: the rendered prompt in raw mode (no Ollama template),
    greedy decoding, a context large enough for prompt and cap."""

    rendering = ce.render(item["edition"], item["sentence"], max_tokens=max_tokens)
    return {
        "model": model,
        "prompt": rendering.prompt,
        "raw": True,
        "stream": False,
        "options": {
            "temperature": 0.0,
            "top_k": 1,
            "seed": 0,
            "num_predict": rendering.decoding.max_tokens,
            "num_ctx": 4096,
        },
    }


def ollama_answers(
    base_url: str,
    model: str,
    items: Sequence[dict],
    max_tokens: int,
    timeout_s: float = 600.0,
) -> list[dict]:
    """Answers from an Ollama instance for ``items``, in the shape of the MLX answers."""

    answers = []
    for item in items:
        body = json.dumps(generate_request(item, model, max_tokens)).encode("utf-8")
        request = urllib.request.Request(
            f"{base_url}/api/generate",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        started = time.perf_counter()
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            reply = json.loads(response.read().decode("utf-8"))
        answers.append(
            {
                "sentence_id": item["sentence_id"],
                "text": reply["response"],
                "finish_reason": "length"
                if reply.get("done_reason") == "length"
                else "stop",
                "prompt_tokens": reply.get("prompt_eval_count"),
                "generation_tokens": reply.get("eval_count"),
                "wall_s": round(time.perf_counter() - started, 3),
            }
        )
    return answers


def compare(
    items: Sequence[dict], native: Sequence[dict], exported: Sequence[dict]
) -> dict:
    """How many exported answers equal the native ones: same text, same parsed records."""

    by_native = {a["sentence_id"]: a for a in native}
    by_export = {a["sentence_id"]: a for a in exported}
    text_equal = records_equal = both_valid = 0
    differences = []
    for item in items:
        a, b = by_native[item["sentence_id"]], by_export[item["sentence_id"]]
        pa = ce.parse_output(
            a["text"], item["sentence"], truncated=a.get("finish_reason") == "length"
        )
        pb = ce.parse_output(
            b["text"], item["sentence"], truncated=b.get("finish_reason") == "length"
        )
        same_text = a["text"].strip() == b["text"].strip()
        valid = pa.contract_valid and pb.contract_valid
        same_records = valid and pa.records == pb.records
        text_equal += same_text
        both_valid += valid
        records_equal += same_records
        if not (same_text and same_records):
            differences.append(
                {
                    "sentence_id": item["sentence_id"],
                    "text_equal": same_text,
                    "records_equal": same_records,
                    "native": a["text"],
                    "exported": b["text"],
                }
            )
    return {
        "n": len(items),
        "text_equal": text_equal,
        "records_equal": records_equal,
        "both_valid": both_valid,
        "differences": differences,
    }
