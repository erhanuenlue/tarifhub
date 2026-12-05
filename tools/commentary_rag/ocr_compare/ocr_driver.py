"""The OCR comparison driver: page specs in, one comparison JSON out.

Runs each tool on each development page of pages.json, in two labelled conditions: "native" (the
original PDF page with its text layer) and "raster200" (an image-only copy rendered at 200 dpi, a
control for OCR, never a genuine scan). Each parser runs in its own interpreter (its own scratch
environment) under /usr/bin/time, so wall time and peak memory are per run; the parsers write a
normalised output (ocr_normalize.py) that ocr_scoring.py scores against the page's gold. A page
whose original is missing or has no pinned SHA-256 is recorded as "not run: input blocked".

    python tools/commentary_rag/ocr_compare/ocr_driver.py --root <checkout with data/raw/bag/al> \
        --work <scratch folder> --out <comparison.json> [--tools baseline,geometry,docling,paddle_vl]
        [--docling-python <venv python> --docling-artifacts <folder>]
        [--paddle-python <venv python> --paddle-backend native|mlx-vlm-server --paddle-server-url URL]
        [--geometry-script <P14 geometrie.py> --geometry-sha256 <pin>]

Only the standard library is imported here; docling and paddleocr are imported by their adapters
inside their own environments. Sealed material is refused before anything runs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from ocr_normalize import from_pdftotext_bbox, from_pdftotext_layout, words_from_bbox  # noqa: E402
from ocr_scoring import CER_DEFINITION, Gold, score  # noqa: E402

DPI = 200
SEALED = re.compile(r"2027|vorpublikation", re.IGNORECASE)
TOOLS = ("baseline", "geometry", "docling", "paddle_vl")


class SpecError(ValueError):
    """The page specs are malformed or name sealed material."""


def load_specs(path: Path) -> dict:
    """Read pages.json and refuse sealed (2027) material, unknown documents and malformed gold."""
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    documents, pages = spec.get("documents"), spec.get("pages")
    if not isinstance(documents, dict) or not isinstance(pages, list):
        raise SpecError("pages.json needs a documents object and a pages list")
    for key, doc in documents.items():
        fields = " ".join(
            str(doc.get(f) or "") for f in ("role", "edition", "path", "source_url")
        )
        if SEALED.search(fields) or str(doc.get("edition", "")) >= "2027":
            raise SpecError(f"document {key} names sealed 2027 material; refused")
    for page in pages:
        if page.get("document") not in documents:
            raise SpecError(f"page {page.get('id')} names an unknown document")
        try:
            Gold(code=page.get("code"), old=page.get("old"), new=page.get("new"))
        except ValueError as error:
            raise SpecError(f"page {page.get('id')}: gold {error}") from error
    return spec


def parse_time(text: str) -> dict:
    """Wall seconds and peak resident memory from macOS 'time -l' or GNU 'time -v' output."""
    wall = rss = None
    if m := re.search(r"([\d.]+) real", text):
        wall = float(m.group(1))
    elif m := re.search(
        r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): ([\d:.]+)", text
    ):
        parts = [float(p) for p in m.group(1).split(":")]
        wall = sum(v * 60**i for i, v in enumerate(reversed(parts)))
    if m := re.search(r"(\d+)\s+maximum resident set size", text):
        rss = int(m.group(1))
    elif m := re.search(r"Maximum resident set size \(kbytes\): (\d+)", text):
        rss = int(m.group(1)) * 1024
    return {"wall_s": wall, "max_rss_bytes": rss}


def sha256(path: Path) -> str:
    """The file's SHA-256 (hex)."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _timed(command: list[str], **kwargs) -> tuple[subprocess.CompletedProcess, dict]:
    """Run under /usr/bin/time (-l on macOS, -v elsewhere); resource figures from its stderr."""
    flag = "-l" if platform.system() == "Darwin" else "-v"
    done = subprocess.run(
        ["/usr/bin/time", flag, *command], capture_output=True, text=True, **kwargs
    )
    return done, parse_time(done.stderr)


def _pdftotext(args: list[str]) -> tuple[str, float]:
    started = time.perf_counter()
    done = subprocess.run(
        ["pdftotext", *args], capture_output=True, text=True, check=True
    )
    return done.stdout, time.perf_counter() - started


