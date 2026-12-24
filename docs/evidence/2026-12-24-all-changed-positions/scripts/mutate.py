"""Does the oracle see a wrong answer? Spoil a recorded answer in one place at a time and ask it.

    python3 <this file> <answers.json> <store.db>

Each line names what was spoiled and what the oracle said of it; the run fails where it said nothing. Standard library only.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import oracle


def card(answer: dict, **wanted) -> dict:
    """The first element of the answer that has these values."""
    return next(e for b in answer["positions"] for e in b["elements"] if all(e.get(k) == v for k, v in wanted.items()))


def drop(answer: dict, **wanted) -> None:
    for b in answer["positions"]:
        b["elements"] = [e for e in b["elements"] if not all(e.get(k) == v for k, v in wanted.items())]


SPOILED = {
    "a tariff": ("1718.10", lambda a: card(a, kind="value").update(to_value="7.4")),
    "an unchanged tariff": ("6203.56", lambda a: card(a, kind="value").update(from_value="193.6")),
    "the page of a tariff": ("1718.10", lambda a: card(a, kind="value")["sources"][0].update(page=17)),
    "a new position called changed": ("1779.00", lambda a: card(a, kind="new").update(state="geändert")),
    "one letter of a wording": ("6107.35", lambda a: card(a, kind="text").update(to_text=card(a, kind="text")["to_text"].replace("811.11", "811.12"))),
    "a cell": ("6107.35", lambda a: card(a, kind="text").update(to_cell="I1033")),
    "a text change left out": ("6299.61", lambda a: drop(a, kind="text", column="Limitationen")),
    "one word of a sentence": ("1779.00", lambda a: card(a, role="grund").update(text=card(a, role="grund")["text"].replace("entschieden", "beantragt"))),
    "a sentence left out": ("1006.00", lambda a: drop(a, role="beschreibung")),
    "a sentence of another position": ("6203.56", lambda a: a["positions"][0]["elements"].insert(2, copy.deepcopy(card(a, role="grund")) | {"approval": "x:F06-6203.60"})),
    "a description as a reason": ("1777.00", lambda a: card(a, role="beschreibung").update(role="grund", role_heading="Grund der Änderung")),
    "the change a sentence belongs to": ("6299.61", lambda a: card(a, role="grund").update(about="Betrifft die Spalte «Limitationen».")),
    "the page of a sentence": ("6203.56", lambda a: card(a, role="grund")["sources"][0].update(page=5)),
    "the other printing of a date": ("6203.56", lambda a: card(a, role="inkrafttreten")["sources"][0].update(occurrence=0)),
    "the kind of a link": ("6203.56", lambda a: card(a, role="grund")["bridges"][0].update(kind="a")),
    "the place of a link": ("6203.56", lambda a: card(a, role="grund")["bridges"][0]["sources"][1].update(find=["6203.57"])),
    "a missing dot line": ("1718.10", lambda a: card(a, role="beschreibung").update(text=card(a, role="beschreibung")["text"].replace("…\n", ""))),
    "the wording of a notice": ("1762.00", lambda a: card(a, code="not_named").update(text="Der Kommentar nennt diese Position nicht.")),
    "the note of the other group": ("6299.61", lambda a: card(a, code="amendment_prints_old").update(
        text="Der Fehler stand nur in der Excel-Datei der Analysenliste. Im PDF per 1. Januar 2026 steht bereits SR 811.11.")),
    "a file of a note": ("6299.61", lambda a: card(a, code="amendment_prints_old")["sources"].pop(0)),
    "the page of a note's file": ("6206.55", lambda a: card(a, code="workbook_only")["sources"][1].update(page=671)),
    "a notice without its place": ("1013.00", lambda a: card(a, code="described_only").update(sources=[])),
    "a reason said to be missing": ("6203.56", lambda a: a["positions"][0]["elements"].append(
        {"kind": "notice", "code": "no_reason", "text": "Kein freigegebener Grund vorhanden", "column": None})),
    "a number at the top": ("1718.10", lambda a: a["overview"]["statements"][0].update(text=a["overview"]["statements"][0]["text"].replace("7.3", "7.2"))),
    "a date at the top": ("6203.56", lambda a: a["overview"]["statements"][1].update(text=a["overview"]["statements"][1]["text"].replace("1. Juli", "1. August"))),
}


def main(argv: list[str]) -> int:
    """Spoil, ask, print."""
    answers = json.loads(Path(argv[0]).read_text(encoding="utf-8"))["answers"]
    o = oracle.Oracle(Path(argv[1]))
    missed = 0
    for name, (question, spoil) in SPOILED.items():
        answer = copy.deepcopy(answers[question])
        spoil(answer)
        try:
            problems = oracle.Checked(o, question, answer).run().problems
        except (KeyError, IndexError, ValueError, StopIteration) as exc:
            problems = [f"cannot be read: {type(exc).__name__} {exc}"]
        missed += not problems
        print(f"{'seen  ' if problems else 'MISSED'} {name} ({question}): {problems[0][:150] if problems else ''}")
    print(f"{len(SPOILED) - missed} of {len(SPOILED)} seen")
    return 1 if missed else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
