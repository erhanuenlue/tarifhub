"""The ten answers that must not change, in the eight shapes of session 46, before and after.

    python <this file> capture <folder>            two files: the six prepared answers, and 1013.00, 1281.10, 1288.00, 1744.00
    python <this file> compare <before> <after>    each shape byte for byte; fails at the first one that differs

The recorder is six_answers.py of 24 December 2026, used as it is: both revisions, «Agent» and «Modell ordnet» without a
model and with a scripted stand-in, and twice from the committed test inputs. For the four others those inputs are
evidence_changed.json. No model, key or network is used. Run it from the root of the checkout to record, with the
commentary venv, TARIFHUB_ANALYST_STORE_URL and TARIFHUB_DB_URL set to a copy of the stored comparison.
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path

sys.path[:0] = [str(Path.cwd() / "docs/evidence/2026-12-24-all-changed-positions/scripts"), str(Path.cwd() / "tools/commentary_rag")]

import six_answers  # noqa: E402

FOUR = [["1013.00"], ["1281.10"], ["1288.00"], ["1744.00"]]


def capture(folder: Path) -> int:
    """Both files, from the checkout the script is run in."""
    folder.mkdir(parents=True, exist_ok=True)
    six_answers.capture(folder / "six.json")
    import test_all_changed_positions as recorded  # noqa: PLC0415 - the committed test inputs of every other position

    inputs = types.ModuleType("test_evidence_block1")
    inputs.answer = lambda asked, grants: recorded.answer(*asked, approvals=grants)
    sys.modules["test_evidence_block1"] = inputs
    six_answers.SIX = FOUR
    return six_answers.capture(folder / "four.json")


def compare(before: Path, after: Path) -> int:
    """Every shape of every answer as its JSON text."""
    differ, same = [], 0
    for name in ("six.json", "four.json"):
        old, new = (json.loads((folder / name).read_text(encoding="utf-8")) for folder in (before, after))
        if {s: list(v) for s, v in old.items()} != {s: list(v) for s, v in new.items()} or len(old) != 8:
            raise SystemExit(f"{name}: the two recordings do not hold the same eight shapes and questions")
        for shape, answers in old.items():
            for question, body in answers.items():
                if six_answers._dump(body) == six_answers._dump(new[shape][question]):
                    same += 1
                else:
                    differ.append(f"{question}, {shape}: {six_answers._differences(body, new[shape][question])[:2]}")
    print(json.dumps({"equal byte for byte": same, "of": same + len(differ), "differ": differ[:5]}, ensure_ascii=False, indent=1))
    return 1 if differ else 0


if __name__ == "__main__":
    command, *names = sys.argv[1:] or [""]
    if command == "capture" and len(names) == 1:
        raise SystemExit(capture(Path(names[0])))
    if command == "compare" and len(names) == 2:
        raise SystemExit(compare(Path(names[0]), Path(names[1])))
    print(__doc__)
    raise SystemExit(2)
