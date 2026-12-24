"""One counted run after the other, each written at once to a file of its own, so that a harness started
again goes on with the open ones and asks none twice.

A technical failure is repeated once, after a minute, and both tries are kept. One of them is a run in which
a judge of V0 failed, also with a valid answer: V0 never asks twice, and one failed call withholds the
statements like a verdict (``judge_failed``, with the reading of ``technical`` in the pair B ticket's
``smoke.py``). After a failed judge one minimal request to luna reads the HTTP status and ``error.code``: a
code of ``STOPS`` ends every paid call at once (``Halt``), and the try it ended does not count.
"""

from __future__ import annotations

import importlib.util
import json
import os
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx

from design import COMPARISON, DATES, EVIDENCE, RETRY_AFTER_S

# OpenAI's codes that no wait within this run ends (guides/error-codes and guides/rate-limits, read on
# 24 December 2026). ``rate_limit_exceeded``, ``slow_down`` and 5xx are not among them.
STOPS = frozenset({
    "credit_balance_exhausted", "billing_not_active", "insufficient_quota",
    "api_key_spend_limit_exceeded", "project_spend_limit_exceeded",
    "organization_spend_limit_exceeded", "organization_usage_limit_exceeded",
})  # fmt: skip
# outcomes of the comparison path that say nothing about the answer; an abstention, an invalid answer, a
# cut-off answer and the run's own deadline are results
NO_RUN = frozenset({"provider_error", "timeout", "refused", "persistence_error", "spending_stop"})
NO_READING = frozenset({"call_failed", "timeout", "no_answer", "unreadable", "model_mismatch", "no_key"})
PROBE = {
    "model": "gpt-6-luna",
    "input": "Ja.",
    "questions": [{"type": "predicate", "name": "q1", "instructions": "Is this one word?"}],
}


def _smoke():
    file = EVIDENCE / "2026-12-18-pair-b/scripts/smoke.py"
    spec = importlib.util.spec_from_file_location("pair_b_smoke", file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Halt(Exception):
    """The provider refuses every paid call; ``args[0]`` is its code."""


# --- what a try was ----------------------------------------------------------------------------------


def judge_failed(record: Mapping | None) -> list[str]:
    """Where a judge of V0 brought no verdict: a failed call, as ``smoke.technical`` recognises it, or a
    statement the reply left without a readable one."""
    if record is None:
        return []
    why = [w for w in _smoke().technical(200, {}, record)[0] if w.startswith("judge ") or "no verdict" in w]
    source = (record.get("verification") or {}).get("source_check") or {}
    for s in source.get("statements") or []:
        for name, verdict in s["verdicts"].items():
            if verdict["relation"] is None and verdict["reason"] in NO_READING:
                why.append(f"{s['where']}:{s['index']} {name} {verdict['reason']}")
    return list(dict.fromkeys(why))


def read(status: int, record: Mapping | None) -> dict:
    """What a try is: technical or a result, and whether a judge failed in it."""
    judges = judge_failed(record)
    why = [] if status == 200 and record is not None else [f"http {status}"]
    if record is not None and record["outcome"] in NO_RUN:
        why.append(f"outcome {record['outcome']}")
    return {"technical": bool(why or judges), "why": [*why, *judges], "judge_failed": bool(judges)}


# --- the files ---------------------------------------------------------------------------------------


def tries(folder: Path, cell: Mapping) -> list[dict]:
    """The tries of a run, in their order."""
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob(f"{cell['id']}.try?.json"))]


def counted(made: Sequence[Mapping]) -> list[Mapping]:
    """The tries that count: not one the provider's stop ended."""
    return [t for t in made if not t["halt"]]


def is_open(made: Sequence[Mapping]) -> bool:
    """Whether a run still has to be asked: no try that counts yet, or one that failed technically."""
    done = counted(made)
    return not done or (len(done) == 1 and done[0]["technical"])


def _write(file: Path, value: object) -> None:
    half = file.with_suffix(".part")
    half.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(half, file)


