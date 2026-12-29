"""Decide by rule.md whether the import may use the reviewed reader: from the stored readings alone, no model.

    python3 score.py              prints the counts and the decision
    python3 score.py --write      also writes result.json beside it

It shares no code with the readers. It refuses a pass with a missing or a doubled reading.
"""

from __future__ import annotations

import hashlib
import json
import sys
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
FIRST = EVIDENCE / "2026-12-28-reason-review"  # the experiment whose 30 untouched changes are read again
FIRST_CASES = EVIDENCE.parents[1] / "experiments/reason-review/data/cases.json"
KNOWN = EVIDENCE / "2026-12-24-section-reader/44-urteil-erhan.json"
PASSES = (1, 2, 3)
SHOWN = 1  # the pass whose reading the console would show

LEAST_NEW = 12  # judged new cases ...
LEAST_FRESH = 8  # ... and among the eleven whose subject the experiment had not judged in another wording
REPEATED = frozenset(("N07", "N08", "N09", "N10", "N11"))  # section 3.1
NEW_WRONG = 1  # new cases per pass that may show a sentence he did not tick
LEVEL = 0.05
UNTOUCHED_WRONG = 3  # sentences wrongly shown on the 30, all passes together
KNOWN_WRONG = 2  # sentences wrongly shown on the ten of July 2026, per pass
KNOWN_FOUND = 5  # of his ten reasons there, per pass; a sentence counts with the share of the groups that show it
UNREAD = 1  # readings without a usable answer, all passes together, none of them in the shown pass


def sign_test(first: int, second: int) -> float:
    n = first + second
    return min(1.0, 2 * sum(comb(n, k) for k in range(max(first, second), n + 1)) / 2**n) if n else 1.0


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def judged(tasks: dict, ids: list[str]) -> tuple[dict[str, set[str]], dict[str, str]]:
    """His ticks per case, and the cases left out with the reason."""
    ticks, out = {}, {}
    for case in ids:
        task = tasks.get(case)
        if task is None or not task["gelesen"]:
            out[case] = "not finished"
        elif task["nicht_entscheidbar"]:
            out[case] = "not decidable"
        else:
            ticks[case] = set(task["grund"])
    return ticks, out


def readings(arm: str, number: int, wanted: dict[str, set[str]], folder: Path) -> dict[str, dict[str, dict]]:
    """One pass: per case and group the reading. ``wanted`` says which groups each case has."""
    data = load(folder / f"{arm}-{number}.json")
    if (data["arm"], data["pass"]) != (arm, number):
        raise SystemExit(f"STOP: {arm}-{number}.json holds another pass")
    found: dict[str, dict[str, dict]] = {}
    for row in data["readings"]:
        groups = found.setdefault(row["case"], {})
        if row["group"] in groups:
            raise SystemExit(f"STOP: {arm}-{number}: {row['case']} {row['group']} is there twice")
        if row["status"] not in ("read", "failed", "not_asked"):
            raise SystemExit(f"STOP: {arm}-{number}: unknown status {row['status']}")
        groups[row["group"]] = row
    for case, groups in wanted.items():
        if set(found.get(case, {})) != groups:
            raise SystemExit(f"STOP: {arm}-{number}: the readings of {case} are not complete")
    return found


def compare(groups: dict[str, dict], ticks: set[str]) -> dict:
    """One case in one pass. With several groups a sentence is wrongly shown when one group shows it, and a reason counts
    as found with the share of the groups that show it."""
    sets = [set(row["reasons"]) for row in groups.values()]
    unread = sum(row["status"] == "failed" for row in groups.values())
    some = set().union(*sets)
    share = {sid: sum(sid in s for s in sets) / len(sets) for sid in sorted(ticks)}
    return {
        "wrong": sorted(some - ticks),
        "found": share,
        "unread": unread,
        "error_free": not unread and all(s == ticks for s in sets),
    }


