"""`build` and `score` of order_code.py on invented orders, before any request to a model.

    python3 try_invented.py

It calls the script as the plan does, in a temporary folder, and stops at the first case that does not hold."""

import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CODE = Path(__file__).resolve().parent / "order_code.py"
FIXED = {
    "pair-a": {"4700.00/grund": ["Z1", "Z2", "Z3"], "pair/zusammenhang": ["Z8", "Z9"]},
    "4700.00": {"4700.00/grund": ["Z1", "Z2", "Z3"], "4700.00/folge": ["Z4", "Z5"]},
    "1368.00": {"1368.00/grund": ["Z6", "Z7"]},
}
ANSWERS, ROUTES = list(FIXED), ("claude", "local")


def cell(answer: str, route: str, change: dict | None = None, status: str = "ordered") -> dict:
    return {"answer": answer, "route": route, "status": status, "groups": {**FIXED[answer], **(change or {})} if status == "ordered" else {}}


def run(folder: Path, *names: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CODE), *names], cwd=folder, capture_output=True, text=True, check=False)


def built(cells: list[dict]) -> tuple[Path, dict, dict]:
    """The folder, the sides and what the code shows the judge."""
    folder = Path(tempfile.mkdtemp())
    (folder / "orders.json").write_text(json.dumps({"approvals_sha256": "ab" * 32, "fixed": FIXED, "cells": cells}))
    done = run(folder, "build", "orders.json", "sides.json")
    assert done.returncode == 0, done.stderr
    payload = done.stdout.strip().split(".")[1]
    return folder, json.loads((folder / "sides.json").read_text()), json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def scored(folder: Path, sides: dict, said: dict[str, str]) -> dict:
    """The count for verdicts named by what the judge preferred: model, fixed, gleich or offen."""
    side = {k: {v["A"]: "A", v["B"]: "B", "gleich": "gleich", "offen": "offen"} for k, v in sides["comparisons"].items()}
    verdicts = {k: {"urteil": side[k][said[k]], "erkannt": False, "warum": ""} for k in side}
    (folder / "verdict.json").write_text(json.dumps({"code": sides["code"], "verdicts": verdicts}))
    done = run(folder, "score", "orders.json", "sides.json", "verdict.json")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def main() -> None:
    turned = {"4700.00": {"4700.00/grund": ["Z3", "Z1", "Z2"]}, "1368.00": {"1368.00/grund": ["Z7", "Z6"]}, "pair-a": {"pair/zusammenhang": ["Z9", "Z8"]}}

    folder, sides, shown = built([cell(a, r, turned[a]) for a in ANSWERS for r in ROUTES])
    assert len(shown["c"]) == 3 and all(sorted(k["routes"]) == ["claude", "local"] for k in sides["comparisons"].values())
    assert all(set(c) == {"id", "q", "a", "b"} and list(c["a"]) == list(turned[c["q"]]) for c in shown["c"])
    result = scored(folder, sides, {"K1": "model", "K2": "model", "K3": "fixed"})
    assert (result["total"]["comparisons"], result["reading"]) == (3, "model") and result["routes"]["claude"] == result["routes"]["local"]
    print("equal orders on both routes: one comparison for both, only the groups that differ")

    cells = [cell(a, "claude", turned[a]) for a in ANSWERS] + [cell("pair-a", "local", status="not_a_permutation"), cell("4700.00", "local"), cell("1368.00", "local")]
    folder, sides, shown = built(cells)
    result = scored(folder, sides, {"K1": "model", "K2": "fixed", "K3": "gleich"})
    assert (result["cells"], result["ordered"], len(shown["c"])) == (6, 5, 3) and result["routes"]["local"]["comparisons"] == 0
    assert result["reading"] == "none"
    print("an unusable cell and two orders equal to the fixed one: asked 6, usable 5, compared 3")

    for cells in ([cell(a, r) for a in ANSWERS for r in ROUTES], [cell(a, r, status="incomplete") for a in ANSWERS for r in ROUTES]):
        folder, sides, shown = built(cells)
        assert shown["c"] == [] and sides["comparisons"] == {}
        result = scored(folder, sides, {})
        assert (result["total"]["comparisons"], result["reading"]) == (0, "none")
    print("no comparison at all: an empty code, and nothing is counted")

    other = {"4700.00": {"4700.00/folge": ["Z5", "Z4"]}, "1368.00": {}, "pair-a": {"4700.00/grund": ["Z2", "Z1", "Z3"]}}
    folder, sides, shown = built([cell(a, "claude", turned[a]) for a in ANSWERS] + [cell(a, "local", other[a]) for a in ANSWERS])
    assert len(shown["c"]) == 5 and sorted(v["A"] for v in sides["comparisons"].values()).count("model") in (2, 3)
    names = list(sides["comparisons"])
    half = scored(folder, sides, dict(zip(names, ["model", "model", "gleich", "offen", "fixed"], strict=True)))
    more = scored(folder, sides, dict(zip(names, ["fixed", "fixed", "fixed", "model", "offen"], strict=True)))
    assert (half["reading"], more["reading"]) == ("none", "fixed") and half["total"]["undecided"] == 1
    print("five comparisons: 2 of 5 is no majority, 3 of 5 is one, «gleich» and «offen» stay in n")

    again = run(folder, "build", "orders.json", "sides.json")
    assert again.returncode != 0
    (folder / "verdict.json").write_text(json.dumps({"code": "00000000", "verdicts": {}}))
    assert run(folder, "score", "orders.json", "sides.json", "verdict.json").returncode != 0
    folder = Path(tempfile.mkdtemp())
    (folder / "orders.json").write_text(json.dumps({"approvals_sha256": "ab" * 32, "fixed": FIXED, "cells": [cell("1368.00", "local", {"1368.00/grund": ["Z7"]})]}))
    assert run(folder, "build", "orders.json", "sides.json").returncode != 0
    print("refused: a second draw, a verdict of another code, an order that leaves a sentence out")


if __name__ == "__main__":
    main()
