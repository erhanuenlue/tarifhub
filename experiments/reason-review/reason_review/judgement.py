"""The sheet Erhan fills in: what an export must look like, and the reason sentences it holds.

    python -m reason_review.judgement export.json      says how many changes of each group are judged, nothing else
"""

import json
import sys
from collections import Counter
from functools import cache
from pathlib import Path

from . import cases, config


def load(path: Path) -> dict[str, dict]:
    """The tasks of an export, or a plain message why it is not one of this experiment."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise SystemExit(f"STOP: {Path(path).name} is no readable JSON") from None
    if not isinstance(data, dict):
        raise SystemExit(f"STOP: {Path(path).name} is no export of the sheet")
    for field, wanted in (
        ("schema", "reason-review-answers/1"),
        ("sheet", config.SHEET),
        ("cases_sha256", config.CASES_SHA256),
    ):
        if data.get(field) != wanted:
            raise SystemExit(f"STOP: {field} is {data.get(field)!r}, expected {wanted!r}")
    if not isinstance(data.get("tasks"), dict):
        raise SystemExit("STOP: the export holds no tasks")
    for change_id, task in data["tasks"].items():
        if change_id not in cases.changes():
            raise SystemExit(f"STOP: unknown change {change_id!r}")
        if not isinstance(task, dict) or not isinstance(task.get("grund"), list):
            raise SystemExit(f"STOP: {change_id} holds no list of reason sentences")
        if unknown := [s for s in task["grund"] if s not in cases.sids(change_id)]:
            raise SystemExit(f"STOP: {change_id} names an unknown sentence: {unknown[0]!r}")
        for field in ("gelesen", "nicht_entscheidbar"):
            if not isinstance(task.get(field), bool):
                raise SystemExit(f"STOP: {change_id} does not say whether it is «{field}»")
    return data["tasks"]


@cache
def known() -> dict[str, list[str]]:
    """The ten changes judged on 24 December 2026: change to reason sentences."""
    tasks = json.loads(config.KNOWN_JUDGEMENT.read_text(encoding="utf-8"))["tasks"]
    return {change_id: task["grund"] for change_id, task in tasks.items()}


def reasons(tasks: dict[str, dict], group: str) -> dict[str, list[str]]:
    """Change to reason sentences for one group: read, decidable and, in learn, with the ten known ones."""
    judged = {i: t["grund"] for i, t in tasks.items() if t["gelesen"] and not t["nicht_entscheidbar"]}
    return {i: (known() | judged)[i] for i, c in cases.changes().items() if c["group"] == group and i in known() | judged}


def main(path: str) -> None:
    tasks = load(Path(path))
    total = Counter(change["group"] for change in cases.changes().values())
    for group in ("learn", "select", "untouched"):
        print(f"{group}: {len(reasons(tasks, group))} of {total[group]} judged")


if __name__ == "__main__":
    main(sys.argv[1])
