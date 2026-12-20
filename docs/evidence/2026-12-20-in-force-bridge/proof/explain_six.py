"""Every change of the six content hashes, explained: strip the explained changes from the branch's
recorded answers (revision 2); what remains must be byte-equal to main's.

    python explain_six.py <main>/apps/tarifguard/tests/fixtures/evidence apps/tarifguard/tests/fixtures/evidence
"""

import json
import sys
from pathlib import Path

OLD, NEW = "TEST-block1-edc1f020a919", "TEST-block1-be20388a7a58"
IN_FORCE_NOTICE = {
    "kind": "notice",
    "code": "no_in_force",
    "text": "Kein Inkrafttreten für diese Änderung freigegeben",
    "position": "4700.00",
    "column": None,
    "reference": "Fassung vom 1. Juli 2026",
}


def strip(element: dict, seen: set[str]) -> dict | None:
    """The element as main recorded it, the explained change taken out (None: drop it)."""
    if element["kind"] == "commentary":
        if element["approval"].startswith(NEW):
            element["approval"] = OLD + element["approval"][len(NEW) :]
            seen.add("A: sheet version")
        if element["approval"].endswith(":Z05"):
            # the TEST tick of Z05 stands where main had the in-force notice of 4700.00
            seen.add("A: TEST card Z05 with bridge e (in place of no_in_force)")
            return dict(IN_FORCE_NOTICE)
    if element["kind"] == "notice" and "check" in element:
        if element["check"] is not None:
            seen.add("B: notice case")
        element.pop("check")
        element.pop("check_text")
    if element["kind"] == "text" and element.pop("difference", None) is not None:
        seen.add("C: text difference")
    return element


def main(main_dir: Path, branch_dir: Path) -> int:
    failed = 0
    for selection in ["pair-a", "pair-b", "4700.00", "1368.00", "1012.00", "1745.00"]:
        before = json.loads((main_dir / f"test-{selection}.json").read_text(encoding="utf-8"))[1]
        after = json.loads((branch_dir / f"test-{selection}.json").read_text(encoding="utf-8"))[1]
        seen = {"answer_id"}
        after["answer_id"], after["created_at"] = before["answer_id"], before["created_at"]
        for block in [*after["positions"], *([after["pair"]] if after["pair"] else [])]:
            if block.pop("check", None) is not None:
                seen.add("B: check per block")
            block["elements"] = [e for e in (strip(x, seen) for x in block["elements"]) if e is not None]
        explained = after == before
        failed += not explained
        print(selection, "explained" if explained else "UNEXPLAINED", sorted(seen))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))
