"""Does the oracle see a wrong answer? Spoil a recorded answer in one place at a time and ask it.

    python3 <this file> <answers.json> <store.db>

The spoils of 24 December 2026, by import, and those of the short statements. Each line names what was spoiled and what the
oracle said of it; the run fails where it said nothing. Standard library only.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import oracle

EARLIER = Path(__file__).resolve().parents[2] / "2026-12-24-all-changed-positions" / "scripts"
SPEC = importlib.util.spec_from_file_location("mutate_24_december", EARLIER / "mutate.py")
sys.modules["oracle"] = oracle.old  # the earlier script asks for its own oracle by this name
earlier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(earlier)
sys.modules["oracle"] = oracle
card, drop = earlier.card, earlier.drop


def said(answer: dict, form: str, column: str | None = None) -> dict:
    """The statement of a form."""
    return next(s for s in answer["overview"]["statements"] if s["form"] == form and column in (None, s.get("column")))


def reword(form: str, old: str, new: str, column: str | None = None):
    """One statement says something else at one place."""
    def spoil(answer: dict) -> None:
        s = said(answer, form, column)
        if old not in s["text"]:
            raise SystemExit(f"nothing to spoil: «{old}»")
        s["text"] = s["text"].replace(old, new)
    return spoil


def gone(form: str, column: str | None = None):
    return lambda a: a["overview"]["statements"].remove(said(a, form, column))


def exchanged(answer: dict) -> None:
    s = said(answer, "reference_edition")
    s["before"], s["after"] = s["after"], s["before"]


def note_elsewhere(answer: dict) -> None:
    said(answer, "reference_edition")["note"] = said(answer, "sr_number").pop("note")


def sets(answer: dict) -> dict:
    return card(answer, kind="text", column="Kumulierbarkeit")["difference"]["sets"]


SPOILED = {
    "the wrong item in a correction": ("6299.61", reword("sr_number", "Ziffer 3", "Ziffer 2")),
    "the wrong item of a new edition": ("6203.56", reword("reference_edition", "Ziffer 2", "Ziffer 1")),
    "a condition left out": ("6206.56", reword("reference_edition", " für die Hochdurchsatz-Sequenzierung", "")),
    "a condition where there is none": ("6299.61", reword("reference_edition", "Pratiques» ab", "Pratiques» für die Hochdurchsatz-Sequenzierung ab")),
    "before and after exchanged": ("6299.61", exchanged),
    "a kept number shown as new at the top": ("1474.10", reword("position_set", "mit 1779.00", "mit 1526.00 und 1779.00", "Kumulierbarkeit")),
    "a kept number shown as new in the card": ("1474.10", lambda a: sets(a).update(added=["1526.00", "1779.00"], kept=["1525.00"])),
    "a removed number that was not": ("1777.00", lambda a: sets(a).update(removed=["1778.00"])),
    "two numbers set against each other": ("1474.10", lambda a: card(a, kind="text", column="Kumulierbarkeit")["difference"].update(
        state="runs", runs=[{"before": "1526.00", "after": "1779.00"}], sets=None)),
    "a note under the wrong statement": ("6299.61", note_elsewhere),
    "a note left out": ("6206.55", lambda a: said(a, "sr_number").pop("note")),
    "one filled cell of a new position missing": ("1779.00", lambda a: card(a, kind="new")["cells"].pop(4)),
    "a cell of a new position under another header": ("1779.00", lambda a: card(a, kind="new")["cells"][4].update(column="Probenmaterial")),
    "a condition of a new position missing": ("1779.00", gone("new_position_columns", "Bemerkungen")),
    "the limitation below the sentence on PlGF left out": ("1474.10", lambda a: card(a, form="list_text_below").pop("list_text")),
    "another text below that sentence": ("1474.10", lambda a: card(a, form="list_text_below")["list_text"].update(text="Nicht zur Bestimmung des PlGF.")),
    "the new limitation not at the top": ("1474.10", gone("position_set", "Limitationen")),
    "the line on the files left out of the editorial note": ("1653.00", lambda a: card(a, role="redaktionell").pop("note")),
    "another line of the table of contents": ("1653.00", lambda a: card(a, role="redaktionell")["note"]["sources"][0].update(find=["6.7 Rheumafaktor"])),
    "the editorial note as a description": ("1653.00", lambda a: card(a, role="redaktionell").update(role="beschreibung", role_heading=oracle.old.HEADINGS["beschreibung"])),
    "another percentage": ("1374.00", reword("percent_of_commentary", "um 10 %", "um 9.9 %")),
    "another exact result": ("1374.00", reword("percent_of_commentary", "11.79", "11.8")),
    "rounding named where nothing is rounded": ("1749.00", reword("percent_of_commentary", "18 Taxpunkte.", "18 Taxpunkte, auf eine Dezimalstelle gerundet 18.")),
    "a percentage in the table's column": ("1718.10", lambda a: card(a, role="beschreibung")["table"]["row"].__setitem__(2, "20")),
    "another limit per day": ("4707.10", reword("cumulation_limit", "maximal 13", "maximal 18")),
    "the other position of a limit": ("4707.20", reword("cumulation_limit", "mit 4707.10", "mit 4707.20")),
    "the January page of a spelling": ("6279.56", lambda a: said(a, "spelling_workbook_only")["sources"][-1].update(page=848)),
    "the title marked in the limitation": ("1762.00", lambda a: said(a, "language_workbook_only")["sources"][-1].update(occurrence=0)),
    "his refused wording": ("1762.00", reword("language_workbook_only", "Die Bedeutung bleibt gleich.", "Die Bedeutung ist dieselbe, es entsteht keine neue Berechtigung.")),
    "a computed statement not marked": ("6500.53", lambda a: said(a, "double_word").update(label=None)),
    "a cell of a statement": ("6500.53", lambda a: said(a, "double_word")["sources"][-1].update(cells=["I1266"])),
    "a correction before the substance": ("6279.56", lambda a: a["overview"]["statements"].insert(1, a["overview"]["statements"].pop(2))),
    "the general sentence beside a form": ("6203.56", lambda a: a["overview"]["statements"].append({
        **said(a, "reference_edition"), "form": "text_changed", "text": "Ab dem 1. Juli 2026 ändert sich der Text in der Spalte «Bemerkungen»."})),
    "one item of a card shown as another": ("6299.61", lambda a: card(a, kind="text", column="Limitationen")["item"].update(number="2")),
    "an item with a changed word": ("6299.61", lambda a: card(a, kind="text", column="Bemerkungen")["item"].update(
        after=card(a, kind="text", column="Bemerkungen")["item"]["after"].replace("4 bis 8", "4 bis 9"))),
    "both texts called open beside a single item": ("6206.56", lambda a: card(a, kind="text", column="Bemerkungen")["difference"].update(
        state="several", text=oracle.BOTH_OPEN)),
    "a single item named where both texts stand open": ("6204.56", lambda a: card(a, kind="text", column="Bemerkungen")["difference"].update(
        state="several_in_item", text=oracle.ONE_ITEM_OPEN)),
    "one of the two quotations left out": ("6203.56", lambda a: drop(a, approval="kurzfassung-c14d8c4e507b:P9-2-6203.56")),
}


def main(argv: list[str]) -> int:
    """Spoil, ask, print."""
    answers = json.loads(Path(argv[0]).read_text(encoding="utf-8"))["answers"]
    o, missed = oracle.Oracle(Path(argv[1])), 0
    for name, (question, spoil) in {**earlier.SPOILED, **SPOILED}.items():
        answer = copy.deepcopy(answers[question])
        try:
            spoil(answer)
        except StopIteration:  # the earlier spoils look for a note where it stood on 24 December
            note = said(answer, "sr_number")["note"]
            if "file" in name or "page" in name:
                note["sources"].pop(0) if "a file" in name else note["sources"][1].update(page=671)
            else:
                note["text"] = oracle.FILE_TEXTS["N3"]
        try:
            problems = oracle.Checked(o, question, answer).run().problems
        except (KeyError, IndexError, ValueError, StopIteration, TypeError, AttributeError) as exc:
            problems = [f"cannot be read: {type(exc).__name__} {exc}"]
        missed += not problems
        print(f"{'seen  ' if problems else 'MISSED'} {name} ({question}): {problems[0][:150] if problems else ''}")
    total = len(earlier.SPOILED) + len(SPOILED)
    print(f"{total - missed} of {total} seen")
    return 1 if missed else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
