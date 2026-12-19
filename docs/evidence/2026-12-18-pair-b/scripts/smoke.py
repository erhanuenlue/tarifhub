"""Exploratory smoke runs of part G: each question once through the running Analyst API, a technical
failure repeated once as a new run. Reads only the API's run records; prints no secret.

usage: python smoke.py --api URL --runs DIR --key COMPARISON --out FILE [--only N]
"""

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

QUESTIONS = [
    ["1012.00", "1745.00"],
    ["6203.56"],
    ["1653.00", "1744.00"],
    ["1474.10"],
    ["4707.10", "4707.20"],
]
NO_ANSWER = {"provider_error", "timeout"}


def post(api: str, body: dict) -> tuple[int, dict | None, float]:
    req = urllib.request.Request(
        api.rstrip("/") + "/api/v1/agent-runs",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
        method="POST",
    )
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=1800) as res:
            return res.status, json.loads(res.read()), time.time() - t
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read()), time.time() - t
        except Exception:  # noqa: BLE001 - an error body that is not JSON
            return exc.code, None, time.time() - t
    except Exception as exc:  # noqa: BLE001 - no answer at all, recorded as such
        return 0, {"error": type(exc).__name__}, time.time() - t


def technical(status: int, body: dict | None, record: dict | None) -> tuple[list[str], bool]:
    """Why a try is technical, and whether a model gave no answer (the only case repeated)."""
    why, silent = [], False
    if status != 200 or record is None:
        return [f"http {status}"], True
    if record.get("outcome") in NO_ANSWER:
        why.append("outcome " + record["outcome"])
        silent = True
    source = (record.get("verification") or {}).get("source_check") or {}
    judges = source.get("judges") or []
    for j in judges:
        if (j.get("failed") or 0) > 0 or j.get("error"):
            why.append(f"judge {j['name']} failed {j.get('failed')} error {j.get('error')}")
            silent = True
    names = [j["name"] for j in judges]
    for s in source.get("statements") or []:
        if s.get("outcome") in ("confirmed", "unconfirmed") and s.get("verdicts") is not None:
            missing = [n for n in names if n not in s["verdicts"]]
            if missing and s["verdicts"]:
                why.append(f"{s['where']}:{s['index']} no verdict of {missing}")
                silent = True
    second = record.get("second_check") or {}
    if (second.get("failed") or 0) > 0:
        why.append(f"second check failed {second['failed']}")
        silent = True
    if (second.get("unusable") or 0) > 0:
        why.append(f"second check unusable {second['unusable']}")
    for s in second.get("statements") or []:
        flags = {s.get("state"), s.get("cause"), s.get("why")} & {"judge_no_verdict", "call_failed"}
        if flags:
            why.append(f"second check {s['where']}:{s['index']} {sorted(flags)}")
            silent = True
    return why, silent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True)
    ap.add_argument("--runs", type=Path, required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", type=int, action="append")
    args = ap.parse_args()
    done = json.loads(args.out.read_text()) if args.out.exists() else []
    for n, codes in enumerate(QUESTIONS):
        if args.only and n not in args.only:
            continue
        tries = []
        for attempt in (1, 2):
            body = {"positions": codes, "from": "2026-01-01", "to": "2026-07-01", "comparison": args.key}
            status, answer, seconds = post(args.api, body)
            run_id = (answer or {}).get("run_id")
            file = args.runs / f"{run_id}.json" if run_id else None
            record = json.loads(file.read_text()) if file and file.exists() else None
            why, silent = technical(status, answer, record)
            tries.append({
                "attempt": attempt, "positions": codes, "status": status, "run_id": run_id,
                "outcome": (record or {}).get("outcome"), "seconds": round(seconds, 1),
                "technical": why, "repeat": bool(why) and silent and attempt == 1,
                "detail": (answer or {}).get("detail") if status != 200 else None,
            })
            print(json.dumps(tries[-1], ensure_ascii=False), flush=True)
            if not (why and silent):
                break
        done.append({"question": codes, "tries": tries})
        args.out.write_text(json.dumps(done, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