# --- the loop ------------------------------------------------------------------------------------------


def go(  # noqa: PLR0913 - what to ask, whom, where to keep it and the clock, by keyword
    cells: Sequence[Mapping],
    ask: Callable[[Mapping], dict],
    *,
    folder: Path,
    probe: Callable[[], dict],
    sleep: Callable[[float], object] = time.sleep,
    now: Callable[[], float] = time.time,
    say: Callable[[str], object] = lambda line: print(line, flush=True),
) -> int:
    """Ask every open run of ``cells`` and keep each try; the number of tries made. ``ask`` returns the
    try's facts with ``read``'s fields in them."""
    folder.mkdir(parents=True, exist_ok=True)
    asked = 0
    for cell in cells:
        while is_open(made := tries(folder, cell)):
            earlier = counted(made)
            if earlier:  # the repetition, a minute after the failure
                sleep(max(0.0, earlier[-1]["ended"] + RETRY_AFTER_S - now()))
            name = f"{cell['id']}.try{len(made) + 1}"
            (folder / f"{name}.started").write_text(datetime.now(UTC).isoformat() + "\n", encoding="utf-8")
            found = {"cell": dict(cell), "try": len(made) + 1, "asked_at": datetime.now(UTC).isoformat(timespec="seconds")}
            found |= ask(cell)
            found |= {"ended": now(), "probe": None, "halt": None}
            if found["judge_failed"]:
                found["probe"] = probe()
                found["halt"] = found["probe"]["code"] if found["probe"]["code"] in STOPS else None
            _write(folder / f"{name}.json", found)
            asked += 1
            say(f"{name} kept{', to be repeated' if is_open(tries(folder, cell)) else ''}")
            if found["halt"]:
                raise Halt(found["halt"])
    return asked


def probe(key: str | None, client: httpx.Client) -> dict:
    """One minimal request to luna after a failed judge: the HTTP status and the provider's code, no word of
    its message."""
    url = "https://api.openai.com/v1/decisions"
    try:
        answer = client.post(url, json=PROBE, headers={"Authorization": f"Bearer {key}"}, timeout=10)
    except httpx.HTTPError as failed:
        return {"status": None, "code": type(failed).__name__}
    try:
        error = answer.json().get("error")
    except (ValueError, AttributeError):
        error = None
    return {"status": answer.status_code, "code": error.get("code") if isinstance(error, dict) else None}


# --- the comparison path ----------------------------------------------------------------------------------


def request(cell: Mapping) -> dict:
    """The body the comparison page posts (``AgentPanel.tsx``) for a selection of a stored comparison."""
    return {"positions": cell["question"], "from": DATES[0], "to": DATES[1], "brief_run_id": None, "comparison": COMPARISON}


def asked(  # noqa: PLR0913 - one run and where its traces lie
    cell: Mapping, *, base: str, runs: Path, model: str, post: Callable, ps: Callable
) -> dict:
    """One run of the comparison path as the API kept it, with what Ollama reported of its own time."""
    cold = model not in {row["name"] for row in ps()}
    started = time.monotonic()
    status, body = post(f"{base}/api/v1/agent-runs", request(cell))
    seconds = round(time.monotonic() - started, 1)
    after = ps()
    run_id = (body or {}).get("run_id")
    file = runs / f"{run_id}.json" if run_id else None
    record = json.loads(file.read_text(encoding="utf-8")) if file and file.exists() else None
    spent = []
    if run_id:
        for answer in sorted((runs / "agent" / run_id / "responses").glob("*.json")):
            said = json.loads(answer.read_text(encoding="utf-8"))
            spent.append({k: said.get(k) for k in ("local_timing", "local_passes")})
    return {
        "status": status, "refusal": None if status == 200 else (body or {}).get("title"),
        "cold": cold, "seconds": seconds, "ollama_ps": after, "ollama": spent, "run_id": run_id, "record": record,
        **read(status, record),
    }  # fmt: skip
