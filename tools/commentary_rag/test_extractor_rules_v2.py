"""Offline tests for the corrected span rules E and R (dataset V2).

The rules were written from the 28 rows Erhan judged on 2026-12-20 and from nothing else. The first
two tests hold them against those rows, read from the hand-check page; the others show each rule on
an invented sentence.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractor_dataset_v2 as v2
import extractor_rules_v2 as rules


def test_the_hand_check_page_gives_28_rows_and_23_changes() -> None:
    rows = v2.read_hand_check()
    assert len(rows) == 28
    assert sum(r.changed for r in rows) == 23
    assert sum(r.verdict == "richtig" for r in rows) == 15
    assert sum(r.verdict == "korrigieren" for r in rows) == 13
    assert all(
        (r.beleg is not None) == r.changed and (r.changed or r.begruendung is None)
        for r in rows
    )


def test_rule_e_meets_22_of_the_23_judged_changes() -> None:
    """The 23rd is out of reach: one sentence holds two different spans for the same heading."""

    missed = [
        r.zeile
        for r in v2.read_hand_check()
        if r.changed and rules.evidence_span(r.sentence, r.position) != r.beleg
    ]
    assert missed == [111]


def test_rule_r_meets_all_23_judged_changes() -> None:
    assert [
        r.zeile
        for r in v2.read_hand_check()
        if r.changed and rules.reason_span(r.sentence) != r.begruendung
    ] == []


@pytest.mark.parametrize(
    ("sentence", "code", "expected"),
    [
        # an enumeration, a condition and an added restriction belong to the statement
        (
            "Die Rubrik der Positionen 1234.56, 1234.57 und 1234.58 wird angepasst.",
            "1234.57",
            "Die Rubrik der Positionen 1234.56, 1234.57 und 1234.58 wird angepasst.",
        ),
        (
            "Die Kosten werden übernommen, wenn die Position 1234.56 verrechnet wird.",
            "1234.56",
            "Die Kosten werden übernommen, wenn die Position 1234.56 verrechnet wird.",
        ),
        (
            "Die Position 1234.56 bleibt verrechenbar, jedoch nur bei Kindern, die nüchtern sind.",
            "1234.56",
            "Die Position 1234.56 bleibt verrechenbar, jedoch nur bei Kindern, die nüchtern sind.",
        ),
        # a reason clause is no evidence, before or after the statement
        (
            "Die Position 1234.56 wird gestrichen, weil sie veraltet ist.",
            "1234.56",
            "Die Position 1234.56 wird gestrichen",
        ),
        (
            "Da das Verfahren, das niemand mehr braucht, veraltet ist, wird 1234.56 gestrichen.",
            "1234.56",
            "wird 1234.56 gestrichen.",
        ),
        # unless it alone names the position
        (
            "Um Fehler bei 1234.56 zu verhindern, wird der Tarif angepasst.",
            "1234.56",
            "Um Fehler bei 1234.56 zu verhindern, wird der Tarif angepasst.",
        ),
        # a reported decision starts at its dass clause
        (
            "Das Amt hat entschieden, dass die Position 1234.56 neu aufgenommen wird.",
            "1234.56",
            "dass die Position 1234.56 neu aufgenommen wird.",
        ),
        # a side remark, a second statement and a semicolon end it
        (
            "Die Position 1234.56 wird gestrichen, wobei eine Frist gilt.",
            "1234.56",
            "Die Position 1234.56 wird gestrichen",
        ),
        (
            "Die Position 1234.56 wird gestrichen, und die Position 1234.57 wird ergänzt.",
            "1234.57",
            "die Position 1234.57 wird ergänzt.",
        ),
        (
            "Die Position 1234.56 wird gestrichen; die Position 1234.57 bleibt.",
            "1234.56",
            "Die Position 1234.56 wird gestrichen",
        ),
        # headings: with a colon to the end of the title, else through the first statement
        (
            "2.1 Positionen 1234.56, 1234.57 «Name, lang»: Verlängerung der Frist Die Frist endet.",
            "1234.57",
            "2.1 Positionen 1234.56, 1234.57 «Name, lang»: Verlängerung der Frist",
        ),
        (
            "2.1 Position 1234.56: Neue Frist Heute gilt eine Frist, wobei sie bald endet.",
            "1234.56",
            "2.1 Position 1234.56: Neue Frist Heute gilt eine Frist",
        ),
        (
            "2.1 Position 1234.56 «Name» Die Fassung, auf die sie sich bezieht, wurde ersetzt.",
            "1234.56",
            "2.1 Position 1234.56 «Name» Die Fassung, auf die sie sich bezieht, wurde ersetzt.",
        ),
        (
            "2.1 Neue Position 1234.56 «Name» Der Test misst einen Stoff, der im Blut vorkommt.",
            "1234.56",
            "2.1 Neue Position 1234.56 «Name» Der Test misst einen Stoff",
        ),
        # a position only the text after the title names is read in that text
        (
            "2.1 Position 1234.56: Neue Frist Die Position 1234.57 wird gestrichen, da sie fehlt.",
            "1234.57",
            "Die Position 1234.57 wird gestrichen",
        ),
        # a heading that lists several changes: the changes that name the position
        (
            "2.5 Ergänzung der Positionen 1234.56, 1234.57, Korrektur der Position 1234.57 «A» "
            "und Streichung der Positionen 1234.58, 1234.59 aus dem Kapitel.",
            "1234.57",
            "Ergänzung der Positionen 1234.56, 1234.57, Korrektur der Position 1234.57 «A»",
        ),
        (
            "2.5 Ergänzung der Positionen 1234.56, 1234.57, Korrektur der Position 1234.57 «A» "
            "und Streichung der Positionen 1234.58, 1234.59 aus dem Kapitel.",
            "1234.58",
            "Streichung der Positionen 1234.58, 1234.59 aus dem Kapitel.",
        ),
        # a list: the line above it through the point that names the position
        (
            "Die Position 1234.56 ändert wie folgt: - Sie gilt neu mit 1234.57, und - Sie endet.",
            "1234.56",
            "Die Position 1234.56 ändert wie folgt: - Sie gilt neu mit 1234.57",
        ),
        (
            "Es ändert Folgendes: - Eine Frist gilt, und - Die Position 1234.57 entfällt.",
            "1234.57",
            "Es ändert Folgendes: - Eine Frist gilt, und - Die Position 1234.57 entfällt.",
        ),
    ],
)
def test_evidence_rule(sentence: str, code: str, expected: str) -> None:
    assert sentence[slice(*rules.evidence_span(sentence, code))] == expected


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        (
            "Die Position 1234.56 wird gestrichen, weil sie veraltet ist.",
            "weil sie veraltet ist.",
        ),
        # a clause that depends on the reason belongs to it
        (
            "Da es um einen Stoff geht, der selten ist, wird 1234.56 angepasst.",
            "Da es um einen Stoff geht, der selten ist",
        ),
        (
            "Die Position 1234.56 entfällt, da das Verfahren, das alt ist, niemandem nützt.",
            "da das Verfahren, das alt ist, niemandem nützt.",
        ),
        (
            "Die Position 1234.56 entfällt, da sie alt ist, und 1234.57 wird ergänzt.",
            "da sie alt ist",
        ),
        # a phrase or a predicate keeps its own clause, as in rule R of V1
        (
            "Aufgrund neuer Leitlinien wird 1234.56 angepasst, sofern nichts dagegen spricht.",
            "Aufgrund neuer Leitlinien wird 1234.56 angepasst",
        ),
        ("Die Position 1234.56 ist veraltet.", "Die Position 1234.56 ist veraltet."),
        ("Das Labor verrechnet 1234.56 deshalb nur einmal pro Tag.", None),
        ("Der Tarif von 1234.56 wird um 5 TP gesenkt.", None),
    ],
)
def test_reason_rule(sentence: str, expected: str | None) -> None:
    span = rules.reason_span(sentence)
    assert (sentence[slice(*span)] if span else None) == expected


def test_the_rules_name_no_sentence_position_or_row() -> None:
    """General rules only: the module's code holds no position code and no sentence ID."""

    source = Path(rules.__file__).read_text(encoding="utf-8")
    assert rules.ce.mentions(source) == []
    assert "/p" not in source and "zeile" not in source.lower()