def count(cases: dict, sheet: dict, first_cases: dict, first: dict, first_result: dict, known: dict, folder: Path) -> dict:
    """Everything rule.md counts, and the decision."""
    new_ids = [c["id"] for c in cases["new"]]
    july = [c["id"] for c in cases["known"] if c["edition"] == "2026-07-01"]
    january = [c["id"] for c in cases["known"] if c["edition"] == "2026-01-01"]
    untouched = [c["id"] for c in first_cases["changes"] if c["group"] == "untouched"]
    wanted = {c["id"]: {g["gid"] for g in c["groups"]} for c in (*cases["new"], *cases["known"])}
    wanted |= {case: {""} for case in untouched}

    ticks, left_out = judged(sheet["tasks"], new_ids)
    for ids, tasks in ((untouched, first["tasks"]), (january, first["tasks"]), (july, known["tasks"])):
        more, out = judged(tasks, ids)
        ticks, left_out = ticks | more, left_out | out

    passes = {n: readings("reviewed", n, wanted, folder) for n in PASSES}
    table = {n: {case: compare(passes[n][case], ticks[case]) for case in ticks} for n in PASSES}

    def summed(ids: list[str], n: int) -> dict:
        rows = [table[n][case] for case in ids if case in ticks]
        return {
            "cases": len(rows),
            "cases_wrong": sum(bool(r["wrong"]) for r in rows),
            "sentences_wrong": sum(len(r["wrong"]) for r in rows),
            "reasons_ticked": sum(len(r["found"]) for r in rows),
            "reasons_found": round(sum(sum(r["found"].values()) for r in rows), 2),
            "error_free": sum(r["error_free"] for r in rows),
        }

    fresh = [case for case in new_ids if case not in REPEATED]
    sets = {"new": new_ids, "new_without_repeated": fresh, "untouched": untouched, "known_july": july, "known_january": january}
    counts = {name: {n: summed(ids, n) for n in PASSES} for name, ids in sets.items()}
    unread = {n: sum(row["status"] == "failed" for groups in passes[n].values() for row in groups.values()) for n in PASSES}

    steady = {c for c in untouched if c in ticks and sum(table[n][c]["error_free"] for n in PASSES) >= 2}
    small = set(first_result["arms"]["S"]["error_free_changes"])
    only_reviewed, only_small = len(steady - small), len(small - steady)
    p = sign_test(only_reviewed, only_small)

    conditions = {
        "N new cases": all(
            counts[name][n]["cases"] >= least and counts[name][n]["cases_wrong"] <= NEW_WRONG
            for name, least in (("new", LEAST_NEW), ("new_without_repeated", LEAST_FRESH))
            for n in PASSES
        ),
        "U1 better than the small reader": p < LEVEL and only_reviewed > only_small,
        "U2 hardly a wrong sentence": sum(counts["untouched"][n]["sentences_wrong"] for n in PASSES) <= UNTOUCHED_WRONG,
        "K known cases": all(
            counts["known_july"][n]["sentences_wrong"] <= KNOWN_WRONG
            and counts["known_july"][n]["reasons_found"] >= KNOWN_FOUND
            for n in PASSES
        ),
        "R nothing left unread": sum(unread.values()) <= UNREAD and unread[SHOWN] == 0,
    }
    return {
        "decision": "reviewed" if all(conditions.values()) else "local",
        "conditions": conditions,
        "counts": counts,
        "untouched": {
            "error_free": len(steady),
            "small_reader_error_free": len(small),
            "only_reviewed": only_reviewed,
            "only_small": only_small,
            "p": round(p, 5),
        },
        "unread": unread,
        "left_out": left_out,
        "cases": {n: table[n] for n in PASSES},
    }


def described(cases: dict, sheet: dict, first: dict, known: dict, folder: Path) -> dict | None:
    """Today's local reader on the new and the known cases, one pass, beside the decision and without any part in it."""
    if not (folder / "local-1.json").is_file():
        return None
    listed = [*cases["new"], *cases["known"]]
    found = readings("local", 1, {c["id"]: {g["gid"] for g in c["groups"]} for c in listed}, folder)
    out = {}
    for name, ids, tasks in (
        ("new", [c["id"] for c in cases["new"]], sheet["tasks"]),
        ("known_july", [c["id"] for c in cases["known"] if c["edition"] == "2026-07-01"], known["tasks"]),
        ("known_january", [c["id"] for c in cases["known"] if c["edition"] == "2026-01-01"], first["tasks"]),
    ):
        ticks, _ = judged(tasks, ids)
        rows = {case: compare(found[case], ticks[case]) for case in ticks}
        out[name] = {
            "cases": len(rows),
            "cases_wrong": sum(bool(r["wrong"]) for r in rows.values()),
            "sentences_wrong": sum(len(r["wrong"]) for r in rows.values()),
            "reasons_ticked": sum(len(r["found"]) for r in rows.values()),
            "reasons_found": round(sum(sum(r["found"].values()) for r in rows.values()), 2),
            "error_free": sum(r["error_free"] for r in rows.values()),
        }
    return out


def main() -> None:
    raw = (HERE / "cases.json").read_bytes()
    cases, sheet = json.loads(raw), load(HERE / "judgement.json")
    wanted = {"schema": "reviewed-reader-answers/1", "cases_sha256": hashlib.sha256(raw).hexdigest()}
    if wrong := [k for k, v in wanted.items() if sheet.get(k) != v]:
        raise SystemExit(f"STOP: the judgement belongs to another sheet: {wrong[0]}")
    first, known, folder = load(FIRST / "judgement.json"), load(KNOWN), HERE / "readings"
    result = count(cases, sheet, load(FIRST_CASES), first, load(FIRST / "results.json"), known, folder)
    result["today_described"] = described(cases, sheet, first, known, folder)
    text = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    if "--write" in sys.argv:
        (HERE / "result.json").write_text(text, encoding="utf-8")
    for name, held in result["conditions"].items():
        print("holds " if held else "FAILS ", name)
    print("decision:", result["decision"])
    print(json.dumps({k: result[k] for k in ("counts", "untouched", "unread", "left_out", "today_described")}, indent=1))


if __name__ == "__main__":
    main()
