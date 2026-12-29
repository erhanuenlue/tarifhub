"""The stored runs of 20 December 2026: the twelve live runs of docs/evidence/2026-12-20-agent-live/,
served again from committed files only (``GET /api/v1/stored-runs`` and ``.../stored-runs/<cell>``).

It is the fallback for the day the live path does not work, so it depends on nothing the live path
needs: no model, provider, judge, embedding model or store is asked, nothing is booked, and the live
models of the evidence answer are never used (they would fill in fields the stored bodies do not
have). What it reads:

* ``stored-runs.json``: the list that pins every file below by its SHA-256 (and the two readers of
  the stored shape). A file whose hash differs is not shown: its run has the state ``changed``.
* ``manifest.json``: the twelve cells (page, pair, route, way) and each route's model.
* ``answers/P0x.json``: the product page's three bodies of 20 December (the answer, its search or the
  agent's facts, the model's order), read with ``stored_shape`` (that day's shape, frozen).
* ``answers/V0x.json`` and ``stored/runs/V0x.json``: what the comparison page showed, and the API's
  response of that run (``scripts/stored_extract.py`` rebuilt it from the run record); the two
  positions' briefs it was asked with (``stored/briefs/``).
* ``stored/approvals-2026-12-20.json``: the approvals the product answers were built with.

Labelling, the one change to a stored body: each evidence answer says ``mode`` "Wiedergabe" where its
file says "LIVE" (it was live on 20 December), and a comparison run carries ``replay: true``; every
other key and value is the file's. The date shown is the run's own.

Approvals: a product answer is shown only while each of its commentary sentences is still approved
in the first approvals file (``TARIFHUB_EVIDENCE_APPROVALS``, else the evidence folder's) as it was
that day: the same row ID, target, text (SHA-256), role, changes, segments and bridges. The sheet ID in
the reference does not decide: it changed with PR #229 although no such row did. Otherwise the run is
``withheld``. ``approvals_changed`` says where the approved rows of its question differ from those of
that day in any of these. It reads the approvals in effect, both files joined as the evidence answer
joins them (``analyst_api._evidence_approvals``; a file the variable names counts alone): since 24
December Erhan reads the sentence of 1012.00 and 1745.00 as a description, no longer as a reason.

    python tools/commentary_rag/stored_runs.py pin       # writes stored-runs.json from the files
    python tools/commentary_rag/stored_runs.py fixture   # the console's offline fixtures
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent))

import stored_shape

REPO = Path(__file__).resolve().parents[2]
FOLDER = REPO / "docs" / "evidence" / "2026-12-20-agent-live"
LIST = "stored-runs.json"
SCHEMA = "stored-runs/1"
RUN_SCHEMA = "stored-run/1"
DATE = "2026-12-20"
DAY = "stored/approvals-2026-12-20.json"
READERS = ("tools/commentary_rag/stored_shape.py", "apps/tarifguard/lib/stored-shape.ts")
ORIGIN = "GESPEICHERT"
STEPS = ("answer", "search", "agent", "order")
FIXTURE_CELLS = ("P04", "P05", "V01", "V02")  # what the console's offline journeys open
CONSOLE = REPO / "apps" / "tarifguard" / "tests" / "fixtures" / "stored-runs"
InEffect = Callable[[str], Mapping]  # from a comparison's key to the approvals in effect, all files joined


class Unreadable(Exception):
    """The list of pinned files cannot be read: no stored run is shown."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json(data: bytes) -> object:
    return json.loads(data.decode("utf-8"))


def _cell_files(manifest: dict, cell: dict) -> list[str]:
    """The files one cell's run is read from, the manifest first."""
    own = [f"answers/{cell['id']}.json"]
    if cell["path"] == "produkt":
        return ["manifest.json", *own, DAY]
    briefs = [f"stored/briefs/{code}.json" for code in manifest["pairs"][cell["pair"]]]
    return ["manifest.json", *own, f"stored/runs/{cell['id']}.json", *briefs]