def reference_box(pdf: Path, page: int, code: str) -> list[float] | None:
    """Where the native text layer puts the code: the citation reference (geometry, not gold)."""
    xhtml, _ = _pdftotext(["-f", str(page), "-l", str(page), "-bbox", str(pdf), "-"])
    boxes = [w["bbox"] for w in words_from_bbox(xhtml) if w["text"] == code]
    return boxes[0] if len(boxes) == 1 else None


def make_raster(pdf: Path, page: int, folder: Path, python: str) -> tuple[Path, Path]:
    """The 200 dpi PNG of the page and an image-only one-page PDF holding exactly that image."""
    folder.mkdir(parents=True, exist_ok=True)
    stem = folder / f"p{page}-r{DPI}"
    subprocess.run(
        [
            "pdftoppm",
            "-f",
            str(page),
            "-l",
            str(page),
            "-r",
            str(DPI),
            "-png",
            "-singlefile",
            str(pdf),
            str(stem),
        ],
        check=True,
    )
    png, image_pdf = stem.with_suffix(".png"), stem.with_suffix(".pdf")
    subprocess.run(
        [python, str(HERE / "raster.py"), str(png), str(image_pdf), str(DPI)],
        check=True,
    )
    return png, image_pdf


def run_baseline(pdf: Path, page: int) -> dict:
    """pdftotext -layout and -bbox on one page (poppler, the analyst's current path)."""
    pages = ["-f", str(page), "-l", str(page)]
    layout, t_layout = _pdftotext([*pages, "-layout", str(pdf), "-"])
    bbox, t_bbox = _pdftotext([*pages, "-bbox", str(pdf), "-"])
    return {
        "pdftotext_layout": {
            "normalised": from_pdftotext_layout(layout),
            "seconds": t_layout,
        },
        "pdftotext_bbox": {"normalised": from_pdftotext_bbox(bbox), "seconds": t_bbox},
    }


def run_geometry(pdf: Path, spec: dict, script: Path, folder: Path) -> dict:
    """P14's geometry rule, run unchanged on a one-entry gold file (its own verdict: it compares
    canonical floats, format(float(v), 'g'), not printed strings)."""
    gold = folder / f"geometry-gold-{spec['page']}.json"
    gold.write_text(
        json.dumps(
            [
                {
                    "page": spec["page"],
                    "code": spec["code"],
                    "gold": [spec["old"], spec["new"]],
                }
            ]
        ),
        encoding="utf-8",
    )
    done, resources = _timed(
        [
            "uv",
            "run",
            "--no-project",
            "--with",
            "pdfplumber==0.11.11",
            "python",
            "-I",
            str(script),
            str(pdf),
            str(gold),
        ]
    )
    try:
        verdict = json.loads(done.stdout)
    except json.JSONDecodeError:
        verdict = {"error": done.stdout[-500:] + done.stderr[-500:]}
    return {"verdict": verdict, "resources": resources, "exit": done.returncode}


def run_adapter(
    python: str, adapter: str, arguments: list[str], out: Path, env: dict
) -> dict:
    """One parser adapter in its own environment; its JSON output plus the /usr/bin/time figures."""
    done, resources = _timed(
        [python, str(HERE / adapter), *arguments, "--out", str(out)], env=env
    )
    result = {"exit": done.returncode, "resources": resources}
    if done.returncode == 0 and out.exists():
        result.update(json.loads(out.read_text(encoding="utf-8")))
    else:
        result["error"] = (done.stdout[-1500:] + "\n" + done.stderr[-3000:]).strip()
    return result


def _scored(run: dict, gold: Gold, ref: list[float] | None) -> dict:
    if "normalised" in run:
        run["score"] = score(run["normalised"], gold, ref)
    return run


