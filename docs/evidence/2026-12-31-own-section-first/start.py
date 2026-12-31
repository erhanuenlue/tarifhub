"""What the language model is given at the start, before and with the rule, for every changed position. Asks no model.

    scripts/analyst python docs/evidence/2026-12-31-own-section-first/start.py <copy of the comparison's store> <out.json>

The API's own code runs up to the moment it would ask the model and stops there: the question with the checked facts and
the passages, in their order, are then the whole of what differs from one question to the next. ``before`` runs the same
code with the rule switched off, which is the code of main. The search model (e5) runs from the local cache; every
network connection is refused and no key is read. For each position it also counts how many of the sentences the author
approved as a reason (or, where he approved none, as the description) stand whole in those passages.
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import sqlite3
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
FROM, TO = "2026-01-01", "2026-07-01"
PAIRS = (("4700.00", "1368.00"), ("1368.00", "4700.00"), ("1012.00", "1745.00"))


class Reached(BaseException):
    """The task is complete: the count stops here, before any model is asked."""


def _refused(*_args, **_kwargs):
    raise RuntimeError("no connection is needed here, and none is allowed")


def _api(store: Path, scratch: Path):
    """The Analyst API on this store, without keys, without a network and without a model."""
    for name in list(os.environ):
        if name.startswith(("TARIFHUB_", "ANTHROPIC_", "OPENAI_", "TYPESAFE_", "GEMINI_", "OTEL_")) or "API_KEY" in name:
            del os.environ[name]
    os.environ.update(
        TARIFHUB_DB_URL=f"sqlite:///{scratch}/none.db",
        TARIFHUB_ANALYST_STORE_URL=f"sqlite:///{store}",
        TARIFHUB_ANALYST_RUNS=str(scratch / "runs"),
        TARIFHUB_ANALYST_CACHE=str(scratch / "cache"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
    )
    sys.path[:0] = [str(REPO / "tools/commentary_rag"), str(REPO / "services/ingestion/src")]
    os.chdir(REPO)
    socket.create_connection = socket.getaddrinfo = socket.socket.connect = _refused
    import analyst_api  # noqa: PLC0415 - reads its settings when it is imported

    analyst_api._configured = lambda heard=None, left=None: ((None, None, None, None), (None, None), None, None)
    return analyst_api


def tasks(api, codes: tuple[str, ...]) -> dict[str, dict]:
    """The task of one question ``before`` and ``with_rule``: its text and its passages in order."""
    seed, made = api.product_evidence.seed, api.evidence_agent.AgentTask
    out = {}

    def stop(**task):
        out[arm] = {"question": task["question"], "passages": [dict(p) for p in task["passages"]]}
        raise Reached

    body = api.AgentRunRequest.model_validate({"positions": list(codes), "from": FROM, "to": TO, "comparison": COMPARISON})
    api.evidence_agent.AgentTask = stop
    try:
        for arm in ("before", "with_rule"):
            api.product_evidence.seed = seed if arm == "with_rule" else (
                lambda *a, **k: seed(*a, **{**k, "own_first": False})
            )
            try:
                api._agent_run(body, "start-count", api.run_progress.SILENT)
            except Reached:
                continue
            raise SystemExit(f"STOP: {codes} did not reach the model")
    finally:
        api.product_evidence.seed, api.evidence_agent.AgentTask = seed, made
    return out


def approved(api, codes: tuple[str, ...]) -> tuple[str, dict[str, list[str]]]:
    """The approved sentences that say why, or what: their words, by the row of the approval sheet."""
    inputs = api._evidence_inputs(COMPARISON, list(codes))
    texts = {pid: r["text"] for pid, r in inputs["records"].items()}
    answer = api._evidence_built(
        "start-count", 1, COMPARISON, list(codes), inputs, api.evidence_answer.SearchInfo(state="nicht ermittelt")
    ).model_dump(mode="json", by_alias=True)
    found: dict[str, dict[str, list[str]]] = {"grund": {}, "beschreibung": {}}
    for block in [*answer["positions"], *([answer["pair"]] if answer["pair"] else [])]:
        for element in block["elements"]:
            if element["kind"] == "commentary" and element["role"] in found:
                words = [texts[s["passage_id"]][s["start"] : s["end"]] for s in element["segments"]]
                for segment, text in zip(element["segments"], words, strict=True):
                    if hashlib.sha256(text.encode()).hexdigest() != segment["sha256"]:
                        raise SystemExit(f"STOP: the words of {element['approval']} are not those approved")
                found[element["role"]][element["approval"].rsplit(":", 1)[-1]] = words
    role = "grund" if found["grund"] else "beschreibung"
    return role, found[role]


def whole(api, sentences: dict[str, list[str]], passages: list[dict]) -> list[str]:
    """The approved sentences that stand whole in these passages."""
    clean = sys.modules["corpus"].normalize
    texts = [clean(p["text"]) for p in passages]
    return sorted(row for row, parts in sentences.items() if all(any(clean(t) in text for text in texts) for t in parts))


def main() -> None:
    store, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    with sqlite3.connect(store.as_uri() + "?mode=ro", uri=True) as rows_of:
        codes = [c for (c,) in rows_of.execute("SELECT code FROM position_brief WHERE comparison_key = ? ORDER BY code", (COMPARISON,))]
    if not codes:
        raise SystemExit(f"STOP: {store} does not hold the comparison {COMPARISON[:12]}")
    with tempfile.TemporaryDirectory() as scratch:
        api = _api(store, Path(scratch))
        rows = {}
        for asked in [*((c,) for c in codes), *PAIRS]:
            role, sentences = approved(api, asked)
            made = tasks(api, asked)
            digest = {arm: hashlib.sha256(json.dumps(t, ensure_ascii=False, sort_keys=True).encode()).hexdigest() for arm, t in made.items()}
            rows["+".join(asked)] = {
                "role": role if sentences else None,
                "approved": sorted(sentences),
                "same_task": digest["before"] == digest["with_rule"],
                **{arm: {
                    "task_sha256": digest[arm],
                    "passages": [p["passage_id"] for p in t["passages"]],
                    "whole": whole(api, sentences, t["passages"]),
                } for arm, t in made.items()},
            }
    single = {k: r for k, r in rows.items() if "+" not in k}
    count = lambda role, arm: sum(len(r[arm]["whole"]) for r in single.values() if r["role"] == role)  # noqa: E731
    total = {role: sum(len(r["approved"]) for r in single.values() if r["role"] == role) for role in ("grund", "beschreibung")}
    summary = {
        "positions": len(single),
        "tasks_changed": sorted(k for k, r in rows.items() if not r["same_task"]),
        "reasons": {"approved": total["grund"], "before": count("grund", "before"), "with_rule": count("grund", "with_rule")},
        "descriptions": {"approved": total["beschreibung"], "before": count("beschreibung", "before"), "with_rule": count("beschreibung", "with_rule")},
        "fewer_with_rule": sorted(k for k, r in rows.items() if not set(r["before"]["whole"]) <= set(r["with_rule"]["whole"])),
    }
    out.write_text(json.dumps({"comparison": COMPARISON, "summary": summary, "questions": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for name in summary["tasks_changed"]:
        r = rows[name]
        for arm in ("before", "with_rule"):
            print(f"{name} {arm}: {len(r[arm]['whole'])} of {len(r['approved'])}: {', '.join(p.removeprefix(TO + '/') for p in r[arm]['passages'])}")


if __name__ == "__main__":
    main()
