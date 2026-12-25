"""Does the oracle see a wrong answer? The spoils of sessions 46 and 47 by import, and those of sheet 48b.

    python3 <this file> <answers.json> <store.db>

Each line names what was spoiled and what the oracle said of it; the run fails where it said nothing. Standard library only.
"""

from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import oracle  # this folder's: session 47's script asks for its own under the same name and gets this one

SPEC = importlib.util.spec_from_file_location("mutate_session_47", Path(__file__).resolve().parents[2] / "2026-12-25-short-answers" / "scripts" / "mutate.py")
session_47 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(session_47)
SHEET = oracle.load("erwartet-48b.json")["sheet"]
QUESTIONS = {q["id"]: q for q in oracle.load("fragen-48b.json")["questions"]}


def of(answer: dict, row_id: str) -> dict:
    """The card of one row of the sheet."""
    return next(e for b in answer["positions"] for e in b["elements"] if e.get("approval") == f"{SHEET}:{row_id}")


def exchanged(answer: dict) -> None:
    elements = answer["positions"][0]["elements"]
    i, j = (elements.index(of(answer, f"{q}-6500.56")) for q in ("Q1", "Q2"))
    elements[i], elements[j] = elements[j], elements[i]


def without_the_footnote(answer: dict) -> None:
    card, text = of(answer, "Q16-1374.00"), QUESTIONS["Q16"]["satz"][0]
    card.update(text=card["text"].removesuffix(f" {text}"), segments=card["segments"][:1], sources=card["sources"][:1])


def refused(answer: dict) -> None:
    card = copy.deepcopy(of(answer, "Q1-6500.56"))
    answer["positions"][0]["elements"].insert(4, card | {"text": QUESTIONS["Q4"]["satz"][0], "approval": f"{SHEET}:Q4-6500.56"})


def at_6500_53(answer: dict) -> None:
    """The sentence of the neighbour with the similar wording."""
    elements = answer["positions"][0]["elements"]
    card = copy.deepcopy(next(e for e in elements if e["kind"] == "commentary"))
    elements.insert(elements.index(next(e for e in elements if e.get("role") == "inkrafttreten")), card | {
        "role": "beschreibung", "role_heading": "So beschreibt der Kommentar die Änderung", "text": QUESTIONS["Q1"]["satz"][0], "approval": f"{SHEET}:Q1-6500.53"})


SPOILED = {
    "one of the two new sentences left out": ("6500.56", lambda a: session_47.drop(a, approval=f"{SHEET}:Q2-6500.56")),
    "a new sentence at a position footnote 1 does not list": ("6500.53", at_6500_53),
    "two descriptions exchanged": ("6500.56", exchanged),
    "one word of a new sentence": ("6299.61", lambda a: of(a, "Q1-6299.61").update(text=of(a, "Q1-6299.61")["text"].replace("Wunsch", "Antrag"))),
    "a sentence he refused": ("6500.56", refused),
    "the quote without its footnote": ("1374.00", without_the_footnote),
    "the place of the footnote left out": ("1374.00", lambda a: of(a, "Q16-1374.00")["sources"].pop()),
    "the footnote's place on another page": ("1374.00", lambda a: of(a, "Q16-1374.00")["sources"][1].update(page=4)),
    "what follows under another heading": ("4707.10", lambda a: of(a, "Q13-4707.10").update(role="grund", role_heading="Grund der Änderung")),
    "another count of the sheet": ("6500.56", lambda a: a["positions"][0]["check"]["counts"].update(found=8, shown=8)),
}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    session_47.oracle = oracle
    session_47.SPOILED = {**session_47.SPOILED, **SPOILED}
    raise SystemExit(session_47.main(sys.argv[1:]))