def main(argv: list[str] | None = None) -> int:
    """Run the comparison and write the comparison JSON."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--specs", type=Path, default=HERE / "pages.json")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tools", default=",".join(TOOLS))
    parser.add_argument(
        "--pages", default="", help="comma-separated page ids (default: all)"
    )
    parser.add_argument("--conditions", default="native,raster200")
    parser.add_argument("--docling-python")
    parser.add_argument("--docling-artifacts")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--paddle-python")
    parser.add_argument("--paddle-backend", default="native")
    parser.add_argument("--paddle-server-url")
    parser.add_argument("--geometry-script", type=Path)
    parser.add_argument("--geometry-sha256")
    args = parser.parse_args(argv)
    import os  # noqa: PLC0415 (environment for the adapters only)

    spec = load_specs(args.specs)
    tools = [t for t in args.tools.split(",") if t]
    conditions = [c for c in args.conditions.split(",") if c]
    wanted = {p for p in args.pages.split(",") if p}
    env = {**os.environ, "OMP_NUM_THREADS": str(args.threads)}
    if args.geometry_script and args.geometry_sha256:
        if sha256(args.geometry_script) != args.geometry_sha256:
            raise SpecError("the geometry script does not match its pinned SHA-256")
    result = {
        "spec_sha256": sha256(args.specs),
        "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "machine": {"platform": platform.platform(), "machine": platform.machine()},
        "pdftotext": subprocess.run(
            ["pdftotext", "-v"], capture_output=True, text=True
        ).stderr.splitlines()[0],
        "cer_definition": CER_DEFINITION,
        "conditions": {
            "native": "the original PDF page, text layer included",
            "raster200": f"image-only copy at {DPI} dpi (pdftoppm), wrapped into a one-page PDF: an OCR control, not a genuine scan",
        },
        "pages": [],
    }
    for page in spec["pages"]:
        if wanted and page["id"] not in wanted:
            continue
        doc = spec["documents"][page["document"]]
        record = {
            k: page[k]
            for k in (
                "id",
                "document",
                "page",
                "code",
                "old",
                "new",
                "kind",
                "gold_source",
            )
            if k in page
        }
        pdf = args.root / doc["path"]
        if not doc.get("sha256") or not pdf.is_file():
            record["status"] = "not run: input blocked"
            record["why"] = doc.get("blocked") or f"{doc['path']} missing under --root"
            result["pages"].append(record)
            continue
        digest = sha256(pdf)
        if digest != doc["sha256"]:
            record["status"] = "not run: SHA-256 mismatch"
            record["sha256_found"] = digest
            result["pages"].append(record)
            continue
        record.update(status="run", sha256=digest, source_url=doc["source_url"])
        gold = Gold(code=page["code"], old=page["old"], new=page["new"])
        folder = args.work / page["id"]
        folder.mkdir(parents=True, exist_ok=True)
        ref = reference_box(pdf, page["page"], page["code"])
        record["reference_box"] = ref
        inputs = {"native": (pdf, page["page"])}
        if "raster200" in conditions and args.docling_python:
            png, image_pdf = make_raster(pdf, page["page"], folder, args.docling_python)
            inputs["raster200"] = (image_pdf, 1)
            record["raster200"] = {
                "png": str(png),
                "png_sha256": sha256(png),
                "pdf_sha256": sha256(image_pdf),
            }
        runs = {}
        for condition, (source, number) in inputs.items():
            if condition not in conditions:
                continue
            cond = runs.setdefault(condition, {})
            if "baseline" in tools:
                for name, run in run_baseline(source, number).items():
                    cond[name] = _scored(run, gold, ref)
            if "geometry" in tools and args.geometry_script:
                geo_spec = {**page, "page": number}
                cond["geometry_p14"] = run_geometry(
                    source, geo_spec, args.geometry_script, folder
                )
            if "docling" in tools and args.docling_python:
                out = folder / f"docling-{condition}.json"
                arguments = [
                    "--pdf",
                    str(source),
                    "--page",
                    str(number),
                    "--threads",
                    str(args.threads),
                ]
                if args.docling_artifacts:
                    arguments += ["--artifacts", args.docling_artifacts]
                cond["docling"] = _scored(
                    run_adapter(
                        args.docling_python, "run_docling.py", arguments, out, env
                    ),
                    gold,
                    ref,
                )
            if "paddle_vl" in tools and args.paddle_python and condition == "raster200":
                out = folder / f"paddle_vl-{args.paddle_backend}.json"
                arguments = [
                    "--image",
                    record["raster200"]["png"],
                    "--dpi",
                    str(DPI),
                    "--backend",
                    args.paddle_backend,
                ]
                if args.paddle_server_url:
                    arguments += ["--server-url", args.paddle_server_url]
                cond["paddle_vl"] = _scored(
                    run_adapter(
                        args.paddle_python, "run_paddle_vl.py", arguments, out, env
                    ),
                    gold,
                    ref,
                )
        record["runs"] = runs
        result["pages"].append(record)
    result["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    args.out.write_text(
        json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
