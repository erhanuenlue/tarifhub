"""differences.json: the shown statements on which the check and the author part, with the outcome of all three passes. Offline.

    scripts/analyst python docs/evidence/2026-12-29-judge-more-answers/position/differences.py [--check]

Listed are, without the constructed statements: what does not apply by the author's answers and was shown in at least one pass,
and what is right by them and was withheld in at least one. Read with the frozen scripts of the position check.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "2026-12-29-position-check/scripts"))

import measure  # noqa: E402 - after the path
import runner  # noqa: E402
import score  # noqa: E402


def found() -> list[dict]:
    answers, records = HERE / "saetze.json", runner.commentary()
    every = measure.statements(answers, records)
    known = score.verdicts(HERE / "urteile.json", every)
    rows, _ = measure.sorted_out(every, measure.same_cases(answers, every, reserve=False))
    passes = [score.outcomes(answers, n, rows, records) for n in measure.PASSES]
    out = []
    for r in rows:
        if measure.is_control(r) or not r["shown_today"] or known[r["id"]] not in ("not_applying", "right"):
            continue
        said = [p.get(r["id"], "confirmed_by_code") for p in passes]
        shown = [s in ("confirmed", "confirmed_by_code") for s in said]
        if any(shown) if known[r["id"]] == "not_applying" else not all(shown):
            out.append({"id": r["id"], "route": r["route"], "positions": r["positions"], "by_the_author": known[r["id"]],
                        "check": said, "text": r["text"]})  # fmt: skip
    return out


if __name__ == "__main__":
    text, path = json.dumps(found(), ensure_ascii=False, indent=1) + "\n", HERE / "differences.json"
    if "--check" in sys.argv[1:]:
        same = path.read_text(encoding="utf-8") == text
        print("differences.json:", "the same" if same else "DIFFERENT")
        sys.exit(not same)
    path.write_text(text, encoding="utf-8")
