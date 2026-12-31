"""The runs of part B: 4700.00 alone, both arms in turn, through two running Analyst APIs of one route.

    scripts/analyst python docs/evidence/2026-12-31-own-section-first/live.py <claude|local> \\
        --before URL RUNS --with-rule URL RUNS --key COMPARISON --out runs-<route>.json [--seconds 540]

URL is the address of an API, RUNS the folder it writes its run records to. Every run is written to --out before the next
one starts. Started again, the program goes on after the last run and asks nothing twice. With --seconds it begins no new
round once that time is over, so that the lock of the Mac is not held for too long. It reads the run records of the two
APIs, prints no text of an answer and knows no key. The rule of repetition is in rule.md.
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from http.client import HTTPException
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROUNDS = {"claude": 10, "local": 5}
ARMS = ("before", "with_rule")
MODELS = {"claude": "claude-opus-5-5", "local": "qwen3.5:9b-q4_K_M"}
JUDGES = {"luna": "openai/gpt-6-luna", "astra": "openai/gpt-6.3-astra"}
LOCAL = {"think": False, "temperature": 0, "seed": 0, "num_ctx": 16384, "max_output": 8192, "schema_hint": "schema"}
BROKEN = ("provider_error", "persistence_error")  # what the rule calls a technical reason
ATTEMPTS, IN_A_ROW, PAUSE_S = 5, 3, 30  # of one run; broken ones before the program stops; before a repetition
ASKED = {"positions": ["4700.00"], "from": "2026-01-01", "to": "2026-07-01"}
_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # both APIs run on this machine


def post(url: str, body: dict) -> tuple[int, dict]:
    """The status and the answer of one question; 0 when the interface took it and gave none."""
    request = urllib.request.Request(
        url.rstrip("/") + "/api/v1/agent-runs", data=json.dumps(body).encode(), headers={"content-type": "application/json"}
    )
    try:
        with _direct.open(request, timeout=1800) as answer:
            return answer.status, json.loads(answer.read())
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read())
        except ValueError:
            return error.code, {}
    except urllib.error.URLError as error:
        if isinstance(error.reason, ConnectionRefusedError):  # no question was asked: nothing to count
            raise SystemExit(f"STOP: no interface runs at {url}") from None
        return 0, {"detail": type(error.reason).__name__}
    except (OSError, ValueError, HTTPException) as error:
        return 0, {"detail": type(error).__name__}


def technical(status: int, record: dict | None) -> list[str]:
    """Why a run broke for a technical reason; empty for every other run, also for one without an answer."""
    if status != 200 or record is None:
        return [f"http {status}"]
    why = [f"outcome {record['outcome']}"] if record["outcome"] in BROKEN else []
    source = (record.get("verification") or {}).get("source_check") or {}
    why += [f"check {j['name']} failed" for j in source.get("judges") or [] if (j.get("failed") or 0) > 0 or j.get("error")]
    if ((record.get("second_check") or {}).get("failed") or 0) > 0:
        why.append("second check failed")
    return why


def shown_claims(record: dict) -> list[dict]:
    """Keep the amendment pages and the service's source notes beside each released statement."""
    notes = {p["index"]: [line["text"] for line in p["lines"]] for p in record.get("position_links") or []}
    claims = []
    for c in ((record.get("shown") or {}).get("answer") or {}).get("claims") or []:
        claim = {"text": c["text"], "citations": c["citations"]}
        if c.get("anchors"):
            claim["anchors"] = [{k: a[k] for k in ("claim", "edition", "page", "document_sha256")} for a in c["anchors"]]
        if c.get("index") in notes:
            claim["notes"] = notes[c["index"]]
        claims.append(claim)
    return claims


