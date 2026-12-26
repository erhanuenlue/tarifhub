"""The table of the evidence page: statements by what their lines say, how many have a line that names a link, only lines
«findet der Code … nicht», or no line because no passage stands beside them. The rows of 24 December hold only statements that were
shown. The row of 15 to 20 December also holds statements that were withheld, and the last two rows hold the test statements of the
measurement of reversed meanings. No model call.

    scripts/analyst python docs/evidence/2026-12-26-position-link/scripts/shown.py          # writes shown.json, prints the rows
    scripts/analyst python docs/evidence/2026-12-26-position-link/scripts/shown.py --check  # exit 1 when file or page differ

recount.py counts statements too and, under ``lines``, each position asked about separately. For the runs of 24 December it takes the
passages the model itself cited and counts the withheld statements in rows of their own. The page shows a line only for what the release
gate left beside a statement: a statement the code confirmed at the amendment can lose its passage there. So the runs of 24 December are
read here from what their response showed (``shown``).
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable

import draw
import recount

FILE = recount.FOLDER / "shown.json"
PAGE = recount.EVIDENCE / f"{recount.FOLDER.name}.md"
ARMS = {"new": "24 December, today's local model, shown", "old": "24 December, the local model before it, shown"}


def count(statements: Iterable[tuple[list[str], list[str]]]) -> dict[str, int]:
    """Statements by what their lines say, each with its positions and the passages beside it."""
    found = {"statements": 0, "names_a_link": 0, "only_not_found": 0, "no_line": 0}
    for positions, cited in statements:
        lines = recount.position_link.links(cited, [recount.POSITIONS[p] for p in positions], recount.RECORDS)
        linked = any(line["kind"] != "none" for line in lines)
        found["statements"] += 1
        found["names_a_link" if linked else "only_not_found" if lines else "no_line"] += 1
    return found


def switched(arm: str) -> Iterable[tuple[list[str], list[str]]]:
    """Every statement a run of 24 December showed, with the passages it was shown with."""
    for name in ("runs-comparison.json", "runs-rule.json"):
        for run in json.loads((recount.EVIDENCE / recount.SWITCH / name).read_text(encoding="utf-8"))["runs"]:
            for record in (t["record"] for t in run["tries"] if t.get("record") and run["arm"] == arm):
                for claim in record.get("shown") or []:
                    yield record["positions"], claim["citations"]


def results() -> dict[str, dict[str, int]]:
    """The rows of the table, by their first cell."""
    entry = recount.judged()
    approved = sum(sum(kinds.values()) for kinds in recount.approved().values())
    silent = sum(kinds.get("none", 0) for kinds in recount.approved().values())
    earlier = draw.earlier()
    out = {"Approved commentary sentences on the product page": {"statements": approved, "names_a_link": approved - silent, "only_not_found": silent, "no_line": 0}}
    out |= {f"Entry 14, judged «{v}»": count(r[1:] for r in entry if r[0] == v) for v in ("belegt", "teilweise", "nicht belegt")}
    out |= {title: count(switched(arm)) for arm, title in ARMS.items()}
    out["Runs of 15 to 20 December, with a passage"] = count((positions, cited) for positions, _, cited in earlier)
    rows = json.loads((recount.EVIDENCE / "2026-12-26-reversed-meaning" / "cases.json").read_text(encoding="utf-8"))["rows"]
    for title, false in (("Reversed meaning, false", True), ("Reversed meaning, true", False)):
        out[title] = count((r["positions"], r["citations"]) for r in rows if (r["group"] != "control") == false)
    return out


def main() -> int:
    found = results()
    text = json.dumps(found, ensure_ascii=False, indent=1) + "\n"
    rows = [f"| {title} | " + " | ".join(str(n) for n in row.values()) + " |" for title, row in found.items()]
    if "--check" in sys.argv:
        page = PAGE.read_text(encoding="utf-8")
        missing = [row for row in rows if row not in page]
        print("\n".join(missing))
        return int(bool(missing) or text != FILE.read_text(encoding="utf-8"))
    FILE.write_text(text, encoding="utf-8")
    print("\n".join(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
