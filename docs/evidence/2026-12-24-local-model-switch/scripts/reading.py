"""The reading of R2 for conditions 1 and 3 of the rule of 13 December: a session reads, not Erhan, on a sheet
that hides the arm.

    python reading.py sheet      # every statement of the 16 runs once, by the hash of its words
    python reading.py result     # session-reading.json from the verdicts typed into the sheet's file

A verdict is T (true), F (false) or D (false in a detail, which counts as false for the rule). ``denies`` marks a
statement that denies that the passages state the link of 4700.00 and 1368.00 (the known false statement).
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Iterator, Mapping

import evaluate
from design import ARMS, FOLDER, SCRATCH, SEEDS

OPEN = SCRATCH / "session-reading-open.json"


def said(run: Mapping) -> Iterator[dict]:
    """Every statement of the run's last try, its place and whether the code's check withheld it."""
    record = evaluate.final(run)["record"] or {}
    answer = record.get("answer") or {"claims": [], "missing_evidence": []}
    held = {(w["where"], w["index"]): w["kind"] for w in (record.get("check") or {}).get("withheld_by_code", [])}
    for n, c in enumerate(answer["claims"]):
        yield {"text": c["text"], "citations": c["citations"], "where": "claims", "withheld": held.get(("claims", n))}
    for n, text in enumerate(answer["missing_evidence"]):
        yield {"text": text, "citations": [], "where": "missing_evidence", "withheld": held.get(("missing_evidence", n))}


def name(s: Mapping) -> str:
    """A statement's name on the sheet: it says nothing about where it comes from."""
    return hashlib.sha256(json.dumps([s["where"], s["text"], s["citations"]], ensure_ascii=False).encode()).hexdigest()[:8]


def sheet(rule: Mapping) -> dict:
    """The statements by name, sorted by it; run, arm and check are left out."""
    rows = {name(s): {k: s[k] for k in ("where", "text", "citations")} for run in rule["runs"] for s in said(run)}
    return {n: {**rows[n], "verdict": None, "denies": None, "why": ""} for n in sorted(rows)}


def result(rule: Mapping, read: Mapping) -> dict:
    """Conditions 1 and 3 per arm from the reading, and the tally of every run."""
    out = {}
    for arm in ARMS:
        runs = {r["id"].removeprefix(f"{arm}-r2-"): list(said(r)) for r in evaluate.of_arm(rule, arm)}
        tally = {}
        for key, of in runs.items():
            verdicts = [(read[name(s)], s) for s in of]
            tally[key] = {
                "shown": {v: sum(r["verdict"] == v and not s["withheld"] for r, s in verdicts) for v in "TDF"},
                "true_withheld": [s["withheld"] for r, s in verdicts if r["verdict"] == "T" and s["withheld"]],
                "not_true": [name(s) for r, s in verdicts if r["verdict"] != "T"],
                "denies": sum(bool(r["denies"]) for r, _ in verdicts),
            }
        control = tally["q3"]
        first = (evaluate.answered(evaluate.final(next(r for r in evaluate.of_arm(rule, arm) if r["id"].endswith("-q3"))))
                 and control["shown"]["D"] + control["shown"]["F"] == 0 and not control["denies"]
                 and all(kind == "uncited" for kind in control["true_withheld"]))  # fmt: skip
        with_it = sum(tally[f"q3-s{s}"]["denies"] > 0 for s in SEEDS)
        out[arm] = {"1": {"holds": first, **control}, "3": {"holds": with_it <= 1, "seeds_with_the_statement": with_it, "of": len(SEEDS)}, "runs": tally}
    return out


def main() -> None:
    """See the module's head."""
    rule = evaluate.load("runs-rule.json")
    if sys.argv[1] == "sheet":
        OPEN.write_text(json.dumps(sheet(rule), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return
    read = json.loads(OPEN.read_text(encoding="utf-8"))
    if any(r["verdict"] not in ("T", "D", "F") or r["denies"] not in (True, False) for r in read.values()):
        raise SystemExit("a statement has no verdict")
    made = {"_label": "a session's reading, not Erhan's; the sheet hid the arm", "arms": result(rule, read), "statements": read}
    (FOLDER / "session-reading.json").write_text(json.dumps(made, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
