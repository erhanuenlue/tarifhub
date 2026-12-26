"""The committed form of the recorded runs: figures and names alone, from the raw spans and the run's own record.

    python3 <this file> <private folder>      writes runs/<name>.json beside this folder for every run kept there

What may leave the private folder is a closed list (SPAN below and the fields named in this file). The question, the search words, the
model's answer, the passages and the judges' words are in none of them. Trace and record are joined by the run ID."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parents[1] / "runs"
SPAN = {  # attribute of a span: its name here
    "tarifhub.run_id": "run_id", "tarifhub.model": "model", "tarifhub.tokens.input": "tokens_input", "tarifhub.tokens.output": "tokens_output",
    "tarifhub.cost_usd": "cost_usd", "tarifhub.latency_s": "latency_s", "tarifhub.second_check_cost_usd": "second_check_cost_usd",
    "tarifhub.second_check_latency_s": "second_check_latency_s", "tarifhub.model_searches": "model_searches", "tarifhub.error": "error",
}
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}")  # an ID, a model or an error's class name: never a sentence
USAGE = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def ms(ns: int) -> int:
    """Whole milliseconds."""
    return round(ns / 1_000_000)


def tree(spans: list[dict], run_id: str) -> list[dict]:
    """The spans of the run's trace in the order they began, numbered, each with its parent's number."""
    root = [s for s in spans if s["parent"] is None and s["attributes"].get("tarifhub.run_id") == run_id]
    if len(root) != 1:
        raise SystemExit("stopped: not exactly one trace carries the run ID")
    own = sorted((s for s in spans if s["trace"] == root[0]["trace"]), key=lambda s: (s["start_ns"], s["parent"] is not None))
    number = {s["span"]: n for n, s in enumerate(own, start=1)}
    out = []
    for s in own:
        kept = {SPAN[k]: v for k, v in s["attributes"].items() if k in SPAN}
        if not all(isinstance(v, (int, float)) or WORD.fullmatch(v) for v in (*kept.values(), s["name"])):
            raise SystemExit("stopped: a span's field holds more than a name or a figure")
        out.append({"span": number[s["span"]], "parent": number[s["parent"]] if s["parent"] else None, "name": s["name"], "status": s["status"],
                    "start_ms": ms(s["start_ns"] - root[0]["start_ns"]), "duration_ms": ms(s["end_ns"] - s["start_ns"]), **kept})
    return out


def agent(page: dict) -> tuple[str, dict]:
    """The run ID and the figures of «Agent» on the product page, from the response the page got."""
    facts = next(p["body"] for p in page["posts"] if p["path"].endswith("/agent"))
    calls = [{**{k: s[k] for k in USAGE}, "cost_usd": s["cost_usd"], "stop_reason": s["stop"]} for s in facts["steps"]]
    return facts["run_id"], {
        "outcome": facts["outcome"], "route": facts["route"], "model": facts["model"], "elapsed_ms": {"api": facts["elapsed_ms"], "browser": page["elapsed_ms"]},
        "calls": calls, "model_searches": facts["model_searches"], "model_cost_usd": facts["cost_usd"], "checks": None,
    }


def comparison(page: dict, private: Path) -> tuple[str, dict]:
    """The run ID and the figures of the comparison page, from the run record the API wrote."""
    record = json.loads((private / page["route"] / "runs" / f"{page['run_id']}.json").read_text(encoding="utf-8"))
    source, second = record["verification"]["source_check"], record["second_check"]
    shown = record["shown"]["verification"]
    asked = [s for s in second["statements"] if s["state"] != "not_asked"]
    calls = [{**{k: c["usage"].get(k) for k in USAGE}, "cost_usd": c["cost_usd"], "stop_reason": c["stop_reason"]} for c in record["calls"]]
    checks = {
        "source_check": {"status": source["status"], "latency_s": source.get("latency_s"), "cost_usd": source.get("cost_usd"),
                         "judges": [{k: j[k] for k in ("model", "calls", "failed", "latency_s", "cost_usd")} for j in source["judges"]]},
        "second_check": {**{k: second.get(k) for k in ("mode", "status", "model", "asked", "withheld", "unusable", "failed", "latency_s", "cost_usd")},
                         "answered": sum(s["state"] == "answered" for s in asked),
                         "attempts": [{**{f"{k}_tokens": a["tokens"].get(k) for k in ("input", "output")}, **{k: a[k] for k in ("cost_usd", "latency_s", "error")}}
                                      for s in asked for a in s["attempts"]]},
    }
    return record["run_id"], {
        "outcome": record["outcome"], "route": record["provider"]["route"], "model": record["provider"]["model"],
        "elapsed_ms": {"api": record["elapsed_ms"], "browser": page["elapsed_ms"]}, "calls": calls, "model_searches": record["evidence"]["searches"]["model"],
        "model_cost_usd": record["cost_usd"], "statements": {"written": shown["statements"], "shown": shown["released"]}, "checks": checks,
    }


def main(private: Path) -> None:
    spans = [json.loads(line) for line in (private / "spans.jsonl").read_text(encoding="utf-8").splitlines()]
    RUNS.mkdir(exist_ok=True)
    for kept in sorted(private.glob("*.about.json")):
        about = json.loads(kept.read_text(encoding="utf-8"))
        page = json.loads((private / "pages" / f"{about['name']}.json").read_text(encoding="utf-8"))
        run_id, figures = agent(page) if about["way"] == "agent" else comparison(page, private)
        traced = tree(spans, run_id)
        generated = [(s["tokens_input"], s["tokens_output"]) for s in traced if s["name"] == "llm.generate"]
        if generated != [(c["input_tokens"], c["output_tokens"]) for c in figures["calls"]]:
            raise SystemExit("stopped: the trace and the record name other calls")
        body = {k: about[k] for k in ("name", "way", "asked_at", "loaded_before", "loaded_after")} | {"run_id": run_id, **figures, "trace": traced}
        (RUNS / f"{about['name']}.json").write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(about["name"], len(traced), "spans")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
