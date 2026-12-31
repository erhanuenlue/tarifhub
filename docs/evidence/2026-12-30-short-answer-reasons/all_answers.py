"""Every answer the short answer can be cut from, built offline: the 170 positions as test_all_changed_positions.py builds them, and
the six prepared questions as recorded. Counts what each holds by role and by the names in list points, without the console's code.

  scripts/analyst python docs/evidence/2026-12-30-short-answer-reasons/all_answers.py <file>

The console's own rule is held to the same file by its unit test:

  cd apps/tarifguard && ALL_ANSWERS=<file> npx vitest run tests/unit/ai-answer.test.ts
"""

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/commentary_rag"))
import test_all_changed_positions as built  # noqa: E402

RECORDED = ROOT / "apps/tarifguard/tests/fixtures/evidence"
SIX = ("pair-a", "pair-b", "4700.00", "1368.00", "1012.00", "1745.00")


def cards(answer):
    blocks = [*answer["positions"], *([answer["pair"]] if answer["pair"] else [])]
    return [e for b in blocks for e in b["elements"] if e["kind"] == "commentary"]


def names_position(card, position):
    """Only a direct number or the approved name in a point counts, never the introduction or neighbouring text."""
    if card["role"] != "grund":
        return False
    points = card["text"].split(" • ")[1:]
    for bridge in card["bridges"]:
        if bridge["position"] != position or bridge["kind"] not in {"a", "c"}:
            continue
        name = position if bridge["kind"] == "a" else (bridge["text"] or "").strip()
        if name and any(name in point for point in points):
            return True
    return False


def headline(answer):
    said = answer["overview"]["statements"]
    return next((s for s in said if s["form"] == "offset"), None) or next((s for s in said if s["form"] != "value_unchanged"), said[0])


def main(out):
    answers = {p: json.loads(built.answer(p).model_dump_json(by_alias=True)) for p in built.POSITIONS}
    answers |= {n: json.loads((RECORDED / f"real-{n}.json").read_text("utf-8"))[0] for n in SIX}
    pathlib.Path(out).write_text(json.dumps(answers, ensure_ascii=False), "utf-8")
    counts = {"positions": 0, "reason": 0, "description": 0, "neither": [], "headline_rests_on_reason": [], "headline_rests_on_date": 0, "reason_list_naming_position": []}
    for name, answer in sorted(answers.items()):
        if name.startswith("pair"):
            continue
        own, ground = {c["role"] for c in cards(answer)}, headline(answer)["approvals"]
        rests = {c["role"] for c in cards(answer) if c["approval"] in ground}
        counts["positions"] += 1
        if "grund" in own:
            counts["reason"] += 1
        elif "beschreibung" in own:
            counts["description"] += 1
        else:
            counts["neither"].append(name)
        if rests & {"grund", "beschreibung", "zusammenhang"}:
            counts["headline_rests_on_reason"].append(name)
        elif "inkrafttreten" in rests:
            counts["headline_rests_on_date"] += 1
        if any(names_position(c, name) for c in cards(answer)):
            counts["reason_list_naming_position"].append(name)
    print(json.dumps(counts, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