def extract(record: dict) -> dict:
    """What stays of a run record: everything the count, the sheet and a reader of the page need, in the record's words."""
    gate = {s["index"]: s for s in record["gate"]["statements"] if s["where"] == "claims"} if record.get("gate") else {}
    written = (record.get("answer") or {}).get("claims") or []
    source = (record.get("verification") or {}).get("source_check") or {}
    second = record.get("second_check") or {}
    third = record.get("position_check") or {}
    judges = [{k: j.get(k) for k in ("name", "model", "calls", "failed", "cost_usd")} for j in source.get("judges") or []]
    calls = record.get("calls") or []
    return {
        "run_id": record["run_id"],
        "created_at": record["created_at"],
        "outcome": record["outcome"],
        "detail": record.get("detail"),
        "provider": {k: record["provider"][k] for k in ("route", "model", *LOCAL) if k in record["provider"]},
        "returned_models": sorted({c.get("returned_model") for c in (record.get("record") or {}).get("calls") or [] if c.get("returned_model")}),
        "attempts": [{k: a.get(k) for k in ("effort", "outcome", "detail")} for a in record.get("attempts") or []],
        "started": [p["passage_id"] for p in record["passages"] if p["how"] != "search"],
        "found": [p["passage_id"] for p in record["passages"] if p["how"] == "search"],
        "searches": [(s.get("arguments") or {}).get("query") for s in record.get("searches") or []],
        "written": [
            {"text": c["text"], "citations": c["citations"], "shown": bool(gate.get(n, {}).get("released")), "cause": gate.get(n, {}).get("cause")}
            for n, c in enumerate(written)
        ],
        "shown": shown_claims(record),
        "source_check": {k: source.get(k) for k in ("status", "reason")},
        "judges": judges,
        "second_check": {k: second.get(k) for k in ("mode", "variant", "model", "asked", "withheld", "failed", "unusable", "cost_usd")},
        "position_check": {k: third.get(k) for k in ("mode", "model", "status", "cost_usd")},
        "tokens": {k: sum((c.get("usage") or {}).get(k) or 0 for c in calls) for k in ("input_tokens", "output_tokens")},
        "cost_usd": round(sum(r.get("cost_usd") or 0 for r in (record, source, second, third)), 6),
        "seconds": round((record.get("elapsed_ms") or 0) / 1000, 1),
    }


def expected_starts() -> dict[str, list[str]]:
    """The passages part A found for 4700.00, per arm: they tell the two APIs apart."""
    start = json.loads((HERE / "start.json").read_text(encoding="utf-8"))["questions"]["4700.00"]
    return {arm: start[arm]["passages"] for arm in ARMS}


def request_once(url: str, key: str, pending: Path) -> tuple[int, dict]:
    """Bridge interruptions between the POST, the API's atomic record and our own atomic save.

    Each API writes to an exclusive directory. A new file there after an interruption belongs to
    this request. With no unique file and no saved reply, stop rather than send another request.
    """
    runs = pending.parent
    runs.mkdir(parents=True, exist_ok=True)
    if pending.exists():
        old = json.loads(pending.read_text(encoding="utf-8"))
        if "status" in old:
            return old["status"], old["answer"]
        fresh = {p.stem for p in runs.glob("*.json")} - set(old["before"])
        if len(fresh) != 1:
            raise SystemExit(f"STOP: interrupted request at {url}, no unique new record. Check the API before resuming")
        return 200, {"run_id": fresh.pop()}
    before = {p.stem for p in runs.glob("*.json")}
    save(pending, {"before": sorted(before)})
    try:
        status, answer = post(url, {**ASKED, "comparison": key})
    except SystemExit:  # connection refused before a request
        pending.unlink()
        raise
    reply = {k: answer.get(k) for k in ("run_id", "detail", "title")}
    if status != 200 and not reply["run_id"]:
        fresh = {p.stem for p in runs.glob("*.json")} - before
        if len(fresh) == 1:
            reply["run_id"] = fresh.pop()
    save(pending, {"status": status, "answer": reply})
    return status, reply


def one(url: str, pending: Path, key: str) -> dict:
    """One question to one arm, as it is kept."""
    status, answer = request_once(url, key, pending)
    file = pending.parent / f"{answer.get('run_id')}.json"
    if status == 200 and not file.is_file():
        raise SystemExit(f"STOP: the API replied but its record {file} is missing")
    record = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else None
    kept = {"status": status, "technical": technical(status, record)}
    if 400 <= status < 500 or status == 503 or (record and record["outcome"] == "refused" and not record.get("calls")):
        pending.unlink()
        raise SystemExit(f"STOP: {url} asks no model as it is set up: {answer.get('detail') or answer.get('title') or status}")
    if record is None:
        return {**kept, "error": answer.get("detail") or answer.get("title")}
    kept |= extract(record)
    if status != 200:
        kept["undelivered"], kept["shown"] = kept["shown"], []
        kept["error"] = answer.get("detail") or answer.get("title")
    return kept


def matches_provider(provider: dict, route: str) -> bool:
    expected = {"route": route, "model": MODELS[route]}
    if route == "local":
        expected.update(LOCAL)
    return all(provider.get(k) == v for k, v in expected.items())


