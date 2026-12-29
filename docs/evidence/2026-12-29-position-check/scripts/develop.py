"""The development of the check on known cases. Its figures are development figures, no measurement of quality.

    scripts/analyst python <this file> requests                 # class and request hash of the 103 statements, offline
    scripts/analyst python <this file> requests --check         # exit 1 when a class or a request changed
    scripts/analyst python <this file> probe k1-v1              # paid: two real calls
    scripts/analyst python <this file> run k1-v1 --pass 1       # paid: one pass; run again, it goes on where it stopped
    scripts/analyst python <this file> tables                   # results.json from the ledgers, offline

``runs/`` holds a ledger per pass. A discarded pass lies in ``runs/discarded/`` with the reason in its file name's
``.txt`` neighbour. The paid commands stop at ``GUARD_USD`` over all ledgers: a guard against a loop, not a target.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

import runner
from runner import FOLDER, pc

RUNS = FOLDER / "runs"
CASES = FOLDER / "dev-cases.json"
GUARD_USD = 100.0
PASSES = (1, 2, 3)
MIN_CAUGHT, MAX_LOST, MAX_TECHNICAL = 0.80, 0.10, 0.02


def cases() -> list[dict]:
    return json.loads(CASES.read_text(encoding="utf-8"))["cases"]


def prepared(asked: pc.Question, rows: Sequence[Mapping] | None = None) -> list[pc.Prepared]:
    names = json.loads(CASES.read_text(encoding="utf-8"))["designations"]
    records = runner.commentary()
    return [
        pc.prepare(
            pc.Case(r["id"], r["text"], tuple(r["citations"]), tuple((p, names[p]) for p in r["positions"])), records, asked
        )
        for r in (cases() if rows is None else rows)
    ]


def versions() -> list[str]:
    """Every wording there is, the first candidate first."""
    folder = pc.WORDING
    return sorted(p.name.split(".")[0] for p in folder.iterdir() if p.name[:2] in ("k1", "k2") and "-v" in p.name)


def requests() -> dict:
    """Per wording and statement: the class of its tie, the passages that complete it, and the SHA-256 of its request."""
    out = {}
    for name in versions():
        for p in prepared(pc.question(name)):
            row = out.setdefault(p.case.id, {"class": p.kind if p.case.citations else "no passage", "how": p.how,
                                             "completed_by": len(p.envelopes) - len(set(p.case.citations)), "request": {}})  # fmt: skip
            row["request"][name] = p.sha256
    return out


def _about(name: str, kind: str) -> dict:
    asked = pc.question(name)
    return {
        "format": "tarifhub-position-check-ledger/1", "question": name, "pass": kind, "model": pc.judge().model,
        "effort": pc.judge().level, "system_sha256": pc.jv.sha256(asked.system), "schema_sha256": pc.jv.sha256(asked.schema),
        "cases_sha256": pc.hashlib.sha256(CASES.read_bytes()).hexdigest(),
    }  # fmt: skip


def spent() -> float:
    """What every paid call of this folder cost, by the tokens of its reply."""
    total = 0.0
    for path in RUNS.rglob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines()[1:]:
            row = json.loads(line)
            if row.get("status") == 200:
                total += pc.read(runner._reply(row), {}).cost_usd
    return total


def paid(name: str, kind: str, chosen: list[pc.Prepared]) -> runner.Pass:
    key = os.environ.get(pc.judge().key)
    if not key:
        raise SystemExit(f"{pc.judge().key} is not set")
    if spent() >= GUARD_USD:
        raise SystemExit("the guard of the development is reached: nothing was asked")
    ledger = runner.Ledger(RUNS / f"{name}-{kind}.jsonl", _about(name, kind))
    with httpx.Client() as client:
        found = runner.run(chosen, pc.question(name), ledger, key, client, may_go_on=lambda: spent() < GUARD_USD)
    print(f"{name} {kind}: {len(chosen)} statements, complete {found.complete}, stopped {found.stopped}, all runs USD {spent():.2f}")
    return found


def probe(name: str) -> None:
    """The longest known case and one constructed one. It tests the form of the call."""
    every = [p for p in prepared(pc.question(name)) if p.kind != "none"]
    known = [p for p in every if not p.case.id.startswith("c")]
    longest = max(known, key=lambda p: (len(p.envelopes), len(json.dumps(p.body)), p.case.id))
    chosen = [longest, next(p for p in every if p.case.id == "c04")]
    found = paid(name, "probe", chosen)
    for p in chosen:
        r = found.readings[p.case.id]
        print(json.dumps({"id": p.case.id, "passages": len(p.envelopes), "outcome": r.outcome, "error": r.error, "finish": r.finish,
                          "model": r.model, "tokens": r.tokens, "cost_usd": r.cost_usd, "answer": r.answer,
                          "quotes": [(q["id"], q["outcome"], q["quote"]) for q in r.quotes]}, ensure_ascii=False, indent=1))  # fmt: skip


# --- what the passes came to ------------------------------------------------------------------------


def one_pass(name: str, kind: str, path: Path | None = None) -> dict:
    """The counts of one pass, from its ledger."""
    asked, rows = pc.question(name), {r["id"]: r for r in cases()}
    chosen = prepared(asked)
    ledger = runner.Ledger(path or RUNS / f"{name}-{kind}.jsonl", _about(name, kind))
    found = runner.result(chosen, asked, ledger)
    by_label: dict[str, Counter] = {}
    for name_, reading in found.readings.items():
        by_label.setdefault(rows[name_]["label"], Counter())[reading.outcome] += 1
    caught = sum(n for o, n in by_label.get("tie", Counter()).items() if pc.OUTCOMES[o].caught)
    lost = sum(n for o, n in by_label.get("right", Counter()).items() if pc.OUTCOMES[o].lost)
    called = [p for p in chosen if p.kind != "none"]
    readings = [found.readings[p.case.id] for p in called if p.case.id in found.readings]
    technical = sum(r.outcome == "technical" for r in readings)
    replies = [r for p in called if (r := ledger.final(p.case.id))]
    not_tied, right = (sum(r["label"] == label for r in rows.values()) for label in ("tie", "right"))
    return {
        "question": name, "pass": kind, "complete": found.complete,
        "not_tied": not_tied, "caught": caught, "right": right, "lost": lost,
        "good_enough": found.complete and caught >= MIN_CAUGHT * not_tied and lost <= MAX_LOST * right,
        "outcomes": {label: dict(sorted(c.items())) for label, c in sorted(by_label.items())},
        "statements_asked": len(called), "requests": sum(map(len, ledger.replies.values())), "technical": technical,
        "technical_share": round(technical / len(called), 4), "counts": technical <= MAX_TECHNICAL * len(called),
        "tokens_in": sum(r.tokens.get("input") or 0 for r in readings),
        "tokens_out": sum(r.tokens.get("output") or 0 for r in readings),
        "seconds": round(sum(r.seconds for r in replies), 1), "slowest_s": max((r.seconds for r in replies), default=None),
        "longer_than_120_s": sum(r.seconds > 120 for r in replies),
        "cost_usd": round(sum(r.cost_usd for r in readings), 2), "models": sorted({r.model for r in readings if r.model}),
        "started": min((r.at for r in replies), default=None), "ended": max((r.at for r in replies), default=None),
        "stops": ledger.stops,
        "wrong": [_said(rows[i], r) for i, r in found.readings.items()
                  if (rows[i]["label"] == "right" and pc.OUTCOMES[r.outcome].lost)
                  or (rows[i]["label"] == "tie" and not pc.OUTCOMES[r.outcome].caught)],
    }  # fmt: skip


def _said(row: Mapping, r: pc.Reading) -> dict:
    answer = r.answer or {}
    return {
        "id": row["id"], "label": row["label"], "positions": row["positions"], "text": row["text"], "outcome": r.outcome, "error": r.error,
        "means": answer.get("meint"), "why": answer.get("begruendung"), "quotes": [[q["id"], q["outcome"], q["quote"]] for q in r.quotes],
    }  # fmt: skip


def tables() -> dict:
    out: dict = {"note": "Development figures on known cases, no measurement of quality.", "passes": [], "discarded": []}
    for path in sorted(RUNS.glob("*-pass*.jsonl")):
        name, _, kind = path.stem.rpartition("-")
        out["passes"].append(one_pass(name, kind))
    for path in sorted((RUNS / "discarded").glob("*.jsonl")):
        name, kind = path.stem.split(".")[0].rsplit("-", 1)
        out["discarded"].append({**one_pass(name, kind, path), "why": path.with_suffix(".txt").read_text(encoding="utf-8").strip()})
    out["paid_usd"] = round(spent(), 2)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("requests", "probe", "run", "tables"))
    parser.add_argument("question", nargs="?")
    parser.add_argument("--pass", dest="number", type=int, choices=PASSES)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.command == "probe":
        probe(args.question)
        return 0
    if args.command == "run":
        found = paid(args.question, f"pass{args.number}", prepared(pc.question(args.question)))
        return 0 if found.complete else 1
    made = requests() if args.command == "requests" else tables()
    target = FOLDER / ("requests.json" if args.command == "requests" else "results.json")
    text = json.dumps(made, ensure_ascii=False, indent=1) + "\n"
    if args.check:
        return int(text != target.read_text(encoding="utf-8"))
    target.write_text(text, encoding="utf-8")
    for p in made.get("passes", []) + made.get("discarded", []) if args.command == "tables" else ():
        print({k: p[k] for k in ("question", "pass", "complete", "caught", "not_tied", "lost", "right", "good_enough", "technical", "cost_usd", "slowest_s")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
