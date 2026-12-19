"""The decision on part G per route, by the rule fixed before the first run (.scratch/pair-b/plan.md).
usage: python g_decision.py <live dir> > decision.json"""

import json
import sys
from pathlib import Path

live = Path(sys.argv[1])
out = {"rule": (
    "G stays only if, on each route: (a) released claims do not go down; (b) no fixed-form statement is "
    "lost or changed; (c) no answer is empty, as generated or as shown; (d) fewer claims carry an uncited "
    "fact; (e) on each question, generated claims and their characters do not go down (fewer or shorter "
    "answers are a failure). (c) as shown and (e) per question since the review of 3c38128..0960bab."
), "routes": {}}
for route in ("claude", "local"):
    sides = {}
    for side in ("before", "after"):
        f = live / f"g-{side}-{route}" / "counts.json"
        if not f.exists():
            continue
        final = [r for r in json.loads(f.read_text()) if not r["technical"]]  # technical tries apart
        sides[side] = {
            "runs": [r["run_id"] for r in final],
            "facts_version": sorted({r["facts_version"] for r in final}),
            "generated": sum(r["generated"] for r in final),
            "released": sum(r["released"] for r in final),
            "uncited_generated": sum(r["uncited_generated"] for r in final),
            "uncited_released": sum(r["uncited_released"] for r in final),
            "chars": sum(r["chars"] for r in final),
            "empty": sum(r["empty"] for r in final),
            "empty_released": sum(r["empty_released"] for r in final),
            "forms": sum(len(r["forms"]) for r in final),
            "forms_lost": sum(len(r["forms_lost"]) for r in final),
            "core_missing_generated": sum(len(r["core_missing_generated"]) for r in final),
            "core_missing_released": sum(len(r["core_missing_released"]) for r in final),
            "per_question": [
                {k: r[k] for k in ("question", "run_id", "generated", "released", "withheld", "uncited_generated",
                                   "uncited_released", "chars", "empty", "empty_released", "forms_lost",
                                   "core_missing_generated", "core_missing_released")}
                for r in final
            ],
            "technical_tries": [{"question": r["question"], "attempt": r["attempt"], "technical": r["technical"],
                                 "run_id": r.get("run_id")} for r in json.loads(f.read_text()) if r["technical"]],
        }
    if len(sides) == 2:
        b, a = sides["before"], sides["after"]
        was = {tuple(q["question"]): q for q in b["per_question"]}
        shorter = [
            {"question": q["question"], "generated": [was[tuple(q["question"])]["generated"], q["generated"]],
             "chars": [was[tuple(q["question"])]["chars"], q["chars"]]}
            for q in a["per_question"]
            if q["generated"] < was[tuple(q["question"])]["generated"] or q["chars"] < was[tuple(q["question"])]["chars"]
        ]
        sides["fewer_or_shorter"] = shorter
        checks = {
            "a_released_not_down": a["released"] >= b["released"],
            "b_no_fixed_form_lost": a["forms_lost"] == 0 and a["forms"] >= b["forms"],
            "c_no_empty_answer": a["empty"] == 0 and a["empty_released"] == 0,
            "d_fewer_uncited": a["uncited_generated"] < b["uncited_generated"],
            "e_not_fewer_or_shorter": not shorter,
        }
        sides["checks"] = checks
        sides["meets_rule"] = all(checks.values())
    out["routes"][route] = sides
done = [r for r in out["routes"].values() if "meets_rule" in r]
out["decision"] = ("keep G" if len(done) == 2 and all(r["meets_rule"] for r in done) else "revert G")
print(json.dumps(out, ensure_ascii=False, indent=1))
