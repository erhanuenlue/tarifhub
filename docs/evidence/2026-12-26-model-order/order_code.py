"""The blind comparison of the fixed order with the model's.

`build orders.json key.json` draws sides and sequence and prints the code for the judgement page.
`score orders.json key.json verdict.json` counts the author's verdicts. orders.json: approvals_sha256,
fixed {answer: {group: [rows]}}, cells [{answer, route, status, groups {group: [rows]}, ...}]."""

import base64
import itertools
import json
import secrets
import sys
import zlib
from pathlib import Path

RNG = secrets.SystemRandom()


def comparisons(data: dict) -> list[dict]:
    """One comparison per answer and distinct model order that differs from the fixed one; two routes
    with the same order share it."""
    out: list[dict] = []
    for cell in data["cells"]:
        if cell["status"] != "ordered":
            continue
        fixed = data["fixed"][cell["answer"]]
        if {g: sorted(z) for g, z in cell["groups"].items()} != {g: sorted(z) for g, z in fixed.items()}:
            raise SystemExit(f"{cell['answer']} {cell['route']}: not the approved sentences of each group")
        moved = {g: z for g, z in cell["groups"].items() if z != fixed[g]}
        same = [c for c in out if (c["answer"], c["model"]) == (cell["answer"], moved)]
        if same:
            same[0]["routes"].append(cell["route"])
        elif moved:
            out.append({"answer": cell["answer"], "routes": [cell["route"]], "model": moved,
                        "fixed": {g: fixed[g] for g in moved}})
    return out


def build(data: dict) -> tuple[str, dict]:
    sequences = list(itertools.permutations(comparisons(data)))
    neighbours = [sum(a["answer"] == b["answer"] for a, b in itertools.pairwise(s)) for s in sequences]
    rows = RNG.choice([s for s, n in zip(sequences, neighbours, strict=True) if n == min(neighbours)])
    sides = ["model", "fixed"] * (len(rows) // 2) + RNG.sample(["model", "fixed"], len(rows) % 2)
    RNG.shuffle(sides)
    key, shown = {}, []
    for n, (row, a) in enumerate(zip(rows, sides, strict=True), 1):
        b = "fixed" if a == "model" else "model"
        key[f"K{n}"] = {"answer": row["answer"], "routes": row["routes"], "A": a, "B": b}
        shown.append({"id": f"K{n}", "q": row["answer"], "a": row[a], "b": row[b]})
    body = json.dumps({"p": data["approvals_sha256"][:12], "c": shown}, separators=(",", ":"))
    payload = base64.urlsafe_b64encode(body.encode()).decode().rstrip("=")
    crc = f"{zlib.crc32(payload.encode()):08x}"
    return f"RV1.{payload}.{crc}", {"code": crc, "comparisons": key}


def score(data: dict, key: dict, verdict: dict) -> dict:
    if verdict["code"] != key["code"] or set(verdict["verdicts"]) != set(key["comparisons"]):
        raise SystemExit("the verdict belongs to another code or misses a comparison")
    empty = {"comparisons": 0, "model": 0, "same": 0, "fixed": 0, "undecided": 0, "recognised": 0}
    total, routes = dict(empty), {c["route"]: dict(empty) for c in data["cells"]}
    for name, sides in key["comparisons"].items():
        said = verdict["verdicts"][name]
        winner = {"A": sides["A"], "B": sides["B"], "gleich": "same", "offen": "undecided"}[said["urteil"]]
        for count in [total, *(routes[r] for r in sides["routes"])]:
            count["comparisons"] += 1
            count[winner] += 1
            count["recognised"] += bool(said["erkannt"])
    n = total["comparisons"]
    reading = "model" if 2 * total["model"] > n else "fixed" if 2 * total["fixed"] > n else "none"
    return {"cells": len(data["cells"]), "ordered": sum(c["status"] == "ordered" for c in data["cells"]),
            "total": total, "routes": routes, "reading": reading}


if __name__ == "__main__":
    command, *names = sys.argv[1:]
    files = [Path(n) for n in names]
    orders = json.loads(files[0].read_text())
    if command == "build":
        if files[1].exists():
            raise SystemExit("the key exists: sides are drawn once")
        code, drawn = build(orders)
        files[1].write_text(json.dumps(drawn, indent=1) + "\n")
        print(code)
    else:
        print(json.dumps(score(orders, *(json.loads(f.read_text()) for f in files[1:])), indent=1))
