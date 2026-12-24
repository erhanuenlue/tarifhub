"""Which questions of a list may be asked, before any model is asked.

    python protect.py <file with the list> <file for the questions that pass>

A question is a selection of positions, asked as the comparison path asks it. It passes when the prepared
comparison holds a brief of each position and the repository's own reader of the frozen split lets every
passage it is supplied with, and every passage its search could reach, be read for development
(``judge_questions.supplied`` and ``permitted``). What cannot be decided fails. Printed is how many pass and
how many do not, never which or why.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools/commentary_rag"))
COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"


def questions(text: str) -> list[list[str]]:
    """The selections of a list such as ``1006.00; 1012.00+1745.00``, each once, in its order."""
    listed = [tuple(q.strip().split("+")) for q in text.replace("\n", " ").split(";") if q.strip()]
    if len(set(listed)) != len(listed):
        raise SystemExit("a question stands twice")
    return [list(q) for q in listed]


def main() -> None:
    os.environ["TARIFHUB_ANALYST_VERIFIER"] = "off"  # no model is asked here
    os.environ["TARIFHUB_ANALYST_SECOND_CHECK"] = "baseline"
    import judge_questions as jq  # noqa: PLC0415 - needs the store of the environment

    held = jq.records()
    reachable = jq.permitted(list(held.values()))
    asked = questions(Path(sys.argv[1]).read_text(encoding="utf-8"))
    passed = []
    for codes in asked:
        try:
            given = jq.supplied(codes, COMPARISON)
            ok = reachable and jq.permitted([held[pid] for pid in given])
        except Exception:  # noqa: BLE001 - undecided is dropped
            ok = False
        if ok:
            passed.append(codes)
    Path(sys.argv[2]).write_text(json.dumps(passed) + "\n", encoding="utf-8")
    print(f"pass {len(passed)}, fail {len(asked) - len(passed)}")


if __name__ == "__main__":
    main()
