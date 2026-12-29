"""Described afterwards: the counted questions in two groups, by the export alone. Counts only, no test.

    python3 docs/evidence/2026-12-29-context-search/afterwards.py          # exit 1 if afterwards.json differs
    python3 docs/evidence/2026-12-29-context-search/afterwards.py write    # writes afterwards.json

Decided after the sheet was complete and before any arm had ranked its questions, so it is not in rule.md. It reads the stored
rankings, the export and places.json, takes the number of a question from score.py and changes nothing there.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from score import MEASURED, PLACES, ROOT, against, counts, describe, read_until, selections

HERE = Path(__file__).resolve().parent


def spans(chosen: list[str]) -> bool:
    """Whether a selection holds sentences (edition/section/sentence) from more than one edition."""
    return len({sentence.split("/")[0] for sentence in chosen}) > 1


def described(rankings: dict, export: dict, places: dict) -> dict:
    """Both groups with their counts, and where they differ from the kind «verlauf»."""
    tasks = {qid: task for qid, task in export["tasks"].items() if counts(task)}
    several = [qid for qid, task in tasks.items() if all(map(spans, selections(task)))]
    one = [qid for qid in tasks if qid not in several]
    numbers: dict[str, dict[str, int]] = {arm: {} for arm in MEASURED}
    for row in rankings["rows"]:
        if row["question"] in tasks and row["arm"] in numbers:
            needed = [[places[sentence] for sentence in chosen] for chosen in selections(tasks[row["question"]])]
            numbers[row["arm"]][row["question"]] = read_until([rankings["passages"][n] for n in row["ranking"]], needed)

    def group(ids: list[str]) -> dict:
        return {
            "questions": len(ids),
            "arms": {arm: describe(numbers[arm], ids) for arm in MEASURED},
            "K_against_T": against(numbers["T"], numbers["K"], ids),
            "K_against_U": against(numbers["U"], numbers["K"], ids),
        }

    return {
        "schema": "context-search-afterwards/1",
        "needs_several_editions": group(several),
        "one_edition_is_enough": group(one) | {"with_a_selection_across_editions_too": [q for q in one if any(map(spans, selections(tasks[q])))]},
        "differs_from_kind_verlauf": {
            "several_editions_but_another_kind": [q for q in several if tasks[q]["art"] != "verlauf"],
            "verlauf_but_one_edition_is_enough": [q for q in one if tasks[q]["art"] == "verlauf"],
        },
    }


def main(write: bool) -> None:
    read = {name: json.loads(path.read_text(encoding="utf-8")) for name, path in {"rankings": HERE / "rankings.json", "export": HERE / "export.json", "places": ROOT / PLACES}.items()}
    text = json.dumps(described(**read), ensure_ascii=False, indent=1) + "\n"
    if write:
        (HERE / "afterwards.json").write_text(text, encoding="utf-8")
    elif (HERE / "afterwards.json").read_text(encoding="utf-8") != text:
        raise SystemExit("afterwards.json differs")
    print(text, end="")


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["write"]):
        raise SystemExit(__doc__)
    main(sys.argv[1:] == ["write"])
