"""Hit rates per sentence beside the decision, from the readings and the judgement; no model.

    python3 describe.py            prints the table
    python3 describe.py --write    also writes described.json beside it

Added on 29 December 2026 after the author had filled in the sheet, and committed before his answers were opened
in this folder. It decides nothing: the decision is that of score.py alone, by rule.md. It counts as rule.md does:

- **hits**: ticked sentences the reader shows, each with the share of the case's groups that show it;
- **wrong**: sentences shown that he did not tick, counted once if one group shows them;
- **missed**: ticked sentences less the hits.

Precision is hits / (hits + wrong), recall is hits / (hits + missed), F1 is 2 hits / (2 hits + wrong + missed). A value whose
denominator is zero is not defined and stays empty: precision of a reader that shows nothing, recall where nothing is
ticked, F1 where both hold. It is never set to 0 or 1 and never averaged. An unread reading shows nothing. Each set is counted
as a whole, and once more apart: the cases without a ticked sentence, where a reader can only be wrong, and those with
one, where it can find something. A reader that refuses everything stands beside it for comparison.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import score

HERE = score.HERE


def rates(hits: float, wrong: int, ticked: int) -> dict:
    """The three rates with what they are counted from."""

    def share(part: float, whole: float) -> float | None:
        return round(part / whole, 3) if whole else None

    missed = ticked - hits
    return {
        "hits": round(hits, 2),
        "wrong": wrong,
        "missed": round(missed, 2),
        "precision": share(hits, hits + wrong),
        "recall": share(hits, ticked),
        "f1": share(2 * hits, 2 * hits + wrong + missed),
    }


def counted(rows: dict[str, dict], ticks: dict[str, set]) -> dict:
    """One set of cases in one pass."""
    hits = sum(sum(r["found"].values()) for r in rows.values())
    wrong = sum(len(r["wrong"]) for r in rows.values())
    ticked = sum(len(ticks[c]) for c in rows)
    without = [c for c in rows if not ticks[c]]
    with_one = [c for c in rows if ticks[c]]
    return {
        "cases": len(rows),
        "sentences_ticked": ticked,
        **rates(hits, wrong, ticked),
        "without_a_reason": {
            "cases": len(without),
            "cases_wrong": sum(bool(rows[c]["wrong"]) for c in without),
            "sentences_wrong": sum(len(rows[c]["wrong"]) for c in without),
        },
        "with_a_reason": {
            "cases": len(with_one),
            "cases_with_every_reason": sum(sum(rows[c]["found"].values()) == len(ticks[c]) for c in with_one),
            **rates(hits, sum(len(rows[c]["wrong"]) for c in with_one), ticked),
        },
    }


def describe(data: dict[str, dict], folder: Path) -> dict:
    """Every set, reader and pass. ``data`` holds cases, sheet, first_cases, first and known, as score.py loads them."""
    cases, sheet, first_cases, first, known = (data[k] for k in ("cases", "sheet", "first_cases", "first", "known"))
    ids = {
        "N": [c["id"] for c in cases["new"]],
        "U": [c["id"] for c in first_cases["changes"] if c["group"] == "untouched"],
        "K": [c["id"] for c in cases["known"] if c["edition"] == "2026-07-01"],
    }
    ticks = {}
    for name, tasks in (("N", sheet["tasks"]), ("U", first["tasks"]), ("K", known["tasks"])):
        ticks[name], _ = score.judged(tasks, ids[name])
    wanted = {c["id"]: {g["gid"] for g in c["groups"]} for c in (*cases["new"], *cases["known"])}
    arms = [("reviewed", n) for n in score.PASSES] + ([("local", 1)] if (folder / "local-1.json").is_file() else [])
    out: dict = {name: {} for name in ids}
    for arm, number in arms:
        extra = {case: {""} for case in ids["U"]} if arm == "reviewed" else {}
        found = score.readings(arm, number, wanted | extra, folder)
        for name in ids if arm == "reviewed" else ("N", "K"):
            rows = {c: score.compare(found[c], ticks[name][c]) for c in ticks[name]}
            out[name][f"{arm} {number}"] = counted(rows, ticks[name])
    for name in ids:
        nothing = {c: score.compare({"": {"status": "read", "reasons": []}}, ticks[name][c]) for c in ticks[name]}
        out[name]["refuses everything"] = counted(nothing, ticks[name])
    return out


def main() -> None:
    """Print, and write with --write."""
    files = {"cases": HERE / "cases.json", "sheet": HERE / "judgement.json", "first_cases": score.FIRST_CASES}
    files |= {"first": score.FIRST / "judgement.json", "known": score.KNOWN}
    result = describe({name: score.load(path) for name, path in files.items()}, HERE / "readings")
    if "--write" in sys.argv:
        (HERE / "described.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    def shown(value: float | None) -> str:
        return "–" if value is None else f"{value:.2f}"

    print("| Set | Reader | Cases | Ticked | Hits | Wrong | Missed | Precision | Recall | F1 | Wrong where nothing is ticked | Every reason found |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for name, arms in result.items():
        for arm, r in arms.items():
            a, b = r["without_a_reason"], r["with_a_reason"]
            cells = [name, arm, r["cases"], r["sentences_ticked"], f"{r['hits']:g}", r["wrong"], f"{r['missed']:g}"]
            cells += [shown(r[k]) for k in ("precision", "recall", "f1")]
            cells += [f"{a['cases_wrong']} of {a['cases']} cases, {a['sentences_wrong']} sentences", f"{b['cases_with_every_reason']} of {b['cases']} cases"]
            print("|", " | ".join(map(str, cells)), "|")


if __name__ == "__main__":
    main()
