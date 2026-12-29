"""Write page/stored.js: the texts of the ten known changes, stored live runs step by step, both instructions and the results.

    python -m reason_review.stored <run> [<run> ...]      the runs come from runs/live.sqlite and are copied as they are
"""

import json
import sys

from langgraph.checkpoint.sqlite import SqliteSaver

from . import config, flow, run, server, view

TARGET = config.ROOT / "page/stored.js"


def steps(app, name: str) -> list[dict]:
    """Every saved state of a run in order, up to the halt: a stored run never carries a decision."""
    history = [s for s in app.get_state_history(flow.config_of(name)) if s.values.get("change")]
    seen = [view.view(s) for s in reversed(history)]
    return [state for state in seen if not state["decision"]]


def stored(app, name: str) -> dict:
    found = steps(app, name)
    if not found or not found[-1]["halt"]:
        raise SystemExit(f"STOP: {name} did not reach its halt")
    path = found[-1]["path"]
    start = server.events(name)
    began = start[0]["at"] if start else path[0]["at"] - found[-1]["calls"][0]["seconds"]
    return {
        "run": name,
        "change": found[-1]["change"],
        "recorded": began,
        "seconds": round(path[-1]["at"] - began, 1),
        "events": [e for e in server.events(name) if e["at"] <= path[-1]["at"]],
        "steps": found,
    }


def results() -> dict | None:
    file = config.EVIDENCE / "results.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else None


def main(names: list[str]) -> None:
    with SqliteSaver.from_conn_string(str(config.RUNS / run.DATABASE)) as saver:
        app = flow.build(None, saver)
        runs = [stored(app, name) for name in names]
    data = {
        "cases": {change_id: view.text_of(change_id) for change_id in view.SHOWN},
        "runs": runs,
        "instructions": {k: config.instruction(k) for k in ("hand", "gepa", "critic") if config.INSTRUCTIONS[k].is_file()},
        "results": results(),
    }
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    TARGET.write_text(f"window.STORED = {text};\n", encoding="utf-8")
    print(f"{TARGET.name}: {len(runs)} runs, {TARGET.stat().st_size // 1000} kB")


if __name__ == "__main__":
    main(sys.argv[1:])
