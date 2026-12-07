"""Docling adapter: one PDF page through Docling's standard PDF pipeline, normalised.

Runs inside its own environment (docling, rapidocr and onnxruntime installed there, never in a
repository lockfile) and is called by ocr_driver.py:

    python run_docling.py --pdf <file> --page <n> --out <file.json> [--artifacts <folder>]

The pipeline is Docling's standard one with OCR by RapidOCR (onnxruntime, language "german",
which Docling resolves to PP-OCRv6) and table structure by TableFormer (Docling's default,
accurate mode with cell matching), on the CPU. Docling reads a native page's text layer itself and
runs OCR only on bitmap areas; the output counts the text cells Docling kept from OCR (ocr_cells;
ocr_ran means at least one), which is not the same as whether its OCR stage ran: on native pages
that stage took time and kept nothing. The OCR model files are the ones in the artifacts folder
(RapidOcr/). Timings: model loading, the first conversion (cold) and a second conversion of
the same page in the same process (warm). The DoclingDocument export is written beside the output.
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

from ocr_normalize import from_docling  # noqa: E402


def _versions() -> dict:
    names = (
        "docling",
        "docling-core",
        "docling-parse",
        "docling-ibm-models",
        "rapidocr",
        "onnxruntime",
        "torch",
    )
    return {n: metadata.version(n) for n in names}


def main() -> int:
    """Convert the page twice (cold, warm) and write the normalised output with timings."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--page", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--artifacts")
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()

    started = time.perf_counter()
    from docling.datamodel.accelerator_options import (  # noqa: PLC0415
        AcceleratorDevice,
        AcceleratorOptions,
    )
    from docling.datamodel.base_models import InputFormat  # noqa: PLC0415
    from docling.datamodel.pipeline_options import PdfPipelineOptions, RapidOcrOptions  # noqa: PLC0415
    from docling.datamodel.settings import settings  # noqa: PLC0415
    from docling.document_converter import DocumentConverter, PdfFormatOption  # noqa: PLC0415

    imported = time.perf_counter() - started
    settings.debug.profile_pipeline_timings = True
    options = PdfPipelineOptions(
        do_ocr=True,
        do_table_structure=True,
        ocr_options=RapidOcrOptions(lang=["german"], backend="onnxruntime"),
        accelerator_options=AcceleratorOptions(
            device=AcceleratorDevice.CPU, num_threads=args.threads
        ),
        generate_parsed_pages=True,
    )
    if args.artifacts:
        options.artifacts_path = args.artifacts
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )
    t0 = time.perf_counter()
    converter.initialize_pipeline(InputFormat.PDF)
    load = time.perf_counter() - t0
    page_range = (args.page, args.page)
    t0 = time.perf_counter()
    result = converter.convert(args.pdf, page_range=page_range)
    cold = time.perf_counter() - t0
    t0 = time.perf_counter()
    converter.convert(args.pdf, page_range=page_range)
    warm = time.perf_counter() - t0

    cells = ocr_cells = 0
    for page in result.pages:
        parsed = getattr(page, "parsed_page", None)
        for cell in getattr(parsed, "textline_cells", None) or []:
            cells += 1
            ocr_cells += bool(getattr(cell, "from_ocr", False))
    doc = result.document.export_to_dict()
    page_no = (
        args.page
        if str(args.page) in doc.get("pages", {})
        else int(next(iter(doc["pages"])))
    )
    raw = args.out.with_suffix(".docling.json")
    raw.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    output = {
        "tool": "docling",
        "versions": _versions(),
        "options": {
            "ocr": "RapidOCR, backend onnxruntime, lang german (PP-OCRv6), model size "
            + options.ocr_options.model_size,
            "table_structure": f"TableFormer, mode {options.table_structure_options.mode.value}, "
            f"cell matching {options.table_structure_options.do_cell_matching}",
            "device": "cpu",
            "threads": args.threads,
            "artifacts_path": args.artifacts,
        },
        "status": str(result.status.value),
        "timing": {
            "import_s": imported,
            "load_s": load,
            "convert_cold_s": cold,
            "convert_warm_s": warm,
        },
        "stage_timings_s": {k: sum(v.times) for k, v in result.timings.items()},
        "text_cells": cells,
        "ocr_cells": ocr_cells,
        "ocr_ran": ocr_cells > 0,
        "markdown": result.document.export_to_markdown(),
        "raw_export": str(raw),
        "normalised": from_docling(doc, page_no=page_no),
    }
    args.out.write_text(
        json.dumps(output, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
