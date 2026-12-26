"""Ask the six cells of plan.md and keep what came back, without showing any of it.

    python3 ask_orders.py ask <claude|local> <API address> <folder>   the route's three cells, one after the other
    python3 ask_orders.py collect <folder>                            <folder>/orders.json from both routes

Each cell goes the way of the page: the answer, the simple search, «Modell ordnet». The first reply counts. Only a status the
answer itself marks as technical is asked again, at most twice. Printed are counts alone, because the judge reads the session.
Standard library only; the API is the product's own (`scripts/analyst start`) with the route set in its environment."""

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import order_code  # noqa: E402

ANSWERS = {"pair-a": ["4700.00", "1368.00"], "4700.00": ["4700.00"], "1368.00": ["1368.00"]}
ROUTES = ("claude", "local")
GROUPS = {"pair-a": 6, "4700.00": 3, "1368.00": 2}  # groups of two or more sentences, counted before any request
ATTEMPTS = 3
APPROVALS = HERE.parents[2] / "docs" / "evidence" / "2026-12-20-evidence-answer" / "approvals.json"


def call(base: str, path: str, body: dict | None = None) -> dict | list:
    """One request to the own API, without a proxy."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(base + path, data=data, headers={"content-type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=1500) as reply:
        return json.load(reply)


def blocks(answer: dict) -> list[tuple[str, list[dict]]]:
    """Each position's elements, then the pair's."""
    return [(b["position"], b["elements"]) for b in answer["positions"]] + ([("pair", answer["pair"]["elements"])] if answer["pair"] else [])


def groups(answer: dict) -> dict[str, list[str]]:
    """Per block and role the sentences' row numbers in the order shown, where there are two or more."""
    out: dict[str, list[str]] = {}
    for name, elements in blocks(answer):
        for e in elements:
            if e["kind"] == "commentary" and e.get("list_text") is None:
                out.setdefault(f"{name}/{e['role']}", []).append(e["approval"].rpartition(":")[2])
    return {g: rows for g, rows in out.items() if len(rows) > 1}


def content(answer: dict) -> str:
    """What the answer says, whatever the order inside a block."""
    rest = {k: v for k, v in answer.items() if k not in ("revision", "created_at", "positions", "pair")}
    said = [(name, sorted(json.dumps(e, sort_keys=True) for e in elements)) for name, elements in blocks(answer)]
    return json.dumps([rest, said], sort_keys=True)


def attempt(base: str, key: str, positions: list[str]) -> tuple[dict, dict]:
    """One question on the page's way: the simple search's answer and the order step's facts."""
    first = call(base, "/api/v1/evidence-answers", {"comparison": key, "positions": positions})
    fixed = call(base, f"/api/v1/evidence-answers/{first['answer_id']}/search", {})
    facts = call(base, f"/api/v1/evidence-answers/{first['answer_id']}/order", {})
    if fixed["search"]["state"] != "ausgeführt" or content(facts["answer"]) != content(fixed):
        raise SystemExit("stopped: the search did not run or the order step changed more than the order")
    return fixed, facts


def ask(route: str, base: str, folder: Path) -> None:
    """The three cells of a route."""
    target, log = folder / f"cells-{route}.json", folder / f"attempts-{route}.jsonl"
    if log.exists():
        raise SystemExit(f"stopped: {log.name} exists, each cell is asked once")
    key = call(base, "/api/v1/comparisons")[0]["comparison_key"]
    cells, fixed_of = [], {}
    for name, positions in ANSWERS.items():
        tried = []
        while True:
            fixed, facts = attempt(base, key, positions)
            with log.open("a", encoding="utf-8") as kept:  # at once, so that no reply is lost
                kept.write(json.dumps({"answer": name, "fixed": fixed, "facts": facts}, ensure_ascii=False) + "\n")
            tried.append({k: facts[k] for k in ("run_id", "status", "technical", "elapsed_ms", "cost_usd", "cost_complete", "steps")})
            if not facts["technical"] or len(tried) == ATTEMPTS:
                break
        if facts["route"] not in (route, None) or len(groups(fixed)) != GROUPS[name]:
            raise SystemExit("stopped: another route or another number of groups than counted before")
        fixed_of[name] = groups(fixed)
        ordered = facts["status"] == "ordered"
        order = groups(facts["answer"]) if ordered else {}
        moved = sum(order[g] != rows for g, rows in fixed_of[name].items()) if ordered else 0
        if moved != facts["moved"]:
            raise SystemExit("stopped: the API counts other moved groups than its answer shows")
        cells.append({"answer": name, "route": route, "status": facts["status"], "groups": order, "model": facts["model"],
                      "run_id": facts["run_id"], "date": facts["answer"]["created_at"], "moved": moved,
                      "cost_usd": round(sum(t["cost_usd"] for t in tried), 6), "attempts": tried})
    target.write_text(json.dumps({"fixed": fixed_of, "cells": cells}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(cells)} Zellen einer Route gefragt")


def collect(folder: Path) -> None:
    """orders.json from both routes, and the four denominators."""
    parts = [json.loads((folder / f"cells-{r}.json").read_text(encoding="utf-8")) for r in ROUTES]
    if parts[0]["fixed"] != parts[1]["fixed"]:
        raise SystemExit("stopped: the fixed order differs between the routes")
    data = {"approvals_sha256": hashlib.sha256(APPROVALS.read_bytes()).hexdigest(), "fixed": parts[0]["fixed"],
            "cells": [c for p in parts for c in p["cells"]]}
    target = folder / "orders.json"
    if target.exists():
        raise SystemExit("stopped: orders.json exists")
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    usable = sum(c["status"] == "ordered" for c in data["cells"])
    print(f"{len(data['cells'])} Zellen gefragt, {usable} brauchbar, {len(order_code.comparisons(data))} Vergleiche")


if __name__ == "__main__":
    if sys.argv[1:2] == ["ask"] and len(sys.argv) == 5 and sys.argv[2] in ROUTES:
        ask(sys.argv[2], sys.argv[3].rstrip("/"), Path(sys.argv[4]))
    elif sys.argv[1:2] == ["collect"] and len(sys.argv) == 3:
        collect(Path(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
