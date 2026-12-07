"""Offline tests of the OCR comparison scorer (tools/commentary_rag/ocr_compare/ocr_scoring.py).

The scorer is pure: it reads a tool's normalised output (text lines, table rows, the strings the
tool marks as struck through, and boxes) and scores it against the gold a page spec supplies (the
position code and its old and new tax points, as printed strings). No parser runs here.
"""

from __future__ import annotations

import pytest
from ocr_scoring import Gold, cer_token, codes_in, has_token, score

GOLD = Gold(code="4700.00", old="21.6", new="16.6")
REFERENCE_BOX = [41.6, 81.0, 72.5, 89.5]  # where the native text layer puts 4700.00


def output(lines=(), tables=None, struck=None, boxes=None):
    return {"lines": list(lines), "tables": tables, "struck": struck, "boxes": boxes}


def test_a_value_matches_only_as_the_exact_printed_string():
    assert has_token("4700.00 21.6 16.6", "21.6")
    assert not has_token("121.6", "21.6")  # a longer number is not the value
    assert not has_token("21.65", "21.6")
    assert not has_token("21,6", "21.6")  # a decimal comma is a different string
    assert not has_token("TP 9", "9.0")  # 9.0 is printed with its decimal, 9 is not it
    assert has_token(
        "~~21.6~~ 16.6", "21.6"
    )  # markup around the value does not hide it
    assert has_token(
        "Wert 21.6.", "21.6"
    )  # a full stop after the value ends the number


def test_codes_are_the_four_and_two_digit_position_numbers():
    assert codes_in("Pos. Nr. 4700.00 und 1368.00; Seite 25; 21.6") == [
        "1368.00",
        "4700.00",
    ]


def test_cer_is_the_edit_distance_to_the_closest_substring_over_the_gold_length():
    assert cer_token("Pos 4700.00 TP", "4700.00") == 0.0
    assert cer_token("TP 21,6 16,6", "21.6") == pytest.approx(0.25)
    assert cer_token("4700.0O", "4700.00") == pytest.approx(1 / 7)
    assert cer_token("", "21.6") == 1.0  # nothing read: every character missing


def test_a_text_line_with_code_and_both_values_counts_as_the_row_but_not_as_a_strike():
    got = score(output(["4700.00     21.6 16.6   Auftragstaxe   CHIGM"]), GOLD)
    assert got["code_found"] is True
    assert got["tp_exact"] == {"old": True, "new": True}
    assert got["row"] == {"table": None, "line": True}
    assert got["strike"]["capable"] is False
    assert got["strike"]["detected"] is False
    assert got["association"] == "order-only"
    assert got["needs_review"] is True
    assert "strike-through not marked" in got["review_reasons"]


def test_values_on_other_lines_are_found_but_not_in_the_row():
    got = score(output(["4700.00 Auftragstaxe", "21.6", "16.6"]), GOLD)
    assert got["tp_exact"] == {"old": True, "new": True}
    assert got["row"]["line"] is False
    assert got["association"] == "not-in-row"


def test_a_table_row_holding_code_and_values_counts_as_table_structure():
    table = {
        "rows": [
            ["Pos. Nr.", "TP", "Bezeichnung"],
            ["4700.00", "21.6 16.6", "Auftragstaxe"],
        ]
    }
    got = score(output(["Pos. Nr. TP"], tables=[table], struck=[]), GOLD)
    assert got["row"] == {"table": True, "line": False}
    assert got["association"] == "order-only"


def test_a_table_that_splits_code_and_values_into_two_rows_fails_the_row_check():
    table = {"rows": [["4700.00", "", "Auftragstaxe"], ["", "21.6 16.6", ""]]}
    got = score(output(tables=[table]), GOLD)
    assert got["row"]["table"] is False


def test_a_strike_counts_only_when_the_output_marks_the_old_value():
    got = score(output(["4700.00 ~~21.6~~ 16.6"], struck=["21.6"]), GOLD)
    assert got["strike"] == {
        "capable": True,
        "marked": ["21.6"],
        "old_marked": True,
        "new_marked": False,
        "detected": True,
    }
    assert got["association"] == "strike-marked"
    assert got["review_reasons"] == [
        "no citation box"
    ]  # the strike alone does not resolve it
    box = [{"text": "4700.00", "bbox": [42.0, 81.5, 72.0, 89.0], "level": "word"}]
    got = score(
        output(["4700.00 ~~21.6~~ 16.6"], struck=["21.6"], boxes=box),
        GOLD,
        REFERENCE_BOX,
    )
    assert got["needs_review"] is False


def test_a_strike_on_the_new_value_is_a_wrong_association():
    got = score(output(["4700.00 21.6 ~~16.6~~"], struck=["16.6"]), GOLD)
    assert got["strike"]["detected"] is False
    assert got["association"] == "wrong-mark"
    assert got["needs_review"] is True


def test_values_in_reverse_order_without_a_mark_are_reversed():
    got = score(output(["4700.00 16.6 21.6"], struck=[]), GOLD)
    assert got["association"] == "reversed"


def test_missing_values_are_reported_for_review_and_score_as_missing():
    got = score(output(["4700.00 Auftragstaxe"]), GOLD)
    assert got["tp_exact"] == {"old": False, "new": False}
    assert got["association"] == "missing"
    assert {"old value missing", "new value missing"} <= set(got["review_reasons"])


def test_nothing_read_scores_code_missing_and_full_cer():
    got = score(output(), GOLD)
    assert got["code_found"] is False
    assert got["codes_found"] == []
    assert got["cer_gold_tokens"] == {"code": 1.0, "old": 1.0, "new": 1.0, "mean": 1.0}


def test_the_citation_box_must_overlap_the_codes_place_on_the_page():
    near = [{"text": "4700.00", "bbox": [42.0, 81.5, 72.0, 89.0], "level": "word"}]
    got = score(
        output(["4700.00 21.6 16.6"], boxes=near), GOLD, reference_box=REFERENCE_BOX
    )
    assert got["citation"] == {
        "bbox": near[0]["bbox"],
        "level": "word",
        "overlaps_reference": True,
    }
    far = [
        {
            "text": "4700.00 21.6 16.6",
            "bbox": [300.0, 500.0, 400.0, 520.0],
            "level": "cell",
        }
    ]
    got = score(
        output(["4700.00 21.6 16.6"], boxes=far), GOLD, reference_box=REFERENCE_BOX
    )
    assert got["citation"]["overlaps_reference"] is False
    assert "citation box not on the code" in got["review_reasons"]


def test_without_boxes_there_is_no_citation():
    got = score(output(["4700.00 ~~21.6~~ 16.6"], struck=["21.6"]), GOLD, REFERENCE_BOX)
    assert got["citation"] is None
    assert "no citation box" in got["review_reasons"]


@pytest.mark.parametrize(
    ("code", "old", "new"),
    [("4700", "21.6", "16.6"), ("4700.00", 21.6, "16.6"), ("4700.00", "21.6", "16,6")],
)
def test_gold_must_be_printed_strings(code, old, new):
    with pytest.raises(ValueError):
        Gold(code=code, old=old, new=new)
