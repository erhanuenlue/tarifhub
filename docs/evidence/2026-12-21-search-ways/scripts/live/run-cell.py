"""One Playwright journey. A counted cell requires the pushed registration. No retry."""

import fcntl
import json
import os
import subprocess
import sys
from pathlib import Path

from prepare import HERE, ROOT, SCRATCH, save

sys.path.insert(0, str(HERE / "scripts"))
import audit
import metrics

LIVE = SCRATCH / "live"
DRIVER = Path(__file__).with_name("product-page.cjs")
MANIFEST = HERE / "manifest.json"


def lines(path):
    return (
        [json.loads(line) for line in path.read_bytes().splitlines()]
        if path.exists()
        else []
    )


def ledger(route):
    return lines(LIVE / route / "books" / f"analyst-{route}-agent-search-ledger.jsonl")


def committed():
    events = ledger("claude")
    amounts = {}
    for e in events:
        if e["event"] in ("reserve", "settle"):
            amounts[e["run"], e["step"]] = e.get("cost_usd", e.get("reserved_usd"))
    return round(sum(amounts.values()), 6)


def registration(manifest):
    if manifest["status"] != "registered":
        raise SystemExit("draft: no counted runs")
    ref = "origin/eval/search-ways"
    name = str(MANIFEST.relative_to(ROOT))
    if (
        subprocess.check_output(["git", "show", f"{ref}:{name}"])
        != MANIFEST.read_bytes()
    ):
        raise SystemExit("registration not pushed")
    commit = subprocess.check_output(
        ["git", "log", "-1", "--format=%H", ref, "--", name], text=True
    ).strip()
    changes = subprocess.check_output(
        ["git", "diff", "--name-only", commit + "^", commit], text=True
    ).splitlines()
    if changes != [name]:
        raise SystemExit("manifest not committed alone")
    return commit


def capture(r, data, times, events):
    r["state"] = data.get("state")
    r["elapsed_ms"] = data.get("elapsed_ms")
    posts = data.get("posts", [])
    if len(posts) != 2 or any(p["status"] != 200 or not p["body"] for p in posts):
        r["http_status"] = [p["status"] for p in posts]
        r["failure"] = data.get("error", "incomplete HTTP journey")
        return
    first, second = [p["body"] for p in posts]
    agent = r["way"] == "agent"
    r["answer"] = second["answer"] if agent else second
    r["agent"] = {k: v for k, v in second.items() if k != "answer"} if agent else None
    settle = [e for e in events if e["event"] == "settle"]
    r["usage"] = [e["usage"] for e in settle]
    step = "agent" if agent else "search"
    suffixes = ["", f"/{first['answer_id']}/{step}"]
    if (
        [p["path"] for p in posts]
        != ["/api/analyst/evidence-answers" + s for s in suffixes]
        or [t["path"] for t in times]
        != ["/api/v1/evidence-answers" + s for s in suffixes]
        or first["answer_id"] != r["answer"]["answer_id"]
        or first["revision"] != 1
    ):
        r["failure"] = "unmatched browser and server requests"
    r["server_ns"] = [t["ns"] for t in times]
    r["server_ms"] = round(sum(r["server_ns"]) / 1e6, 3)
    if agent:
        if any(e["run"] != second["run_id"] for e in settle):
            r["failure"] = "unmatched ledger"
        if second["technical"] or not second["cost_complete"] or not second["steps"]:
            r["failure"] = second["outcome"]
    elif events:
        r["stop"] = "model event during simple search"
    if data.get("error") or not r["state"] or r["state"]["revision"] != "2":
        r["failure"] = data.get("error", "missing final view")


def run(tag):
    manifest = audit.read(MANIFEST)
    dry = tag.startswith("dry-")
    planned = manifest["dry" if dry else "cells"]
    folder = HERE / ("dry" if dry else "answers")
    records = [audit.read(p) for p in sorted(folder.glob("*.json"))]
    if reason := audit.halt(records, committed()):
        raise SystemExit(reason)
    if len(records) >= len(planned) or tag != planned[len(records)]["id"]:
        raise SystemExit("not the next planned run")
    cell = planned[len(records)]
    route = cell["route"]
    r = {k: v for k, v in cell.items() if k != "id"}
    r.update(tag=tag, label="dry" if dry else manifest["guard"]["labels"][cell["way"]])
    if not dry:
        r["registration"] = registration(manifest)
        # After a restart the same route books must still include the paid dry run.
        previous = [audit.read(p) for p in (HERE / "dry").glob("*.json")] + records
        booked = {e["run"] for e in ledger("claude") if e["event"] == "settle"}
        if any(
            row["agent"]["run_id"] not in booked
            for row in previous
            if row["route"] == "claude" and row.get("agent") and row["agent"]["steps"]
        ):
            raise SystemExit("budget history missing")
    r["code_revision"] = manifest["code_revision"]
    out = LIVE / "out"
    out.mkdir(exist_ok=True)
    with (out / f"{tag}.started").open("x") as marker:
        marker.write(tag)
    timing = LIVE / route / "times.jsonl"
    offset, step = len(lines(timing)), len(ledger(route))
    base = "http://127.0.0.1:" + str(manifest["routes"][route]["console_port"])
    env = {
        k: os.environ[k]
        for k in ("HOME", "PATH", "TMPDIR", "LANG", "PLAYWRIGHT_BROWSERS_PATH")
        if k in os.environ
    }
    args = [
        "node",
        str(DRIVER),
        base,
        str(out),
        cell["selection"],
        cell["way"],
        manifest["comparison"],
        tag,
    ]
    result = subprocess.run(args, env=env, check=False)
    if result.returncode:
        r["failure"] = "browser driver"
    else:
        capture(
            r,
            audit.read(out / f"{tag}.json"),
            lines(timing)[offset:],
            ledger(route)[step:],
        )
    if r.get("answer") and r.get("state"):
        if reason := audit.provider(r, manifest):
            r["stop"] = reason
        if r["state"]["revision"] == "2":
            for prior in records:
                if (
                    prior["selection"] == r["selection"]
                    and not prior.get("failure")
                    and metrics.identity(prior) != metrics.identity(r)
                ):
                    r.update(stop="H1", differs_from=prior["tag"])
                    break
    save(folder / f"{tag}.json", r)
    if reason := audit.halt(records + [r], committed()):
        raise SystemExit(f"{tag}: STOP {reason}")
    if r.get("failure"):
        raise SystemExit(f"{tag}: {r['failure']}, saved without retry")
    audit.verify(r, manifest)
    measured = metrics.measure(r)
    print(
        tag,
        route,
        cell["selection"],
        cell["way"],
        r["label"],
        {
            k: measured[k]
            for k in (
                "initial",
                "fully_found",
                "sentences",
                "searches",
                "server_ms",
                "client_ms",
                "cost_usd",
            )
        },
        "committed USD",
        committed(),
        flush=True,
    )


if __name__ == "__main__":
    with (LIVE / "serial.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(sys.argv[1])
