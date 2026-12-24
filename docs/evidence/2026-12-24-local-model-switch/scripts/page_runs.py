"""One journey through the product page: the console in a fresh browser, the question, the search way and the
order chosen by hand, the finished view and the API's answers kept (the driver of 21 December, copied)."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Mapping
from pathlib import Path

import servers
from design import COMPARISON, HERE, ROOT

DRIVER = HERE / "product-page.cjs"
ANSWERS = "/evidence-answers"


def lines(file: Path) -> list[dict]:
    """The lines of the API's own log, or none."""
    return [json.loads(x) for x in file.read_text(encoding="utf-8").splitlines()] if file.exists() else []


def read(cell: Mapping, seen: Mapping, noted: list[dict]) -> dict:
    """What a journey is: its answers, the page's view and the server's times; ``why`` it is no result."""
    posts = seen.get("posts") or []
    last = "order" if cell["order"] == "modell" else "agent" if cell["way"] == "agent" else "search"
    found: dict = {"state": seen.get("state"), "elapsed_ms": seen.get("elapsed_ms"), "answer": None, "agent": None,
                   "ordered": None, "server_ns": [n["ns"] for n in noted if n["kind"] == "post"]}  # fmt: skip
    found["server_ms"] = round(sum(found["server_ns"]) / 1e6, 3)
    why = [f"driver {seen['error']}"] if seen.get("error") else []
    bodies = [p["body"] for p in posts]
    paths = [p["path"].partition(ANSWERS)[2] for p in posts]
    if any(p["status"] != 200 or not p["body"] for p in posts) or not posts:
        why.append(f"http {[p['status'] for p in posts]}")
    elif paths[-1] != f"/{bodies[0]['answer_id']}/{last}" or not found["state"]:
        why.append("the journey did not reach its last answer")
    else:
        step = bodies[-1]
        found["answer"] = step if last == "search" else step["answer"]
        if last == "agent":
            found["agent"] = {k: v for k, v in step.items() if k != "answer"}
        elif last == "order":
            found["ordered"] = {k: v for k, v in step.items() if k != "answer"}
        if found["state"]["phase"] != "done":
            why.append(f"phase {found['state']['phase']}")
        wanted = "3" if last == "order" and step["origin"] == "Reihenfolge vom Modell geordnet" else None
        if wanted and found["state"]["revision"] != wanted:
            why.append(f"revision {found['state']['revision']}")
    return {**found, "ollama_sent": [n for n in noted if n["kind"] == "ollama"], "technical": bool(why), "why": why,
            "judge_failed": False}  # fmt: skip


def journey(cell: Mapping, *, base: str, api_log: Path, out: Path, model: str) -> dict:
    """Run the driver once. Its picture stays in the scratch folder."""
    out.mkdir(parents=True, exist_ok=True)
    tag = cell["id"]
    number = 1
    while (out / f"{tag}.{number}.json").exists():
        number += 1
    tag = f"{tag}.{number}"
    cold = model not in {row["name"] for row in servers.ollama_ps()}
    before = len(lines(api_log))
    done = subprocess.run(
        ["node", str(DRIVER), base, str(out), cell["selection"], cell["way"], cell["order"], COMPARISON, tag],
        cwd=ROOT, env=servers._base(), check=False, capture_output=True,
    )  # fmt: skip
    file = out / f"{tag}.json"
    seen = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {"error": f"exit {done.returncode}"}
    return {"cold": cold, "ollama_ps": servers.ollama_ps(), **read(cell, seen, lines(api_log)[before:])}
