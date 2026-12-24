"""Score the section reader against Erhan's judgement (rule.md, fixed before the answers).

    python score.py reading.json answers.json approvals.json sheet-state.json > result.json

``reading.json`` holds the reader's roles per change group, copied from the stored comparison;
``answers.json`` is the export of the sheet (part A); the other two files are the current approval
sheet (part B). ``change_evidence`` (tools/commentary_rag) gives the word rule used for comparison.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import change_evidence as ev

ROLES = ("reasons", "statements")
TICKS = {"reasons": "grund", "statements": "aenderung"}


def shown(reading: dict, task: dict, role: str) -> set[str]:
    """The sentences of the task's section that the reader shows under ``role`` for its change."""
    return {
        sid
        for gid in task["groups"]
        for section, sid in reading["groups"][gid]["roles"][role]
        if section == task["section"]
    }


def other_role(reading: dict, task: dict, sid: str) -> str:
    """Where the reader puts a sentence it does not show as a reason."""
    for role in ("statements", "validity", "background"):
        if sid in shown(reading, task, role):
            return role
    return "not shown"


def compare(judged: set[str], proposed: set[str]) -> dict[str, list[str]]:
    key = lambda s: int(s[1:])
    return {
        "confirmed": sorted(judged & proposed, key=key),
        "shown_not_confirmed": sorted(proposed - judged, key=key),
        "judged_not_shown": sorted(judged - proposed, key=key),
    }


def part_a(reading: dict, answers: dict) -> dict:
    if answers["comparison_key"] != reading["comparison_key"]:
        sys.exit("STOP: the answers belong to another comparison")
    rows, left_out, elsewhere = [], [], []
    for task in reading["tasks"]:
        a = answers["tasks"].get(task["task"])
        if a is None or not a["gelesen"]:
            sys.exit(f"STOP: {task['task']} is not confirmed as read")
        if set(a["grund"] + a["aenderung"]) - set(task["sids"]):
            sys.exit(f"STOP: {task['task']} names a sentence the sheet did not show")
        # a reason shown from a section the sheet did not show could not be judged
        outside = [
            [g, *pair]
            for g in task["groups"]
            for pair in reading["groups"][g]["roles"]["reasons"]
            if pair[0] != task["section"]
        ]
        if outside:
            sys.exit(
                f"STOP: {task['task']} has shown reasons outside the sheet: {outside}"
            )
        if a["anderswo"].strip():
            elsewhere.append({"task": task["task"], "words": a["anderswo"].strip()})
        if a["nicht_entscheidbar"]:
            left_out.append({"task": task["task"], "words": a["bemerkung"].strip()})
            continue
        texts = {s["sid"]: s["text"] for s in reading["sentences"][task["section"]]}
        judged = {role: set(a[TICKS[role]]) for role in ROLES}
        row = {
            "task": task["task"],
            "positions": len(task["positions"]),
            "sentences": len(task["sids"]),
            "status_reader": sorted(
                {reading["groups"][g]["status"] for g in task["groups"]}
            ),
            "reason_judged": bool(judged["reasons"]),
            "word_rule": compare(
                judged["reasons"],
                {s for s in task["sids"] if ev.rationale_cue(texts[s])},
            ),
        }
        for role in ROLES:
            row[role] = compare(judged[role], shown(reading, task, role))
        row["missed_reasons_stand_as"] = {
            s: other_role(reading, task, s) for s in row["reasons"]["judged_not_shown"]
        }
        rows.append(row)

    def total(key: str) -> dict[str, int]:
        n = {k: sum(len(r[key][k]) for r in rows) for k in rows[0][key]} if rows else {}
        return n | {
            "shown": n.get("confirmed", 0) + n.get("shown_not_confirmed", 0),
            "judged": n.get("confirmed", 0) + n.get("judged_not_shown", 0),
        }

    status: dict[str, dict[str, int]] = {}
    for r in rows:
        says = "documented" if "documented" in r["status_reader"] else "no reason given"
        key = (
            f"reader: {says}; Erhan: {'reason' if r['reason_judged'] else 'no reason'}"
        )
        cell = status.setdefault(key, {"changes": 0, "positions": 0})
        cell["changes"] += 1
        cell["positions"] += r["positions"]
    return {
        "reasons": total("reasons"),
        "statements": total("statements"),
        "word_rule": total("word_rule"),
        "status": status,
        "left_out": left_out,
        "reason_elsewhere": elsewhere,
        "tasks": rows,
    }


