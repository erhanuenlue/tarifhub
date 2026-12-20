"""Writes what the console needs to open the four runs of the comparison page again (stored runs).

    python3 docs/evidence/2026-12-20-agent-live/scripts/stored_extract.py <LIVE_DIR>

LIVE_DIR is the runs' folder of the live session of 20 December 2026 (``live/`` of its saved work
folder, outside the repository): ``<route>/runs/<run_id>.json`` (the API's run record of each run of
the comparison page) and ``<route>/inst/store.db`` (the copy of the store the route's API served).
Nothing in LIVE_DIR is written: each store file is copied to a temporary folder and opened there,
read only.

It writes, under ``stored/`` beside this folder:

* ``runs/V0x.json``: the response the API sent for the cell's run, rebuilt from the run record the
  way ``analyst_api._agent_run`` wrote it (``{"kind": "agent", **response, ...protocol}``): the
  protocol's keys are dropped, ``answer`` and ``verification`` are the record's ``shown`` (what the
  response carried), ``searches`` keep only the model's search terms (``_search_terms``). The model's
  raw answer, the statements the gate withheld and every judge's verdict stay in the record.
* ``briefs/<code>.json``: the stored brief of each position the four runs ask about, of the
  comparison in ``manifest.json``, as ``GET /api/v1/comparisons/<key>/positions/<code>`` served it:
  ``item`` and ``anchors`` (what the official lines and the question's evidence read), with the
  comparison key, the code and both editions. The briefs of both routes' stores must be equal.
* ``approvals-2026-12-20.json``: the approvals file the answers of that day were built with, byte for
  byte as git holds it at the commit of PR #224 (0f6c15a2; the same blob at the runs' revision
  5b580331 and at fa901d67).

Each written file is scanned for the marks of a key; one found stops the run before anything is kept.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / "stored"
REPO = HERE.parents[2]
APPROVALS = "docs/evidence/2026-12-20-evidence-answer/approvals.json"
APPROVALS_COMMIT = "0f6c15a2"
# the fields of analyst_api.AgentRunResponse, in its order (test_stored_runs checks them against it)
RESPONSE = (
    "run_id", "brief_run_id", "created_at", "provider", "question", "editions", "outcome", "detail",
    "answer", "passages", "searches", "calls", "evidence", "verification", "cost_usd", "elapsed_ms",
    "books", "answer_problems", "attempts", "notice",
)
PROTOCOL = ("kind", "status", "gate", "second_check", "shown", "record", "earlier_records")
MARKS = ("sk-ant", "sk-proj", "x-api-key", "authorization", "api_key", "_API_KEY", "bearer ")


def dump(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=1) + "\n"


def search_terms(arguments: object) -> dict | None:
    """analyst_api._search_terms: the model's search terms and editions, nothing it said it seeks."""
    if not isinstance(arguments, dict):
        return None
    return {k: arguments[k] for k in ("query", "editions") if k in arguments}


def response(record: dict) -> dict:
    """The API's response of the run, from its record."""
    assert set(record) == {*RESPONSE, *PROTOCOL}, sorted(set(record) ^ {*RESPONSE, *PROTOCOL})
    out = {key: record[key] for key in RESPONSE}
    out["answer"] = record["shown"]["answer"]
    out["verification"] = record["shown"]["verification"]
    out["searches"] = [{**s, "arguments": search_terms(s.get("arguments"))} for s in record["searches"]]
    return out


def briefs(live: Path, key: str, codes: list[str]) -> dict[str, dict]:
    """The stored briefs of the codes, read from a copy of each route's store; equal in both."""
    found: dict[str, dict] = {}
    with tempfile.TemporaryDirectory() as tmp:
        for route in ("claude", "local"):
            copy = Path(tmp) / f"{route}.db"
            shutil.copyfile(live / route / "inst" / "store.db", copy)
            con = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
            try:
                for code in codes:
                    (payload,) = con.execute(
                        "SELECT payload FROM position_brief WHERE comparison_key = ? AND code = ?", (key, code)
                    ).fetchone()
                    brief = json.loads(payload)
                    view = {
                        "comparison_key": key,
                        "code": code,
                        "from_edition": brief["from"],
                        "to_edition": brief["to"],
                        "item": brief["item"],
                        "anchors": brief["anchors"],
                    }
                    assert found.setdefault(code, view) == view, f"the routes' stores differ for {code}"
            finally:
                con.close()
    return found


def main(live: Path) -> None:
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    files: dict[Path, str] = {}
    codes: list[str] = []
    for cell in manifest["cells"]:
        if cell["path"] != "vergleich":
            continue
        saved = json.loads((HERE / "answers" / f"{cell['id']}.json").read_text(encoding="utf-8"))
        record = json.loads((live / cell["route"] / "runs" / f"{saved['run_id']}.json").read_text(encoding="utf-8"))
        served = response(record)
        assert served["run_id"] == saved["run_id"] and served["provider"]["route"] == cell["route"]
        assert served["provider"]["model"] == manifest["routes"][cell["route"]]["model"]
        files[OUT / "runs" / f"{cell['id']}.json"] = dump(served)
        codes += [c for c in manifest["pairs"][cell["pair"]] if c not in codes]
    for code, view in briefs(live, manifest["comparison"], codes).items():
        files[OUT / "briefs" / f"{code}.json"] = dump(view)
    day = subprocess.run(
        ["git", "show", f"{APPROVALS_COMMIT}:{APPROVALS}"], cwd=REPO, check=True, capture_output=True
    ).stdout
    for target, text in files.items():
        lowered = text.lower()
        assert not [m for m in MARKS if m.lower() in lowered], f"a key's mark in {target.name}"
    for target, text in files.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    (OUT / "approvals-2026-12-20.json").write_bytes(day)
    print(f"{len(files) + 1} files under {OUT.relative_to(REPO)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
