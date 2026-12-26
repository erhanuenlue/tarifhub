"""Draws one of the 170 positions per kind of new change: `python3 draw_sample.py positions.json out.json`.

A kind is the set of changed columns together with the approved questions and their roles (positions.json of
docs/evidence/2026-12-24-all-changed-positions/). Two positions are fixed beforehand, because the BAG's own files contradict each other
there: 6299.61 (amendment) and 6206.55 (workbook). Every other kind draws one member with the seed below; a kind of one has no choice.
"""
import collections
import json
import random
import sys

FIXED = ("6299.61", "6206.55")
SEED = "Stichprobe 24.12.2026"


def main(source: str, target: str) -> None:
    positions = json.load(open(source, encoding="utf-8"))["positions"]
    kinds = collections.defaultdict(list)
    for number, entry in positions.items():
        asked = [[s["question"], s["role"]] for s in entry["sentences"] if not s.get("superseded_by")]
        kinds[json.dumps([[c["field"] for c in entry["changes"]], asked], ensure_ascii=False)].append(number)
    draw, picked = random.Random(SEED), []
    for kind, members in sorted(kinds.items(), key=lambda item: min(item[1])):
        members = sorted(members)
        fixed = [m for m in members if m in FIXED]
        position = fixed[0] if fixed else draw.choice(members)
        changes, asked = json.loads(kind)
        picked.append({
            "position": position, "group_size": len(members), "drawn": not fixed and len(members) > 1, "changes": changes,
            "approved": [f"{q}/{role}" for q, role in asked if q != "F05"], "group": members,
        })
    assert sum(p["group_size"] for p in picked) == len(positions) == 170
    result = {"schema": "sample-174/1", "seed": SEED, "kinds": len(picked), "picked": picked}
    json.dump(result, open(target, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:3])
