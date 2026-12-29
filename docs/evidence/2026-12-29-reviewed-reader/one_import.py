"""One import of an edition through a running API: how long it took, step by step, with its model calls and its cost.

    python one_import.py <address of the API> <edition> <file>    starts the import, waits for its end, writes what it was

It asks a local address only and starts no API: give it one that runs on a fresh copy of the data, or the readings come
from the store and nothing is measured. It ends with 1 where the import did not succeed, and after two hours without an end.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

WAIT_S = 7200


def _open(address: str):
    if not address.startswith(("http://127.0.0.1:", "http://localhost:")):
        raise SystemExit("STOP: only an API on this machine")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(path: str, body: dict | None = None) -> dict | list:
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(address.rstrip("/") + path, data, {"content-type": "application/json"}, method="GET" if body is None else "POST")
        try:
            with opener.open(request, timeout=300) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as refused:
            raise SystemExit(f"STOP: {path} answers {refused.code}: {refused.read().decode()[:300]}") from None
        except urllib.error.URLError as why:
            raise SystemExit(f"STOP: no API at {address}: {why.reason}") from None

    return ask


def facts(job: dict, view: dict | None, seconds: float) -> dict:
    """What one ended import was, from its job and from the comparison that is stored now."""
    report, stored = job.get("report") or {}, (view or {}).get("comparison") or {}
    reading = (stored.get("summary") or {}).get("reading") or {}
    rows = reading.get("readings") or []
    return {
        "schema": "one-import/1",
        "edition": job.get("edition"),
        "status": job["status"],
        "seconds": round(seconds, 1),
        "steps": {s["step"]: {k: s.get(k) for k in ("status", "seconds", "counts")} for s in job["steps"]},
        "model_calls": report.get("model_calls"),
        "reader_cost_usd": report.get("reader_cost_usd"),
        "error": report.get("error"),
        "comparison_key": stored.get("comparison_key"),
        "from_this_import": stored.get("job_id") == job["job_id"],
        "reading_judged": (view or {}).get("reading_judged"),
        "reader": reading.get("reader"),
        "model": reading.get("model"),
        "readings": len(rows),
        "unread": [r["section"] for r in rows if r["status"] != "read"],
        "tokens_in": sum(r["prompt_tokens"] for r in rows),
        "tokens_out": sum(r["output_tokens"] for r in rows),
    }


def main(address: str, edition: str, target: Path) -> None:
    """Start, wait, write."""
    if target.exists():
        raise SystemExit(f"STOP: {target} is there already")
    ask, started = _open(address), time.monotonic()
    job_id = ask("/api/v1/imports", {"edition": edition})["job_id"]
    while True:
        time.sleep(1)
        job = next(j for j in ask("/api/v1/imports") if j["job_id"] == job_id)
        if job["status"] != "running":
            break
        if time.monotonic() - started > WAIT_S:
            raise SystemExit(f"STOP: the import {job_id} has not ended after {WAIT_S} s")
    seconds = time.monotonic() - started
    stored = [c["comparison_key"] for c in ask("/api/v1/comparisons") if c["to_edition"] == edition]  # the newest first
    found = facts(job, ask(f"/api/v1/comparisons/{stored[0]}") if stored else None, seconds)
    target.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in found.items() if k != "steps"}, ensure_ascii=False, indent=1))
    if job["status"] != "done":
        raise SystemExit(f"NOT DONE: the import ended as {job['status']}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
