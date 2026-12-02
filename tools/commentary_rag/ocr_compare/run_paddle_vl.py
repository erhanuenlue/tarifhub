"""PaddleOCR-VL adapter: one page image through the PaddleOCR-VL-1.6 pipeline, normalised.

Runs inside its own environment (paddleocr[doc-parser] and paddlepaddle installed there, never in
a repository lockfile) and is called by ocr_driver.py:

    python run_paddle_vl.py --image <page.png> --dpi 200 --out <file.json>
        [--backend native|mlx-vlm-server|llama-cpp-server --server-url <url>]

The pipeline (paddleocr's PaddleOCRVL, pipeline_version v1.6: PP-DocLayoutV3 layout and the
PaddleOCR-VL-1.6-0.9B recogniser) reads pixels only, so it takes the 200 dpi page image; a native
page and its raster control are the same input for it. "native" runs the recogniser in-process on
the CPU with PaddlePaddle; a server backend sends each block to a local OpenAI-compatible server
(mlx-vlm on Apple silicon). Timings: pipeline construction, the first prediction (cold, model
download excluded when the models are cached) and a second prediction of the same image (warm).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from ocr_normalize import from_vl_blocks  # noqa: E402


def _versions() -> dict:
    found = {}
    for name in ("paddleocr", "paddlex", "paddlepaddle", "mlx-vlm", "mlx"):
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return found


def _blocks(data: dict) -> list[dict]:
    res = data.get("res", data)
    return [
        {
            "label": b.get("block_label"),
            "content": b.get("block_content"),
            "bbox": b.get("block_bbox"),
        }
        for b in res.get("parsing_res_list", [])
    ]


def main() -> int:
    """Predict the page twice (cold, warm) and write the normalised output with timings."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    parser.add_argument("--dpi", type=float, default=200.0)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--backend", default="native")
    parser.add_argument("--server-url")
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()

    started = time.perf_counter()
    from paddleocr import PaddleOCRVL  # noqa: PLC0415

    imported = time.perf_counter() - started
    options = {"pipeline_version": "v1.6", "device": "cpu", "cpu_threads": args.threads}
    if args.backend != "native":
        options.update(vl_rec_backend=args.backend, vl_rec_server_url=args.server_url)
    t0 = time.perf_counter()
    pipeline = PaddleOCRVL(**options)
    load = time.perf_counter() - t0
    t0 = time.perf_counter()
    results = list(pipeline.predict(args.image))
    cold = time.perf_counter() - t0
    t0 = time.perf_counter()
    list(pipeline.predict(args.image))
    warm = time.perf_counter() - t0

    data = results[0].json
    markdown = results[0].markdown
    raw = args.out.with_suffix(".paddle.json")
    raw.write_text(json.dumps(data, ensure_ascii=False, default=str), encoding="utf-8")
    blocks = _blocks(data)
    output = {
        "tool": "paddle_vl",
        "versions": _versions(),
        "options": {**options, "dpi": args.dpi},
        "timing": {
            "import_s": imported,
            "load_s": load,
            "convert_cold_s": cold,
            "convert_warm_s": warm,
        },
        "blocks": blocks,
        "markdown": markdown.get("markdown_texts")
        if isinstance(markdown, dict)
        else str(markdown),
        "raw_export": str(raw),
        "normalised": from_vl_blocks(blocks, scale=72.0 / args.dpi),
    }
    args.out.write_text(
        json.dumps(output, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
