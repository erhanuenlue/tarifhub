"""The raw records of the scratch folder as the files that are committed after Erhan's verdicts: without the
passages' texts, with what every number needs. Bundled, so that no file name says how a run went."""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from design import ARMS, FOLDER, ROOT, SCRATCH, SELECTIONS, r1, r2, r3

sys.path.insert(0, str(ROOT / "tools/commentary_rag"))

import runs as harness
import second_check_runs

NOT_CODE = {"not_confirmed", "number_guard", "source_contradicts", "gap_stated_by_source", None}


def _model(spent: Sequence[Mapping]) -> dict:
    """What Ollama reported of its own time over a run's calls, in seconds and tokens."""
    timed = [t for call in spent for t in call["local_timing"] or []]
    passes = [p for call in spent for p in call["local_passes"] or []]

    def total(key: str, kind: str | None = None) -> float:
        return sum(t.get(key) or 0 for t in timed if kind in (None, t["request"]))

    return {
        "seconds": round(total("total_duration") / 1e9, 1),
        "count_seconds": round(total("total_duration", "count") / 1e9, 1),
        "load_seconds": round(total("load_duration") / 1e9, 1),
        "output_tokens": int(total("eval_count", "generate")),
        "shapes": [p["shape"] for p in passes],
        "thinking_chars": sum(t.get("thinking_chars") or 0 for t in timed),
    }


def answered(tried: Mapping) -> dict:
    """One try of the comparison path."""
    kept = {k: tried[k] for k in ("try", "asked_at", "status", "refusal", "cold", "seconds", "ollama_ps", "technical", "why",
                                  "judge_failed", "probe", "halt", "run_id")}  # fmt: skip
    record = tried["record"]
    if record is None:
        return {**kept, "record": None}
    check = record["verification"]
    return {
        **kept,
        "record": {
            **second_check_runs.exported(record),
            "provider": record["provider"],
            "status": record["status"],
            "elapsed_s": round(record["elapsed_ms"] / 1000, 1),
            "output_tokens": sum((c["usage"] or {}).get("output_tokens") or 0 for c in record["calls"]),
            "searches": len(record["searches"]),
            "check": {
                "status": check["status"],
                "withheld_by_code": [
                    {k: w[k] for k in ("where", "index", "kind")} for w in check["withheld"] if w["kind"] not in NOT_CODE
                ],
            },
            "source_check": {
                k: check["source_check"].get(k) for k in ("status", "reason", "latency_s", "cost_usd")
            } | {"judges": check["source_check"].get("judges") or []},
            "model": _model(tried["ollama"]),
        },
    }


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def journeys(made: Sequence[tuple[Mapping, Sequence[Mapping]]]) -> dict:
    """The journeys of the page with each answer body once: a run names its body without answer ID and
    creation time by its digest. The cards of the view are kept once per wording too."""
    bodies, views, rows = {}, {}, []
    for cell, tried in made:
        for t in tried:
            answer, state = t["answer"], t["state"]
            body = None if answer is None else {k: v for k, v in answer.items() if k not in ("answer_id", "created_at")}
            view = None if not state else state["units"]
            for held, value in ((bodies, body), (views, view)):
                if value is not None:
                    held[_digest(value)] = value
            rows.append({
                **cell, "try": t["try"], "asked_at": t["asked_at"], "technical": t["technical"], "why": t["why"], "cold": t["cold"],
                "ollama_ps": t["ollama_ps"], "elapsed_ms": t["elapsed_ms"], "server_ms": t["server_ms"],
                "body": body and _digest(body), "view": view and _digest(view),
                "state": state and {k: v for k, v in state.items() if k not in ("units", "text")},
                "agent": t["agent"], "ordered": t["ordered"], "ollama_sent": t["ollama_sent"],
            })  # fmt: skip
    return {"bodies": bodies, "views": views, "runs": rows}


def build(raw: Path = SCRATCH / "results") -> dict[str, object]:
    """File name to content of everything but the sheet and its key."""

    def of(cells: Sequence[Mapping]) -> list[tuple[Mapping, list[dict]]]:
        return [(c, harness.tries(raw, c)) for c in cells]

    label = "LIVE: run records of the product API, without the passages' texts"
    out: dict[str, object] = {}
    for name, stage in (("runs-comparison.json", r1), ("runs-rule.json", r2)):
        made = [{**c, "tries": [answered(t) for t in tried]} for arm in ARMS for c, tried in of(stage(arm))]
        out[name] = {"_label": label, "runs": made}
    out["runs-page.json"] = {"_label": "LIVE: journeys through the console"} | journeys(
        [pair for arm in ARMS for pair in of(r3(arm))])  # fmt: skip
    out["answers-of-main.json"] = json.loads((raw / "answers-of-main.json").read_text(encoding="utf-8"))
    out["fresh-import.json"] = json.loads((raw / "fresh-import.json").read_text(encoding="utf-8"))
    out["memory.json"] = {"samples": [json.loads(x) for x in (raw / "memory.jsonl").read_text(encoding="utf-8").splitlines()]}
    if set(out["answers-of-main.json"]["answers"]) != set(SELECTIONS):
        raise SystemExit("the answers of main are not complete")
    return out


def write(name: str, value: object, folder: Path | None = None) -> Path:
    """One file, as it is hashed and later committed: in the evidence folder, or in ``folder``."""
    file = (folder or FOLDER) / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return file


def last(tried: Sequence[Mapping]) -> Mapping:
    """The try that counts as the run: the last one the provider's stop did not end."""
    return harness.counted(tried)[-1]