def part_b(reading: dict, approvals: dict, state: dict) -> dict:
    """The reader's roles for the four positions of the approval sheet beside the roles filed there."""
    if approvals["comparison_key"] != reading["comparison_key"]:
        sys.exit("STOP: the approvals belong to another comparison")
    if approvals["sheet"] != state["sheet"]:
        sys.exit("STOP: approvals and sheet state are different versions")

    def plain(text: str) -> str:
        # letters only: footnote marks and word breaks differ between the two sources
        return re.sub(r"[\W\d]", "", text).lower()

    rows = {r["row_id"]: r for r in state["rows"]}
    out = {}
    for position in ("4700.00", "1368.00", "1012.00", "1745.00"):
        (group,) = (g for g in reading["groups"].values() if position in g["positions"])
        roles: dict[tuple[str, str], tuple[str, str]] = {}
        unmatched = []
        for row in approvals["rows"]:
            if row["target"] != [position]:
                continue
            sheet = rows[row["row_id"]]
            section, want = sheet["segments"][0]["section"], plain(sheet["text"])
            # the reader's first sentence of a section may carry the end of the heading
            hits = [
                s["sid"]
                for s in reading["sentences"].get(section, [])
                if s["sid"][0] == "S"
                and (want in plain(s["text"]) or plain(s["text"]) in want)
            ]
            role = row.get("role") or row["status"]
            if not hits:
                unmatched.append([row["row_id"], role])
            for sid in hits:
                roles[(section, sid)] = (row["row_id"], role)
        shown_reasons = [tuple(p) for p in group["roles"]["reasons"]]
        filed = [k for k, (_, role) in roles.items() if role == "grund"]
        out[position] = {
            "status_reader": group["status"],
            "shown_reasons": [
                {
                    "sentence": "/".join(k),
                    "row": roles.get(k, ("-", "no row"))[0],
                    "filed_as": roles.get(k, ("-", "no row"))[1],
                }
                for k in shown_reasons
            ],
            "filed_reasons": [
                {
                    "sentence": "/".join(k),
                    "row": roles[k][0],
                    "shown_as_reason": k in shown_reasons,
                }
                for k in sorted(filed)
            ],
            "rows_without_a_sentence_of_the_reader": unmatched,
        }
    return out


def labels(a: dict, b: dict) -> dict[str, str]:
    """The consequence for the console, as rule.md fixes it."""
    silent = {"nicht zeigen", "blocked", "no row"}
    filed = [r["filed_as"] for p in b.values() for r in p["shown_reasons"]]
    unconfirmed = a["reasons"]["shown_not_confirmed"] + sum(
        role != "grund" and role not in silent for role in filed
    )
    no_reason = [
        t["task"]
        for t in a["tasks"]
        if "documented" in t["status_reader"] and not t["reason_judged"]
    ] + [
        p
        for p, v in b.items()
        if v["status_reader"] == "documented" and not v["filed_reasons"]
    ]
    return {
        "role": "Grund laut Modell" if unconfirmed else "Grund (direkt)",
        "status": "Grund laut Modell genannt" if no_reason else "Grund genannt",
    }


def main(paths: list[str]) -> None:
    reading, answers, approvals, state = (
        json.loads(Path(p).read_text(encoding="utf-8")) for p in paths
    )
    a, b = part_a(reading, answers), part_b(reading, approvals, state)
    result = {"part_a": a, "part_b": b, "labels": labels(a, b)}
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:5])
