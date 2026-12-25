"""Counts what was only looked at after the first run. It decides nothing, and no rule mentions it.

    python3 docs/evidence/2026-12-25-search-questions/scripts/afterwards.py          # exit 1 if afterwards.json differs
    python3 docs/evidence/2026-12-25-search-questions/scripts/afterwards.py write    # writes afterwards.json

* how many questions H leaves open on the first 5, in how many sections, and the smallest p that leaves to another arm;
* whether the repeated run gives the rankings of the first one.

Standard library only, from the committed files.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import count  # noqa: E402

FOLDER = count.FOLDER


def left_open_by_h() -> dict:
    """An arm can win only sections in which H leaves a question open."""
    ranks = count.load(FOLDER, "results.json")["ranks"]
    left = [q for q in count.load_sets(FOLDER).main if any(s["H"] is None or s["H"] > 5 for s in ranks[q["id"]])]
    sections = len({q["section"] for q in left})
    return {
        "questions": len(left),
        "ids": [q["id"] for q in left],
        "sections": sections,
        "smallest_p": round(float(count.sign_test(sections, 0)), 6),
    }


def two_runs() -> dict:
    """The first run beside the repeated one, search by search."""
    names = ("rankings-first-run.json", "rankings.json")
    first, second = (
        {(r["question"], r["form"], r["arm"]): r for r in count.load(FOLDER, name)["rows"]} for name in names
    )
    if set(first) != set(second) or any(first[k]["query"] != second[k]["query"] for k in first):
        raise SystemExit("stop: the two runs did not ask the same searches")
    return {
        "files_sha256": {name: hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() for name in names},
        "searches": len(first),
        "same_order": sum(first[k]["ranking"] == second[k]["ranking"] for k in first),
        "same_scores": sum(first[k]["scores"] == second[k]["scores"] for k in first),
    }


def main() -> int:
    counted = {"schema": "search-questions-afterwards/1", "left_open_by_H": left_open_by_h(), "two_runs": two_runs()}
    text, path = json.dumps(counted, ensure_ascii=False, indent=1) + "\n", FOLDER / "afterwards.json"
    if sys.argv[1:] == ["write"]:
        path.write_text(text, encoding="utf-8")
    elif sys.argv[1:]:
        raise SystemExit(__doc__)
    same = path.exists() and path.read_text(encoding="utf-8") == text
    print("afterwards.json is what the committed files give" if same else "afterwards.json is not what the committed files give")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
