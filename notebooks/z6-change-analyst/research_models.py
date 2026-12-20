"""Derive the model of every settled call of the research books of Phases 3 and 4 into
daten/books-research/research-models.json, from the result files committed beside the books.

The books (tools/commentary_rag/results/phase3-ledger.jsonl and phase4-ledger.jsonl, byte copies in
daten/books-research/) record no model. The result files of the same runs record, for every call, the
response hash next to the model the API returned. This script joins the two through the response hash
and writes, per settled call, only its response_sha256, its returned_model and the name of the result
file it was read from, plus the SHA-256 of every result file and of every book. It copies no question,
answer or passage text. It stops with an error when a call finds no model, finds more than one, or
differs from its book in attempt, cost or usage.

Standard library only, no network. Run it again after a change to the books or the result files:

    python3 research_models.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = Path("tools/commentary_rag/results")
RESULT_FILES = (
    "2026-11-20-question-D1.json",
    "2026-11-21-phase3-E-comparison.json",
    "2026-11-29-phase4-r1-comparison.json",
)
BOOKS = ("phase3-ledger.jsonl", "phase4-ledger.jsonl")
COPIES = HERE / "daten" / "books-research"
OUT = COPIES / "research-models.json"


def sha256(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def calls_in(value):
    """Every object of a result file that records a response hash next to a returned model."""
    if isinstance(value, dict):
        if value.get("response_sha256") and value.get("returned_model"):
            yield value
        for item in value.values():
            yield from calls_in(item)
    elif isinstance(value, list):
        for item in value:
            yield from calls_in(item)


def main() -> int:
    found: dict[str, list[tuple[str, dict]]] = {}
    result_files = {}
    for name in RESULT_FILES:
        file = ROOT / RESULTS / name
        record = json.loads(file.read_text(encoding="utf-8"))
        result_files[name] = {
            "sha256": sha256(file),
            "configured_model": record["run"]["configuration"]["model"],
        }
        for call in calls_in(record):
            found.setdefault(call["response_sha256"], []).append((name, call))

    books = {}
    for name in BOOKS:
        copy = COPIES / name
        if copy.read_bytes() != (ROOT / RESULTS / name).read_bytes():
            raise SystemExit(
                f"{name}: the copy in daten/ differs from {RESULTS / name}"
            )
        calls = []
        for line in copy.read_text(encoding="utf-8").splitlines():
            event = json.loads(line) if line.strip() else {}
            if event.get("event") != "settle":
                continue
            hits = found.get(event["response_sha256"], [])
            files = {file for file, _ in hits}
            models = {call["returned_model"] for _, call in hits}
            if len(files) != 1 or len(models) != 1:
                raise SystemExit(
                    f"{name}: a settled call finds {len(models)} models in {len(files)} result files"
                )
            file, call = hits[0]
            if any(
                call.get(key) != event.get(key)
                for key in ("attempt", "cost_usd", "usage")
            ):
                raise SystemExit(
                    f"{name}: a settled call differs from {file} in attempt, cost or usage"
                )
            calls.append(
                {
                    "response_sha256": event["response_sha256"],
                    "returned_model": call["returned_model"],
                    "result_file": file,
                }
            )
        books[name] = {"sha256": sha256(copy), "calls": calls}

    derived = {
        "derived_by": Path(__file__).name,
        "result_folder": RESULTS.as_posix(),
        "result_files": result_files,
        "books": books,
    }
    OUT.write_text(json.dumps(derived, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({name: len(book["calls"]) for name, book in books.items()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