def pinned() -> dict:
    """The list as the files on disk give it (``pin`` writes it; a test holds it to the committed one)."""
    manifest = _json((FOLDER / "manifest.json").read_bytes())
    cells = {c["id"]: _cell_files(manifest, c) for c in manifest["cells"]}
    names = sorted({name for files in cells.values() for name in files})
    return {
        "schema": SCHEMA,
        "date": DATE,
        "folder": FOLDER.relative_to(REPO).as_posix(),
        "files": {name: _sha((FOLDER / name).read_bytes()) for name in names},
        "readers": {name: _sha((REPO / name).read_bytes()) for name in READERS},
        "cells": cells,
    }


class _Files:
    """The pinned files of one request: a file is given only when its bytes hold their pin."""

    def __init__(self) -> None:
        try:
            pins = _json((FOLDER / LIST).read_bytes())
            if not isinstance(pins, dict) or pins.get("schema") != SCHEMA:
                raise ValueError("not a list of stored runs")
            self.files: dict[str, str] = dict(pins["files"])
            self.cells: dict[str, list[str]] = {k: list(v) for k, v in pins["cells"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise Unreadable(str(exc)) from exc
        self._read: dict[str, bytes | None] = {}

    def get(self, name: str) -> bytes | None:
        if name not in self._read:
            data = None
            try:
                raw = (FOLDER / name).read_bytes()
                data = raw if name in self.files and _sha(raw) == self.files[name] else None
            except OSError:
                data = None
            self._read[name] = data
        return self._read[name]

    def holds(self, cell: str) -> bool:
        """Every file of the cell's run is there and holds its pin."""
        return cell in self.cells and all(self.get(name) is not None for name in self.cells[cell])


# --------------------------------------------------------------------------- #
# What one run shows
# --------------------------------------------------------------------------- #


def _steps(served: dict) -> dict[str, tuple[int, dict]]:
    """A product file's bodies by step: ``answer`` and ``<answer id>/search|agent|order``."""
    out = {}
    for key, value in served.items():
        step = key.rsplit("/", 1)[-1] if "/" in key else key
        if step not in STEPS or step in out:
            raise ValueError(f"an unknown step {key}")
        out[step] = (value["status"], value["body"])
    return out


def _product(saved: dict) -> dict[str, dict]:
    """The three bodies of a product run, each read with the shape of 20 December."""
    steps = _steps(saved["served"])
    if set(steps) not in ({"answer", "search", "order"}, {"answer", "agent", "order"}):
        raise ValueError("a product run holds an answer, its search or the agent's facts, and the order")
    bodies = {}
    for step, (status, body) in steps.items():
        if status != 200:
            raise ValueError(f"step {step} answered {status}")
        stored_shape.read(step, body)
        if _answer(step, body)["mode"] != "LIVE":
            raise ValueError("a stored product answer was live on 20 December")
        bodies[step] = body
    if len({_answer(s, b)["answer_id"] for s, b in bodies.items()}) != 1:
        raise ValueError("the bodies are of one answer")
    return bodies


def _answer(step: str, body: dict) -> dict:
    return body["answer"] if step in ("agent", "order") else body


def _figures_product(saved: dict, bodies: dict) -> dict:
    """The figures of scripts/table.py ``product``: the model steps of the search and the order."""
    agent = bodies.get("agent")
    facts = [b for s, b in bodies.items() if s in ("agent", "order")]
    steps = [step for f in facts for step in f["steps"]]
    return {
        "model_searches": agent["model_searches"] if agent else None,
        "model_requests": agent["model_requests"] if agent else None,
        "steps": len(steps),
        "input_tokens": sum(s["input_tokens"] or 0 for s in steps),
        "output_tokens": sum(s["output_tokens"] or 0 for s in steps),
        "model_usd": round(sum(f["cost_usd"] for f in facts), 6),
        "judges_usd": 0.0,
        "cost_complete": all(f["cost_complete"] for f in facts),
        "elapsed_ms": saved["elapsed_ms"],
    }


def _figures_comparison(saved: dict) -> dict:
    """The figures of scripts/table.py ``comparison``: what the comparison page showed of the run."""
    usage, accounting = saved["usage"], saved["accounting"]
    model = accounting["accounts"][0]["cost_usd"]
    return {
        "model_searches": None,
        "model_requests": None,
        "steps": usage["calls"],
        "input_tokens": usage["input_tokens"],
        "output_tokens": usage["output_tokens"],
        "model_usd": model,
        "judges_usd": round(accounting["total_usd"] - model, 6),
        "cost_complete": True,
        "elapsed_ms": saved["elapsed_ms"],
    }


def _approves(row: dict) -> tuple:
    """What an approved row approves, as one value to compare; its ``sheet`` is not part of it."""
    fields = (json.dumps(row.get(f), sort_keys=True) for f in ("text_sha256", "role", "changes", "segments", "bridges"))
    return (row["row_id"], *sorted(row.get("target") or []), *fields)


def _approved(rows: list[dict], targets: list[list[str]]) -> set[tuple]:
    return {_approves(r) for r in rows if r.get("status") == "approved" and sorted(r.get("target") or []) in targets}


def _in_effect(path: Path) -> dict | None:
    """The approvals file in effect, or None when it cannot be read: it grants nothing."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("schema") != "approvals/1" or not isinstance(data.get("rows"), list):
        return None
    if not all(isinstance(r, dict) and isinstance(r.get("row_id"), str) for r in data["rows"]):
        return None
    return data


def _references(bodies: dict) -> set[str]:
    out = set()
    for step, body in bodies.items():
        answer = _answer(step, body)
        for block in [*answer["positions"], *([answer["pair"]] if answer["pair"] else [])]:
            out |= {e["approval"] for e in block["elements"] if e["kind"] == "commentary"}
    return out


def _grants(bodies: dict, day: dict, now: dict | None) -> bool:
    """Every commentary sentence of the answer is still approved as it was that day (``_approves``)."""
    key = bodies["answer"]["question"]["comparison_key"]
    if now is None or now.get("comparison_key") != key or day.get("comparison_key") != key:
        return False
    then = {r["row_id"]: r for r in day["rows"]}
    today = {r["row_id"]: r for r in now["rows"]}
    for reference in _references(bodies):
        sheet, _, row_id = reference.partition(":")
        old, new = then.get(row_id), today.get(row_id)
        if old is None or old.get("status") != "approved" or old.get("sheet") != sheet:
            return False  # the stored card does not name a row approved that day
        if new is None or new.get("status") != "approved" or _approves(new) != _approves(old):
            return False
    return True


def _targets(positions: list[str]) -> list[list[str]]:
    return [[p] for p in positions] + ([sorted(positions)] if len(positions) > 1 else [])


def _comparison(files: _Files, cell: dict, manifest: dict, saved: dict) -> tuple[dict, list[dict]]:
    run = _json(files.get(f"stored/runs/{cell['id']}.json"))
    briefs = [_json(files.get(f"stored/briefs/{code}.json")) for code in manifest["pairs"][cell["pair"]]]
    provider = run["provider"]
    holds = (
        run["run_id"] == saved["run_id"]
        and (provider["route"], provider["model"]) == (cell["route"], manifest["routes"][cell["route"]]["model"])
        and "replay" not in run
        and "mock" not in run
        and [b["code"] for b in briefs] == manifest["pairs"][cell["pair"]]
        and {b["comparison_key"] for b in briefs} == {manifest["comparison"]}
    )
    if not holds:
        raise ValueError("the stored comparison run is not the cell's")
    return run, briefs


def _row(files: _Files, manifest: dict | None, cell_id: str, approvals: Path, in_effect: InEffect) -> tuple[dict, dict | None]:
    """One run's row of the list and, when it is shown, what it serves."""
    row = {"cell": cell_id, "origin": ORIGIN, "state": "changed", "approvals_changed": False}
    cell = next((c for c in (manifest or {}).get("cells", []) if c["id"] == cell_id), None)
    if manifest is None or cell is None:
        return row, None
    model = manifest["routes"][cell["route"]]["model"]
    row |= {
        "page": cell["page"],
        "path": cell["path"],
        "pair": cell["pair"],
        "positions": manifest["pairs"][cell["pair"]],
        "route": cell["route"],
        "model": model,
        "search_way": cell["search_way"],
        "order_way": cell["order_way"],
        "run_id": None,
        "date": None,
        "figures": None,
    }
    if not files.holds(cell_id):
        return row, None
    try:
        saved = _json(files.get(f"answers/{cell_id}.json"))
        if cell["path"] == "produkt":
            bodies = _product(saved)
            facts = [b for s, b in bodies.items() if s in ("agent", "order") and b["model"] is not None]
            if any((f["route"], f["model"]) != (cell["route"], model) for f in facts):
                raise ValueError("a model step of another route")
            answer = bodies["answer"]
            row |= {"run_id": answer["answer_id"], "date": answer["created_at"][:10], "figures": _figures_product(saved, bodies)}
            day = _json(files.get(DAY))
            now = _in_effect(approvals)
            targets = _targets(answer["question"]["positions"])
            today = in_effect(answer["question"]["comparison_key"])["rows"]
            row["approvals_changed"] = now is None or _approved(day["rows"], targets) != _approved(today, targets)
            if not _grants(bodies, day, now):
                return row | {"state": "withheld"}, None
            served = {
                "answer": _relabel(bodies["answer"]),
                "search": _relabel(bodies["search"]) if "search" in bodies else None,
                "agent": _relabel_facts(bodies["agent"]) if "agent" in bodies else None,
                "order": _relabel_facts(bodies["order"]),
            }
            for step, body in served.items():
                if body is not None:
                    stored_shape.read(step, body)
        else:
            run, briefs = _comparison(files, cell, manifest, saved)
            row |= {"run_id": run["run_id"], "date": run["created_at"][:10], "figures": _figures_comparison(saved)}
            served = {"run": {**run, "replay": True}, "briefs": briefs}
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, ValidationError):
        return row | {"state": "unreadable"}, None
    return row | {"state": "shown"}, served


def _relabel(answer: dict) -> dict:
    """The one change to a stored evidence answer: its mode says it is shown again (key order kept)."""
    out = dict(answer)
    out["mode"] = "Wiedergabe"
    return out


def _relabel_facts(facts: dict) -> dict:
    out = dict(facts)
    out["answer"] = _relabel(facts["answer"])
    return out


def _manifest(files: _Files) -> dict | None:
    data = files.get("manifest.json")
    return None if data is None else _json(data)


def listing(approvals: Path, in_effect: InEffect) -> dict:
    """The twelve stored runs, each with its state and figures, in the manifest's order."""
    files = _Files()
    manifest = _manifest(files)
    order = [c["id"] for c in manifest["cells"]] if manifest else list(files.cells)
    return {"schema": SCHEMA, "date": DATE, "runs": [_row(files, manifest, cell, approvals, in_effect)[0] for cell in order]}


def run(cell: str, approvals: Path, in_effect: InEffect) -> dict | None:
    """One stored run with what it serves, or None for a cell the list does not hold."""
    files = _Files()
    if cell not in files.cells:
        return None
    row, served = _row(files, _manifest(files), cell, approvals, in_effect)
    return {"schema": RUN_SCHEMA, **row, "served": served}


def _dump(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=1) + "\n"


def main(argv: list[str]) -> None:
    if argv == ["pin"]:
        (FOLDER / LIST).write_text(_dump(pinned()), encoding="utf-8")
    elif argv == ["fixture"]:
        import analyst_api  # noqa: PLC0415 - the API imports this module

        now = (analyst_api._stored_approvals(), analyst_api._evidence_approvals)
        CONSOLE.mkdir(parents=True, exist_ok=True)
        (CONSOLE / "list.json").write_text(_dump(listing(*now)), encoding="utf-8")
        for cell in FIXTURE_CELLS:
            (CONSOLE / f"{cell}.json").write_text(_dump(run(cell, *now)), encoding="utf-8")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