def mismatch(kept: dict, route: str, starts: dict[str, list[str]]) -> str | None:
    """A setup error belongs in the record, outside the two arms. Stop for a repair."""
    if "provider" not in kept:
        return None  # no reply
    if not matches_provider(kept["provider"], route):
        return f"answers with {kept['provider']}, not with {MODELS[route]} and its settings"
    if kept["started"] != starts[kept["arm"]]:
        return f"is not the arm «{kept['arm']}»: its start is not the one of part A"
    # «not_checked» is no reason to stop: without an answer, or with every statement withheld by code, no judge is asked
    status_check = kept["source_check"]["status"]
    judges = {j["name"]: j["model"] for j in kept["judges"]}
    second = kept["second_check"]
    if status_check == "off":
        return "runs without the checking models"
    if kept["position_check"]["mode"] != "baseline":
        return "differs from the product's checking models (position check)"
    if (status_check != "not_checked" and judges != JUDGES) or (
        second["mode"], second["variant"], second["model"]
    ) != ("enforced", "V1b", "gpt-6.3-astra"):
        return "does not use the product's checking models"
    return None


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("route", choices=ROUNDS)
    ap.add_argument("--before", nargs=2, metavar=("URL", "RUNS"), required=True)
    ap.add_argument("--with-rule", nargs=2, metavar=("URL", "RUNS"), required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seconds", type=float, default=float("inf"))
    args = ap.parse_args(argv)
    began, starts = time.monotonic(), expected_starts()
    where = {"before": args.before, "with_rule": args.with_rule}
    kept = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {"route": args.route, "runs": []}
    if kept["route"] != args.route:
        raise SystemExit(f"STOP: {args.out} holds the route {kept['route']}")
    # A PAUSE releases the lock but does not clear a streak. Every third failure already stopped us.
    in_a_row = 0
    for previous in reversed(kept["runs"]):
        if not previous["technical"]:
            break
        in_a_row = (in_a_row + 1) % IN_A_ROW
    for number in range(1, ROUNDS[args.route] + 1):
        order = ARMS if number % 2 else ARMS[::-1]
        missing = [arm for arm in order if not finished(kept["runs"], number, arm)]
        if missing and time.monotonic() - began > args.seconds:
            print(f"PAUSE before round {number}: start the same command again")
            return
        for arm in missing:
            while not finished(kept["runs"], number, arm):
                attempt = 1 + sum((r["round"], r["arm"]) == (number, arm) for r in kept["runs"])
                if attempt > 1:
                    time.sleep(PAUSE_S)
                url, runs = where[arm]
                rejected = len(kept.get("setup_errors", []))
                pending = Path(runs) / f".{args.route}-{number}-{arm}-{attempt}-{rejected}.pending"
                run = {"round": number, "arm": arm, "attempt": attempt, **one(url, pending, args.key)}
                if problem := mismatch(run, args.route, starts):
                    kept.setdefault("setup_errors", []).append({**run, "problem": problem})
                    save(args.out, kept)
                    pending.unlink()
                    raise SystemExit(f"STOP: {url} {problem}. Record saved under setup_errors")
                kept["runs"].append(run)
                save(args.out, kept)
                pending.unlink()
                broke = f", technical: {'; '.join(run['technical'])}" if run["technical"] else ""
                print(f"round {number} {arm} attempt {attempt}: {run.get('outcome', 'no answer')}{broke}", flush=True)
                in_a_row = in_a_row + 1 if run["technical"] else 0
                if in_a_row == IN_A_ROW:
                    raise SystemExit(f"STOP: {IN_A_ROW} attempts in a row broke, the last one: {'; '.join(run['technical'])}. Find the cause, then start again")
        # per round, never per arm: the author can read along, and the sheet shows how many statements a draft has
        both = [r for r in kept["runs"] if r["round"] == number]
        showed = sum(bool(r.get("shown")) for r in both if not r["technical"])
        told = f"{showed} of 2 runs brought a shown statement, " if number == 1 else ""
        print(f"round {number}: {told}USD {sum(r.get('cost_usd') or 0 for r in both):.2f}", flush=True)
    print(f"DONE: {args.route}, {len(kept['runs'])} runs, USD {sum(r.get('cost_usd') or 0 for r in kept['runs']):.2f}")


def finished(runs: list[dict], number: int, arm: str) -> bool:
    """Whether this arm has the run that counts in this round: one that did not break, or the last attempt."""
    own = [r for r in runs if (r["round"], r["arm"]) == (number, arm)]
    return bool(own) and (not own[-1]["technical"] or len(own) >= ATTEMPTS)


def save(path: Path, kept: dict) -> None:
    """Writes the file whole, or leaves the old one."""
    part = path.with_suffix(".part")
    part.write_text(json.dumps(kept, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(part, path)


if __name__ == "__main__":
    main()
