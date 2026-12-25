"""The evidence answer (evidence_answer.py): what code builds from stored, checked evidence, and
what it never shows. The fixtures copy the stored comparison of 1 July 2026 for the two demo pairs
(public BAG documents); every expectation below is written from those sources and from the test
approvals, never read back from the object."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import typing
from pathlib import Path

import evidence_answer as ea
import pytest
from pydantic import ValidationError

JAN, JUL = "2026-01-01", "2026-07-01"
KEY = "c0df10eb" + "0" * 56
AMEND, LIST_JAN, LIST_JUL = "a" * 64, "b" * 64, "c" * 64
WB_JAN, WB_JUL, COMMENT = "e" * 64, "f" * 64, "9" * 64
URL = "https://www.bag.admin.ch/kommentar.pdf"


def anchors(position: str, pages: dict[str, int], stated: dict[str, str]) -> list[dict]:
    out = []
    for claim, kind, edition, sha in (
        ("official_amendment", "amendment_pdf", JUL, AMEND),
        ("list_pdf_from", "full_list_pdf", JAN, LIST_JAN),
        ("list_pdf_to", "full_list_pdf", JUL, LIST_JUL),
    ):
        out.append(
            {
                "position": position,
                "claim": claim,
                "edition": edition,
                "document_sha256": sha,
                "kind": kind,
                "page": pages[claim],
                "mode": "row",
                "stated": stated[claim],
                "bag_url": f"https://www.bag.admin.ch/{claim}.pdf#page={pages[claim]}",
            }
        )
    for edition, sha in ((JAN, WB_JAN), (JUL, WB_JUL)):
        out.append(
            {
                "position": position,
                "claim": "workbook",
                "edition": edition,
                "document_sha256": sha,
                "kind": "full_list_xlsx",
                "page": None,
                "mode": "cells",
                "stated": None,
            }
        )
    return out


def payload(  # noqa: PLR0913 - one brief's fields
    position, before, after, pages, *, text=None, version=5, designation="x") -> dict:
    changed = before != after
    stated = {
        "official_amendment": f"{before} -> {after}" if changed else after,
        "list_pdf_from": before,
        "list_pdf_to": after,
    }
    checks = [
        {"source": s, "edition": e, "status": "confirmed", "stated": stated[s], "page": pages[s]}
        for s, e in (("official_amendment", JUL), ("list_pdf_from", JAN), ("list_pdf_to", JUL))
    ]
    return {
        "item": {
            "bag_code": position,
            "status": "changed" if changed else "unchanged",
            "designation": designation,
            "changes": [{"field": "tax_points", "from_value": before, "to_value": after}]
            if changed
            else [],
            "tax_point_steps": [{"edition": JUL, "from_value": before, "to_value": after}]
            if changed
            else [],
            "text_changes": [text] if text else [],
            "checks": checks,
            "notes": [],
            "open_points": [],
            "coverage": [],
        },
        "anchors": anchors(position, pages, stated),
        "records": [{"edition": JAN, "tax_points": before}, {"edition": JUL, "tax_points": after}],
        "reason": {"brief_version": version, "status": "documented", "changes": []},
    }


OLD_REF = (
    'Gemäss Referenzdokument "Transfusionsmedizinische Laboruntersuchungen an Patientenproben, '
    'Empfehlungen der SVTM und der B-CH SRK", gültig ab 01.02.2022.'
)
NEW_REF = OLD_REF.replace("01.02.2022", "01.02.2026")


def bemerkungen(cell: str) -> dict:
    return {"column": "Bemerkungen", "from_cell": cell, "to_cell": cell, "from_text": OLD_REF, "to_text": NEW_REF}


def briefs() -> dict[str, dict]:
    return {
        "4700.00": payload("4700.00", "21.6", "16.6", {"official_amendment": 25, "list_pdf_from": 1377, "list_pdf_to": 1384}, designation="Auftragstaxe"),
        "1368.00": payload("1368.00", "59.4", "64.4", {"official_amendment": 11, "list_pdf_from": 320, "list_pdf_to": 320}),
        "1012.00": payload("1012.00", "15.4", "15.4", {"official_amendment": 5, "list_pdf_from": 71, "list_pdf_to": 71}, text=bemerkungen("J8")),
        "1745.00": payload("1745.00", "6.5", "6.5", {"official_amendment": 19, "list_pdf_from": 593, "list_pdf_to": 593}, text=bemerkungen("J526")),
    }


WORKBOOK = {
    (WB_JAN, "1012.00"): {"Bemerkungen": ("J8", OLD_REF), "Bezeichnung": ("D8", "ABO/RH1 (D)-Antigen, Kontrolle")},
    (WB_JUL, "1012.00"): {"Bemerkungen": ("J8", NEW_REF), "Bezeichnung": ("D8", "ABO/RH1 (D)-Antigen, Kontrolle")},
    (WB_JAN, "1745.00"): {"Bemerkungen": ("J526", OLD_REF)},
    (WB_JUL, "1745.00"): {"Bemerkungen": ("J526", NEW_REF)},
    (WB_JUL, "4700.00"): {"Bezeichnung": ("D1384", "Auftragstaxe"), "Pos.-Nr.": ("B1384", "4700")},
}


def rows(sha: str, position: str):
    return WORKBOOK.get((sha, position))


HEADING_22 = "2.2 Positionen betreffend Immunhämatologie 1012.00, 1745.00: Aktualisierung des Referenzdokumentes"
SENTENCE_22 = "Das Referenzdokument zu den Positionen 1012.00 und 1745.00 wird auf die neue seit 01.02.2026 gültige Version aktualisiert."
DATE = "Diese Änderungen treten per 1. Juli 2026 in Kraft."
LAB = "Das Labor kann pro Auftrag je einmal die Position 1368.00 zu 59.4 TP sowie die Position 4700.00 «Auftragstaxe» zu 21.6 TP verrechnen."
CUT = "Das EDI hat entschieden, den Tarif der Auftragstaxe um 5 TP zu reduzieren."
IN_FORCE = "Diese Änderung tritt per 1. Juli 2026 in Kraft."


def rec(pid: str, text: str, section: str) -> dict:
    return {
        "passage_id": pid,
        "edition": JUL,
        "page": int(pid.split("/")[1][1:]),
        "section": section,
        "text": text,
        "document_sha256": COMMENT,
        "source_url": URL,
    }


RECORDS = {
    r["passage_id"]: r
    for r in (
        rec("2026-07-01/p3/s2.2/1", f"{HEADING_22} {SENTENCE_22}", "2.2"),
        rec("2026-07-01/p4/s2.2/1", DATE, "2.2"),
        rec("2026-07-01/p4/s2.3/2", f"In der AL wird die Referenzierung angepasst. {DATE}", "2.3"),
        rec("2026-07-01/p6/s2.5/2", f"Der Antrag kam 2024. {LAB}", "2.5"),
        rec("2026-07-01/p6/s2.5/4", CUT, "2.5"),
        rec("2026-07-01/p7/s2.5/1", IN_FORCE, "2.5"),
    )
}


def seg(pid: str, text: str, occurrence: int = 0) -> dict:
    record = RECORDS[pid]
    start = record["text"].index(text)
    return {
        "document_sha256": COMMENT,
        "edition": JUL,
        "section": record["section"],
        "page": record["page"],
        "occurrence": occurrence,
        "passage_id": pid,
        "start": start,
        "end": start + len(text),
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def change(position: str, field: str) -> dict:
    return {"position": position, "field": field, "from_edition": JAN, "to_edition": JUL}


def sealed(row: dict) -> dict:
    """The row with the hash of the whole sentence its segments make (approval_sheet.read's
    ``text_sha256``)."""
    text = " ".join(RECORDS[s["passage_id"]]["text"][s["start"] : s["end"]] for s in row["segments"])
    return {**row, "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}


def approval(row_id, target, role, segments, bridges, changes) -> dict:  # noqa: PLR0913
    return sealed(
        {
            "row_id": row_id,
            "sheet": "test",
            "status": "approved",
            "comparison_key": KEY,
            "target": target,
            "role": role,
            "changes": changes,
            "segments": segments,
            "bridges": bridges,
        }
    )


WB_CELL = {"document_sha256": WB_JUL, "edition": JUL, "sheet": "Deutsch", "cell": "D1384", "position_cell": "B1384", "text": "Auftragstaxe"}
GRUND_4700 = approval(
    "Z01", ["4700.00"], "grund", [seg("2026-07-01/p6/s2.5/4", CUT)],
    [{"kind": "c", "position": "4700.00", "cell": WB_CELL}], [change("4700.00", "tax_points")],
)
IN_FORCE_1368 = approval(
    "Z02", ["1368.00"], "inkrafttreten", [seg("2026-07-01/p7/s2.5/1", IN_FORCE)],
    [{"kind": "b", "position": "1368.00", "segments": [seg("2026-07-01/p6/s2.5/2", "Position 1368.00")]}],
    [change("1368.00", "tax_points")],
)
PAIR_A = approval(
    "Z03", ["1368.00", "4700.00"], "zusammenhang", [seg("2026-07-01/p6/s2.5/2", LAB)],
    [{"kind": "a", "position": "1368.00"}, {"kind": "a", "position": "4700.00"}],
    [change("1368.00", "tax_points"), change("4700.00", "tax_points")],
)
DATE_1012 = approval(
    "Z04", ["1012.00"], "inkrafttreten", [seg("2026-07-01/p4/s2.2/1", DATE, 0)],
    [{"kind": "b", "position": "1012.00", "segments": [seg("2026-07-01/p3/s2.2/1", HEADING_22)]}],
    [change("1012.00", "text:Bemerkungen")],
)


def answer(  # noqa: PLR0913 - the answer's inputs
    positions, *, approvals=(), brief=None, records=None, search=None, status=None, key=KEY):
    data = brief or briefs()
    asked = sorted(positions)
    return ea.build(
        answer_id="ea-test",
        revision=1,
        created_at="2026-12-20T00:00:00+00:00",
        mode="Mock",
        question=ea.Question(positions=asked, from_edition=JAN, to_edition=JUL, comparison_key=key),
        status=status or ea.Currency(),
        briefs={p: data.get(p) for p in asked},
        records=records or RECORDS,
        approvals={"rows": list(approvals)},
        rows=rows,
        search=search or ea.SearchInfo(state="ausstehend"),
    )


def shape(block) -> list[tuple]:
    out = []
    for e in block.elements:
        if e.kind == "value":
            out.append(("value", e.state, e.from_value, e.to_value, e.difference))
        elif e.kind == "text":
            out.append(("text", e.column, e.from_cell, e.to_cell))
        elif e.kind == "commentary":
            out.append(("commentary", e.role, e.text))
        else:
            out.append(("notice", e.code))
    return out


# --- VALUE --------------------------------------------------------------------------------


def test_a_tax_point_step_shows_both_values_and_a_calculated_difference() -> None:
    (block,) = answer(["4700.00"]).positions
    value = block.elements[0]
    assert (value.state, value.from_value, value.to_value) == ("geändert", "21.6", "16.6")
    assert (value.difference, value.difference_label) == ("-5.0", "berechnet")
    assert [(s.kind, s.edition, s.page) for s in value.sources] == [
        ("amendment_pdf", JUL, 25),
        ("full_list_pdf", JAN, 1377),
        ("full_list_pdf", JUL, 1384),
    ]


def test_a_brief_that_claims_17_6_where_the_sources_confirm_15_4_gives_no_card() -> None:
    forged = briefs()
    forged["1012.00"]["records"][1]["tax_points"] = "17.6"
    forged["1012.00"]["item"]["tax_point_steps"] = [{"edition": JUL, "from_value": "15.4", "to_value": "17.6"}]
    (block,) = answer(["1012.00"], brief=forged).positions
    assert not [e for e in block.elements if e.kind == "value"]
    assert block.elements[0].code == "value_unconfirmed"
    assert "17.6" not in answer(["1012.00"], brief=forged).model_dump_json()


def test_unchanged_needs_two_equal_confirmed_values() -> None:
    (block,) = answer(["1012.00"]).positions
    assert shape(block)[0] == ("value", "unverändert", "15.4", "15.4", None)
    unconfirmed = briefs()
    unconfirmed["1012.00"]["item"]["checks"][1]["status"] = "not_checked"
    (block,) = answer(["1012.00"], brief=unconfirmed).positions
    assert shape(block)[0] == ("notice", "value_unconfirmed")


def test_a_step_the_amendment_does_not_state_gives_no_card() -> None:
    other = briefs()
    other["4700.00"]["item"]["checks"][0]["stated"] = "21.6 -> 17.6"
    (block,) = answer(["4700.00"], brief=other).positions
    assert shape(block)[0] == ("notice", "value_unconfirmed")



HASH_JAN, HASH_JUL = "21a2e844" + "0" * 56, "45897b85" + "f" * 56


def frozen(data: dict, position: str, jul_hash: str | None = HASH_JUL) -> dict:
    before, after = (r["tax_points"] for r in data[position]["records"])
    data[position]["records"] = [
        {"edition": JAN, "version": 1, "record_hash": HASH_JAN, "tax_points": before},
        {"edition": JUL, "version": 2, "record_hash": jul_hash, "tax_points": after},
    ]
    return data


def test_a_value_card_names_the_frozen_record_its_value_comes_from_in_each_edition() -> None:
    for position in ("4700.00", "1012.00"):  # changed and unchanged
        (block,) = answer([position], brief=frozen(briefs(), position)).positions
        value = block.elements[0]
        assert value.kind == "value"
        assert [(f.edition, f.version, f.record_hash) for f in value.frozen] == [(JAN, 1, HASH_JAN), (JUL, 2, HASH_JUL)]


def test_a_record_without_a_full_hash_keeps_its_value_but_shows_no_chip_for_it() -> None:
    for spoilt in (None, "45897b85", HASH_JUL.upper()):
        (block,) = answer(["4700.00"], brief=frozen(briefs(), "4700.00", spoilt)).positions
        value = block.elements[0]
        assert (value.from_value, value.to_value) == ("21.6", "16.6")
        assert [(f.edition, f.version) for f in value.frozen] == [(JAN, 1)]

# --- TEXT ---------------------------------------------------------------------------------


def test_a_text_change_shows_the_workbooks_wording_with_both_cells() -> None:
    (block,) = answer(["1012.00"]).positions
    text = block.elements[1]
    assert (text.kind, text.column, text.from_cell, text.to_cell) == ("text", "Bemerkungen", "J8", "J8")
    assert (text.from_text, text.to_text) == (OLD_REF, NEW_REF)
    assert "SVTM" in text.to_text  # as the list prints it
    assert [(s.kind, s.document_sha256, s.mode, s.page, s.find, s.cells) for s in text.sources] == [
        ("amendment_pdf", AMEND, "row", 5, ["1012.00", "15.4"], []),  # the official change's row
        ("full_list_xlsx", WB_JAN, "cells", None, [], ["J8"]),
        ("full_list_xlsx", WB_JUL, "cells", None, [], ["J8"]),
    ]


def test_a_text_card_names_the_changed_words_as_calculated_and_keeps_both_wordings_whole() -> None:
    (block,) = answer(["1012.00"]).positions
    text = block.elements[1]
    assert (text.from_text, text.to_text) == (OLD_REF, NEW_REF)
    assert text.difference.label == "berechnet"
    assert (text.difference.state, [(r.before, r.after) for r in text.difference.runs]) == (
        "runs", [("01.02.2022", "01.02.2026")],
    )


def runs(a: str, b: str) -> tuple[str, list[tuple[str, str]]]:
    d = ea.word_difference(a, b)
    return d.state, [(r.before, r.after) for r in d.runs]


def test_the_difference_is_by_words_and_a_line_break_or_spacing_is_none() -> None:
    assert runs(OLD_REF, OLD_REF) == ("same_words", [])
    assert runs(OLD_REF, OLD_REF.replace(" an ", " an\n").replace(", ", ",  ")) == ("same_words", [])
    # a word put in, a word taken out, a word replaced: each run as the cell spells it
    assert runs("gültig ab 01.02.2022.", "gültig erst ab 01.02.2022.") == ("runs", [("", "erst")])
    assert runs("der SVTM und der B-CH SRK", "der SVTM und SRK") == ("runs", [("der B-CH", "")])
    assert runs("um CHF 10.- zu senken", "um CHF 5.- zu senken") == ("runs", [("10", "5")])  # «.» and «-» are equal


def test_many_or_long_changes_give_the_fixed_statement_not_runs() -> None:
    # the bound: at most 3 runs, each at most 6 words on either side
    three = "a b c d e f g h i"
    assert runs(three, "a X c d Y f g Z i")[0] == "runs"
    assert runs(three, "X b X d X f X h i") == ("several", [])  # four runs
    assert runs("a b c d e f g h", "a 1 2 3 4 5 6 h")[0] == "runs"  # one run of six words
    assert runs("a b c d e f g h i", "a 1 2 3 4 5 6 7 i") == ("several", [])  # seven
    whole = ea.word_difference(OLD_REF, "Die Bestimmung entfällt ersatzlos, siehe neue Fassung des Handbuchs zur Analysenliste.")
    assert (whole.state, whole.runs, whole.text) == ("several", [], ea.DIFFERENCE_TEXTS["several"])


def test_a_run_shows_only_words_its_own_cell_holds() -> None:
    for a, b in ((OLD_REF, NEW_REF), ("Die Taxe 4700.00 sinkt", "Die Taxe 4700.00 steigt deutlich")):
        for run in ea.word_difference(a, b).runs:
            assert run.before in " ".join(a.split()) and run.after in " ".join(b.split())
    with pytest.raises(ValueError):  # a statement of its own, or runs beside the fixed statement
        ea.TextDifference(state="several", text="Anders formuliert")
    with pytest.raises(ValueError):
        ea.TextDifference(state="several", text=ea.DIFFERENCE_TEXTS["several"], runs=[ea.WordRun(before="a", after="b")])


def test_a_text_card_names_the_amendment_only_where_the_brief_confirms_its_row() -> None:
    unconfirmed = briefs()
    unconfirmed["1012.00"]["item"]["checks"][0]["status"] = "to_check"
    (block,) = answer(["1012.00"], brief=unconfirmed).positions
    assert [s.kind for s in block.elements[1].sources] == ["full_list_xlsx", "full_list_xlsx"]


def test_the_brief_s_copy_of_a_text_is_never_shown() -> None:
    forged = briefs()
    forged["1012.00"]["item"]["text_changes"][0]["to_text"] = "Die Position 1012.00 kostet neu 99.9 TP."
    shown = answer(["1012.00"], brief=forged).model_dump_json()
    assert "99.9" not in shown and NEW_REF.replace('"', '\\"') in shown


def test_a_column_the_cell_reader_does_not_offer_is_reported_open() -> None:
    other = briefs()
    other["4700.00"]["item"]["text_changes"] = [
        {"column": "Resultat", "from_cell": "F1", "to_cell": "F1", "from_text": "18", "to_text": "13"}
    ]
    (block,) = answer(["4700.00"], brief=other).positions
    assert ("notice", "column_not_offered") in shape(block)
    assert block.elements[1].column == "Resultat"


# --- the fixed order and the notices, with no approval -------------------------------------


EMPTY_A = {
    "1368.00": [
        ("value", "geändert", "59.4", "64.4", "+5.0"),
        ("notice", "no_reason"),
        ("notice", "no_in_force"),
        ("notice", "no_history"),
    ],
    "4700.00": [
        ("value", "geändert", "21.6", "16.6", "-5.0"),
        ("notice", "no_reason"),
        ("notice", "no_in_force"),
        ("notice", "no_history"),
    ],
}
EMPTY_B = {
    p: [
        ("value", "unverändert", v, v, None),
        ("text", "Bemerkungen", c, c),
        ("notice", "no_reason"),
        ("notice", "no_in_force"),
        ("notice", "no_history"),
    ]
    for p, v, c in (("1012.00", "15.4", "J8"), ("1745.00", "6.5", "J526"))
}


@pytest.mark.parametrize("expected", [EMPTY_A, EMPTY_B])
def test_with_no_approval_each_position_shows_its_cards_and_the_role_notices(expected) -> None:
    for position, elements in expected.items():
        (block,) = answer([position]).positions
        assert shape(block) == elements
    built = answer(list(expected))
    assert {b.position: shape(b) for b in built.positions} == expected
    assert [(e.kind, e.code) for e in built.pair.elements] == [("notice", "no_connection"), ("notice", "no_history")]
    in_force = [e for b in built.positions for e in b.elements if e.kind == "notice" and e.code == "no_in_force"]
    assert {e.reference for e in in_force} == {"Fassung vom 1. Juli 2026"}


# --- approvals ----------------------------------------------------------------------------


def test_an_approved_reason_stands_under_its_role_with_its_bridge_and_source() -> None:
    (block,) = answer(["4700.00"], approvals=[GRUND_4700]).positions
    card = block.elements[1]
    assert (card.kind, card.role_heading, card.text) == ("commentary", "Grund der Änderung", CUT)
    assert [(b.kind, b.text) for b in card.bridges] == [("c", "Auftragstaxe")]
    assert [(s.kind, s.page, s.find, s.occurrence) for s in card.sources] == [("commentary_pdf", 6, [CUT], 0)]
    assert card.sources[0].bag_url == f"{URL}#page=6"


def test_in_force_stands_only_beside_the_change_it_was_approved_for() -> None:
    built = answer(["1368.00", "4700.00"], approvals=[IN_FORCE_1368])
    shapes = {b.position: shape(b) for b in built.positions}
    assert ("commentary", "inkrafttreten", IN_FORCE) in shapes["1368.00"]
    assert ("commentary", "inkrafttreten", IN_FORCE) not in shapes["4700.00"]
    assert ("notice", "no_in_force") in shapes["4700.00"]


FOLGE_4700 = sealed(copy.deepcopy(GRUND_4700) | {"row_id": "Z05", "role": "folge"})


def test_an_approved_follow_up_stands_after_the_entry_into_force_and_before_the_history() -> None:
    history = sealed(copy.deepcopy(GRUND_4700) | {"row_id": "Z06", "role": "vorgeschichte"})
    (block,) = answer(["4700.00"], approvals=[history, FOLGE_4700]).positions
    assert shape(block)[1:] == [
        ("notice", "no_reason"),
        ("notice", "no_in_force"),
        ("commentary", "folge", CUT),
        ("commentary", "vorgeschichte", CUT),
    ]
    card = block.elements[3]
    assert (card.role_heading, card.approval) == ("Folge und weiteres Vorgehen laut Kommentar", "test:Z05")
    assert [(b.kind, b.text) for b in card.bridges] == [("c", "Auftragstaxe")]
    assert [(s.kind, s.page, s.find) for s in card.sources] == [("commentary_pdf", 6, [CUT])]


# places of one commentary in its reading order: a page before the next, on a page its sections, then
# its passages by number (10 after 2), the footnotes last, and within a passage the start
READING_ORDER = [
    ("p4/s2.9/3", 0), ("p4/s2.10/2", 0), ("p4/s2.10/2", 1), ("p4/s2.10/10", 0), ("p4/s2.1/fn1", 0),
    ("p5/s2.1/1", 0), ("p10/s2.1/1", 0),
]


def ordered_records() -> tuple[dict, list[str]]:
    texts = [f"Satz {n} zur Auftragstaxe: 4700.00 und 1368.00." for n in range(len(READING_ORDER))]
    held: dict[str, dict] = {}
    for (place, _), text in zip(READING_ORDER, texts, strict=True):
        pid = f"{JUL}/{place}"
        section = place.split("/")[1][1:]
        held.setdefault(pid, rec(pid, "", section))
        held[pid]["text"] = f"{held[pid]['text']} {text}".strip()
    return {**RECORDS, **held}, texts


@pytest.mark.parametrize("role", ["grund", "inkrafttreten", "folge", "vorgeschichte", "zusammenhang"])
@pytest.mark.parametrize("shuffled", [[6, 5, 4, 3, 2, 1, 0], [3, 0, 6, 2, 5, 1, 4], [5, 4, 0, 2, 1, 6, 3]], ids=str)
def test_within_a_role_the_sentences_stand_in_the_order_of_the_commentary_not_of_the_rows(role, shuffled) -> None:
    records, texts = ordered_records()
    target = ["1368.00", "4700.00"] if role == "zusammenhang" else ["4700.00"]
    approvals = []
    for n in shuffled:  # the approvals file's row order
        pid = f"{JUL}/{READING_ORDER[n][0]}"
        start = records[pid]["text"].index(texts[n])
        sha = hashlib.sha256(texts[n].encode("utf-8")).hexdigest()
        segment = {
            "document_sha256": COMMENT, "edition": JUL, "section": records[pid]["section"], "page": records[pid]["page"],
            "occurrence": 0, "passage_id": pid, "start": start, "end": start + len(texts[n]), "sha256": sha,
        }
        approvals.append({
            "row_id": f"Z{len(approvals) + 1:02d}", "sheet": "test", "status": "approved", "comparison_key": KEY,
            "target": target, "role": role, "changes": [change(p, "tax_points") for p in target], "segments": [segment],
            "bridges": [{"kind": "a", "position": p} for p in target], "text_sha256": sha,
        })
    built = answer(target, approvals=approvals, records=records)
    block = built.pair if role == "zusammenhang" else built.positions[0]
    shown = [e for e in block.elements if e.kind == "commentary"]
    assert [e.text for e in shown] == texts
    assert {e.role for e in shown} == {role} and "approval_void" not in built.model_dump_json()


def test_without_an_approved_follow_up_the_answer_has_no_card_and_no_notice_for_it() -> None:
    built = answer(["1368.00", "4700.00"], approvals=[GRUND_4700])
    assert "folge" not in built.model_dump_json() and "Folge und weiteres" not in built.model_dump_json()
    assert "folge" not in ea._ROLE_NOTICE
    by = {b.position: shape(b) for b in built.positions}
    assert by["4700.00"][1:] == [("commentary", "grund", CUT), ("notice", "no_in_force"), ("notice", "no_history")]
    assert by["1368.00"] == EMPTY_A["1368.00"]


def test_a_follow_up_belongs_to_one_position_and_is_void_for_a_pair() -> None:
    pair = sealed(copy.deepcopy(PAIR_A) | {"role": "folge"})
    built = answer(["1368.00", "4700.00"], approvals=[pair])
    assert LAB not in built.model_dump_json()
    assert [e.code for e in built.pair.elements] == ["no_connection", "no_history", "approval_void"]


def test_a_follow_up_whose_bound_change_is_no_longer_one_is_void() -> None:
    gone = copy.deepcopy(FOLGE_4700)
    gone["changes"] = [change("4700.00", "text:Bemerkungen")]
    (block,) = answer(["4700.00"], approvals=[gone]).positions
    assert [e.code for e in block.elements if e.kind == "notice"][-1] == "approval_void"
    assert CUT not in block.model_dump_json()


def test_a_pair_approval_shows_for_its_pair_in_either_order_and_nowhere_else() -> None:
    pair = answer(["4700.00", "1368.00"], approvals=[PAIR_A])
    swapped = answer(["1368.00", "4700.00"], approvals=[PAIR_A])
    assert pair.model_dump() == swapped.model_dump()
    assert [(e.kind, getattr(e, "text", None)) for e in pair.pair.elements][0] == ("commentary", LAB)
    for single in ("4700.00", "1368.00"):
        assert LAB not in answer([single], approvals=[PAIR_A]).model_dump_json()
    other = answer(["4700.00", "1012.00"], approvals=[PAIR_A])
    assert LAB not in other.model_dump_json()


def test_a_connection_with_only_one_bridge_is_refused() -> None:
    one = copy.deepcopy(PAIR_A)
    one["bridges"] = one["bridges"][:1]
    built = answer(["1368.00", "4700.00"], approvals=[one])
    assert LAB not in built.model_dump_json()
    assert ("notice", "approval_void") in [(e.kind, getattr(e, "code", None)) for e in built.pair.elements]


@pytest.mark.parametrize(
    "spoil",
    [
        lambda r: r["segments"][0].update(end=r["segments"][0]["end"] - 1),
        lambda r: r["segments"][0].update(sha256="0" * 64),
        lambda r: r["segments"][0].update(page=5),
        lambda r: r["segments"][0].update(document_sha256="1" * 64),
        lambda r: r.update(comparison_key="0" * 64),
        lambda r: r["changes"][0].update(field="text:Bemerkungen"),
    ],
    ids=["span", "hash", "page", "document", "comparison", "change"],
)
def test_an_approval_whose_bound_value_changed_is_void(spoil) -> None:
    row = copy.deepcopy(GRUND_4700)
    spoil(row)
    (block,) = answer(["4700.00"], approvals=[row]).positions
    assert CUT not in json.dumps([e.model_dump() for e in block.elements], ensure_ascii=False)
    assert shape(block)[1:] == [
        ("notice", "no_reason"),
        ("notice", "no_in_force"),
        ("notice", "no_history"),
        ("notice", "approval_void"),
    ]


def test_the_same_date_sentence_of_section_2_3_does_not_stand_for_the_one_of_2_2() -> None:
    swapped = copy.deepcopy(DATE_1012)
    swapped["segments"] = [seg("2026-07-01/p4/s2.3/2", DATE, 1) | {"section": "2.2"}]
    (block,) = answer(["1012.00"], approvals=[swapped]).positions
    assert ("commentary", "inkrafttreten", DATE) not in shape(block)
    (good,) = answer(["1012.00"], approvals=[DATE_1012]).positions
    assert ("commentary", "inkrafttreten", DATE) in shape(good)


def test_a_bridge_that_no_longer_holds_voids_the_approval() -> None:
    renamed = dict(WORKBOOK)
    renamed[(WB_JUL, "4700.00")] = {"Bezeichnung": ("D1384", "Auftragsgebühr")}
    built = ea.build(
        answer_id="x", revision=1, created_at="t", mode="Mock",
        question=ea.Question(positions=["4700.00"], from_edition=JAN, to_edition=JUL, comparison_key=KEY),
        status=ea.Currency(), briefs={"4700.00": briefs()["4700.00"]}, records=RECORDS,
        approvals={"rows": [GRUND_4700]}, rows=lambda s, p: renamed.get((s, p)),
        search=ea.SearchInfo(state="ausstehend"),
    )
    assert CUT not in built.model_dump_json()


# --- currency -----------------------------------------------------------------------------


def test_an_old_comparison_gives_only_its_notice() -> None:
    stale = {"summary": {"index": {"schema": "analyst_index_v2"}, "derivation": {"brief_version": 5}}}
    status = ea.currency(stale, briefs(), ["4700.00"], schema="analyst_index_v3", brief_version=5, revision_held=True)
    built = answer(["4700.00"], status=status, approvals=[GRUND_4700])
    assert (built.positions, built.pair, [n.code for n in built.notices]) == ([], None, ["comparison_stale"])


def test_a_stale_position_is_withheld_with_its_search_and_the_pair_the_other_stays() -> None:
    data = briefs()
    data["1368.00"]["reason"]["brief_version"] = 4
    current = {"summary": {"index": {"schema": "analyst_index_v3"}, "derivation": {"brief_version": 5}}}
    status = ea.currency(current, data, ["1368.00", "4700.00"], schema="analyst_index_v3", brief_version=5, revision_held=True)
    assert status.stale == ["1368.00"]
    search = ea.SearchInfo(
        state="ausgeführt",
        runs=[  # a run whose question names the stale position goes with it
            ea.SearchRun(positions=["1368.00", "4700.00"], ranks=[ea.Rank(rank=1, passage_id="2026-07-01/p7/s2.5/1")]),
            ea.SearchRun(positions=["4700.00"], ranks=[ea.Rank(rank=1, passage_id="2026-07-01/p6/s2.5/4")]),
        ],
    )
    built = answer(["1368.00", "4700.00"], brief=data, status=status, approvals=[PAIR_A, IN_FORCE_1368, GRUND_4700], search=search)
    stale, kept = built.positions
    assert (stale.current, shape(stale)) == (False, [("notice", "position_stale")])
    assert kept.current and ("commentary", "grund", CUT) in shape(kept)
    assert [e.code for e in built.pair.elements] == ["pair_withheld"]
    assert [r.positions for r in built.search.runs] == [["4700.00"]]
    assert "p7/s2.5/1" not in built.model_dump_json()



def test_a_missing_brief_gives_the_pair_its_own_reason_not_a_stale_one() -> None:
    data = briefs()
    del data["1368.00"]
    current = {"summary": {"index": {"schema": "analyst_index_v3"}, "derivation": {"brief_version": 5}}}
    status = ea.currency(current, data, ["1368.00", "4700.00"], schema="analyst_index_v3", brief_version=5, revision_held=True)
    assert (status.missing, status.stale) == (["1368.00"], [])
    built = answer(["1368.00", "4700.00"], brief=data, status=status, approvals=[PAIR_A, GRUND_4700])
    missing, kept = built.positions
    assert (missing.current, shape(missing)) == (False, [("notice", "position_missing")])
    assert kept.current
    # the pair block names the same true reason as the position block: missing, not stale
    assert [(e.code, e.text) for e in built.pair.elements] == [
        ("pair_missing", "Zusammenhang zurückgehalten: eine Position fehlt im Vergleich")
    ]


def test_a_pair_with_one_missing_and_one_stale_brief_names_both_reasons() -> None:
    data = briefs()
    del data["1368.00"]
    data["4700.00"]["reason"]["brief_version"] = 4
    current = {"summary": {"index": {"schema": "analyst_index_v3"}, "derivation": {"brief_version": 5}}}
    status = ea.currency(current, data, ["1368.00", "4700.00"], schema="analyst_index_v3", brief_version=5, revision_held=True)
    built = answer(["1368.00", "4700.00"], brief=data, status=status, approvals=[PAIR_A])
    assert [shape(b) for b in built.positions] == [[("notice", "position_missing")], [("notice", "position_stale")]]
    assert [e.code for e in built.pair.elements] == ["pair_missing", "pair_withheld"]

# --- the search only reports ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("ranked", "found"),
    [(["2026-07-01/p6/s2.5/4"], "alle Teile"), (["2026-07-01/p3/s2.2/1"], "kein Teil"), (None, "nicht ermittelt")],
)
def test_the_search_records_whether_it_found_an_approved_sentence_and_decides_nothing(ranked, found) -> None:
    search = (
        ea.SearchInfo(state="ausgeführt", runs=[ea.SearchRun(positions=["4700.00"], ranks=[ea.Rank(rank=n, passage_id=p) for n, p in enumerate(ranked, 1)])])
        if ranked is not None
        else ea.SearchInfo(state="nicht ermittelt")
    )
    (block,) = answer(["4700.00"], approvals=[GRUND_4700], search=search).positions
    card = block.elements[1]
    assert (card.text, card.found) == (CUT, found)


def test_some_parts_found_is_said_so() -> None:
    two = copy.deepcopy(GRUND_4700)
    two["segments"] = [seg("2026-07-01/p6/s2.5/4", CUT), seg("2026-07-01/p7/s2.5/1", IN_FORCE)]
    two = sealed(two)
    search = ea.SearchInfo(state="ausgeführt", runs=[ea.SearchRun(positions=["4700.00"], ranks=[ea.Rank(rank=1, passage_id="2026-07-01/p7/s2.5/1")])])
    (block,) = answer(["4700.00"], approvals=[two], search=search).positions
    assert block.elements[1].found == "einzelne Teile"


# --- the object ---------------------------------------------------------------------------


def test_the_object_refuses_unknown_fields_and_free_notice_texts() -> None:
    data = answer(["4700.00"]).model_dump(by_alias=True)
    assert ea.EvidenceAnswer.model_validate(data).schema_ == "evidence-answer/1"
    with pytest.raises(ValidationError):
        ea.EvidenceAnswer.model_validate({**data, "facts": "Die Position kostet 99.9 TP."})
    with pytest.raises(ValidationError):
        ea.Notice(code="no_reason", text="Der Grund ist die Kostendämpfung.")
    with pytest.raises(ValidationError):
        ea.CommentaryCard.model_validate({**answer(["4700.00"], approvals=[GRUND_4700]).positions[0].elements[1].model_dump(), "role_heading": "Begründung"})


FALSE = "Die Position 4700.00 kostet ab sofort 99.9 TP wegen eines Modells."


def _fill(value, keep: set[str], path: str = ""):
    """Every string of ``value`` replaced by the false sentence, except under the keys of ``keep``
    (identities, hashes, editions, cells and the numbers the sources state)."""
    if isinstance(value, dict):
        return {k: v if k in keep else _fill(v, keep, f"{path}.{k}") for k, v in value.items()}
    if isinstance(value, list):
        return [_fill(v, keep, path) for v in value]
    return FALSE if isinstance(value, str) else value


KEEP = {
    "bag_code", "position", "edition", "document_sha256", "claim", "kind", "mode", "page", "source",
    "status", "stated", "tax_points", "from_value", "to_value", "column", "from_cell", "to_cell",
    "field", "brief_version", "bag_url",
}


def test_a_false_sentence_in_every_free_text_field_of_the_inputs_is_shown_nowhere() -> None:
    poisoned = {p: _fill(b, KEEP) for p, b in briefs().items()}
    for one in poisoned.values():  # the free text the stored brief holds beside its data
        one["item"]["notes"] = [FALSE]
        one["item"]["open_points"] = [FALSE]
        one["reason"]["changes"] = [{"label": FALSE, "reasons": [{"text": FALSE}]}]
        one["recorded_answers"] = [{"claims": [FALSE]}]
    records = {
        pid: {**r, "text": r["text"] + " " + FALSE, "section_title": FALSE, "document_title": FALSE}
        for pid, r in RECORDS.items()
    }
    for positions in (["4700.00"], ["1368.00", "4700.00"], ["1012.00", "1745.00"]):
        shown = answer(positions, brief=poisoned, records=records, approvals=[GRUND_4700, PAIR_A, IN_FORCE_1368, DATE_1012])
        text = shown.model_dump_json()
        assert "99.9" not in text and "Modells" not in text


def test_the_2_3_date_sentence_bound_consistently_still_does_not_carry_the_2_2_heading() -> None:
    moved = copy.deepcopy(DATE_1012)
    moved["segments"] = [seg("2026-07-01/p4/s2.3/2", DATE, 1)]  # a true place, of section 2.3
    (block,) = answer(["1012.00"], approvals=[moved]).positions
    assert ("commentary", "inkrafttreten", DATE) not in shape(block)
    assert ("notice", "approval_void") in shape(block)


def test_an_occurrence_the_passages_do_not_give_voids_the_approval() -> None:
    wrong = copy.deepcopy(DATE_1012)
    wrong["segments"][0]["occurrence"] = 1  # the 2.2 sentence is the first of the two on page 4
    (block,) = answer(["1012.00"], approvals=[wrong]).positions
    assert ("commentary", "inkrafttreten", DATE) not in shape(block)


def test_a_sentence_next_to_another_passage_is_no_neighbour() -> None:
    far = copy.deepcopy(GRUND_4700)
    far["bridges"] = [
        {"kind": "d", "position": "4700.00", "carries": "a", "segments": [seg("2026-07-01/p6/s2.5/2", LAB)]}
    ]
    (block,) = answer(["4700.00"], approvals=[far]).positions
    assert CUT not in json.dumps([e.model_dump() for e in block.elements], ensure_ascii=False)


def test_a_connection_belongs_to_a_pair_and_a_reason_to_one_position() -> None:
    single = copy.deepcopy(GRUND_4700) | {"role": "zusammenhang"}
    built = answer(["4700.00"], approvals=[single])
    assert CUT not in built.model_dump_json()
    pair = copy.deepcopy(PAIR_A) | {"role": "grund"}
    built = answer(["1368.00", "4700.00"], approvals=[pair])
    assert LAB not in built.model_dump_json()


# --- review corrections: the whole sentence, a pair's roles ----------------------------------


def test_an_approval_with_a_part_of_its_sentence_left_out_or_swapped_is_void() -> None:
    two = sealed(copy.deepcopy(GRUND_4700) | {"segments": [seg("2026-07-01/p6/s2.5/4", CUT), seg("2026-07-01/p7/s2.5/1", IN_FORCE)]})
    (block,) = answer(["4700.00"], approvals=[two]).positions
    assert ("commentary", "grund", f"{CUT} {IN_FORCE}") in shape(block)
    cut_short = copy.deepcopy(two)
    cut_short["segments"] = cut_short["segments"][:1]  # every remaining segment still holds
    (block,) = answer(["4700.00"], approvals=[cut_short]).positions
    assert [e.code for e in block.elements if e.kind == "notice"][-1] == "approval_void"
    assert CUT not in json.dumps([e.model_dump() for e in block.elements], ensure_ascii=False)
    swapped = copy.deepcopy(GRUND_4700)
    swapped["segments"] = [seg("2026-07-01/p7/s2.5/1", IN_FORCE)]  # another sentence, its own hashes
    (block,) = answer(["4700.00"], approvals=[swapped]).positions
    assert IN_FORCE not in json.dumps([e.model_dump() for e in block.elements], ensure_ascii=False)


def test_a_pair_shows_its_approved_history_and_a_single_position_no_connection() -> None:
    history = sealed(copy.deepcopy(PAIR_A) | {"role": "vorgeschichte"})
    built = answer(["1368.00", "4700.00"], approvals=[history])
    assert [(e.kind, getattr(e, "role", None) or e.code) for e in built.pair.elements] == [
        ("notice", "no_connection"),
        ("commentary", "vorgeschichte"),
    ]
    assert built.pair.elements[1].text == LAB
    assert "approval_void" not in built.model_dump_json()
    grund = sealed(copy.deepcopy(PAIR_A) | {"role": "grund"})
    assert LAB not in answer(["1368.00", "4700.00"], approvals=[grund]).model_dump_json()


def test_a_sentence_is_shown_as_its_page_prints_it_and_stays_bound_to_the_stored_text() -> None:
    stored = "Das NeugeborenenScreening Labor (4700.00) beantragte die Erhöhung."  # the hyphen lost
    pid = "2026-07-01/p6/s2.5/9"
    records = dict(RECORDS) | {pid: rec(pid, stored, "2.5")}
    digest = hashlib.sha256(stored.encode("utf-8")).hexdigest()
    part = {"document_sha256": COMMENT, "edition": JUL, "section": "2.5", "page": 6, "occurrence": 0,
            "passage_id": pid, "start": 0, "end": len(stored), "sha256": digest}
    row = copy.deepcopy(GRUND_4700) | {"segments": [part], "bridges": [{"kind": "a", "position": "4700.00"}], "text_sha256": digest}
    printed = [["Das", "Neugeborenen-"], ["Screening", "Labor", "(4700.00)", "beantragte", "die", "Erhö-"], ["hung."]]

    def lines(sha: str, page: int):
        return printed if (sha, page) == (COMMENT, 6) else None

    built = ea.build(
        answer_id="ea-test", revision=1, created_at="2026-12-20T00:00:00+00:00", mode="Mock",
        question=ea.Question(positions=["4700.00"], from_edition=JAN, to_edition=JUL, comparison_key=KEY),
        status=ea.Currency(), briefs={"4700.00": briefs()["4700.00"]}, records=records,
        approvals={"rows": [row]}, rows=rows, search=ea.SearchInfo(state="ausstehend"), lines=lines,
    )
    (card,) = [e for e in built.positions[0].elements if e.kind == "commentary"]
    # the compound's hyphen stands again; the syllable break "Erhö-hung" stays joined
    assert card.text == "Das Neugeborenen-Screening Labor (4700.00) beantragte die Erhöhung."
    assert card.sources[0].find == [stored]  # the place is found by the stored text
    assert card.segments[0].sha256 == digest  # and the approval stays bound to it


@pytest.mark.parametrize("kind", ["b", "d", "e"])
def test_a_bridge_shows_its_heading_and_its_neighbour_as_printed_and_stays_bound_to_the_stored_text(kind) -> None:
    title = "Position 4700.00 im NeugeborenenScreening" if kind == "b" else "Tarife im NeugeborenenScreening"
    heading, named, own = f"2.4 {title}", "Das EDI senkt 4700.00 im NeugeborenenScreening.", "Das gilt ab Juli."
    pid = "2026-07-01/p4/s2.4/1"
    record = rec(pid, f"{heading} {named} {own}", "2.4") | {"section_title": title}
    page = [w.replace("NeugeborenenScreening", "Neugeborenen-\nScreening") for w in record["text"].split()]
    printed = [line.split() for line in " ".join(page).split("\n")]

    def part(text: str) -> dict:
        start = record["text"].index(text)
        return {"document_sha256": COMMENT, "edition": JUL, "section": "2.4", "page": 4, "occurrence": 0, "passage_id": pid,
                "start": start, "end": start + len(text), "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}

    bridge = {
        "b": {"segments": [part(heading)]},
        "d": {"carries": "a", "segments": [part(named)]},
        "e": {"carries": "a", "segments": [part(named)], "heading": [part(heading)]},
    }[kind] | {"kind": kind, "position": "4700.00"}
    row = copy.deepcopy(GRUND_4700) | {"segments": [part(own)], "bridges": [bridge], "text_sha256": part(own)["sha256"]}

    def shown(lines) -> ea.Bridge:
        built = ea.build(
            answer_id="ea-test", revision=1, created_at="2026-12-20T00:00:00+00:00", mode="Mock",
            question=ea.Question(positions=["4700.00"], from_edition=JAN, to_edition=JUL, comparison_key=KEY),
            status=ea.Currency(), briefs={"4700.00": briefs()["4700.00"]}, records={pid: record},
            approvals={"rows": [row]}, rows=rows, search=ea.SearchInfo(state="ausstehend"), lines=lines,
        )
        (card,) = [e for e in built.positions[0].elements if e.kind == "commentary"]
        return card.bridges[0]

    stored = heading if kind == "b" else named
    now = shown(lambda sha, page: printed if (sha, page) == (COMMENT, 4) else None)
    assert now.text == stored.replace("NeugeborenenScreening", "Neugeborenen-Screening")
    assert "NeugeborenenScreening" not in now.label and (kind != "e" or "«Tarife im Neugeborenen-Screening»" in now.label)
    assert [s.find for s in now.sources] == ([[named], [heading]] if kind == "e" else [[stored]])  # searched as stored
    unread = shown(lambda sha, page: None)  # a page that cannot be read gives the stored text, as for the card
    assert unread.text == stored and unread.sources == now.sources


# --- the console's copy of the closed lists -------------------------------------------------


# --- the state of the check: counts and reason classes from the approvals file's rows ----------

TARGETS = [["4700.00"], ["1368.00"], ["1012.00"], ["1745.00"], ["1368.00", "4700.00"], ["1012.00", "1745.00"]]


def kept(row_id: str, target: list[str], status: str, reason: str | None = None) -> dict:
    """A row the approvals file keeps without an approval (approval_sheet.read)."""
    return {"row_id": row_id, "sheet": "test", "comparison_key": KEY, "target": target,
            "text_sha256": "0" * 64, "status": status, "reason": reason}


NO_LINK = "Keine Brücke zu 4700.00: weder Nummer, Titel, Bezeichnung noch Nachbarsatz"
PAGE = "Seitenprüfung: die Wörter von S. 5 ergeben den Text nicht genau (ein Zeichen dazwischen, etwa ein Fussnotenzeichen, oder ein anderes Wort)"
CUT_UNSURE = "Ende nach «bzw.» nicht sicher (Abkürzung)"


def checked(positions, rows, targets=TARGETS):
    asked = sorted(positions)
    return ea.build(
        answer_id="ea-test", revision=1, created_at="2026-12-20T00:00:00+00:00", mode="Mock",
        question=ea.Question(positions=asked, from_edition=JAN, to_edition=JUL, comparison_key=KEY),
        status=ea.Currency(), briefs={p: briefs().get(p) for p in asked}, records=RECORDS,
        approvals={"rows": rows} if targets is None else {"targets": targets, "rows": rows}, rows=rows_reader,
        search=ea.SearchInfo(state="ausstehend"),
    )


def rows_reader(sha: str, position: str):
    return rows(sha, position)


def counts(check) -> dict:
    return {k: v for k, v in check.counts.model_dump().items() if v}


def role_cases(block) -> dict:
    return {e.code: e.check for e in block.elements if e.kind == "notice" and e.code in ea._ROLE_NOTICE.values()}


def test_each_block_states_its_check_and_each_role_notice_its_case() -> None:
    rows_ = [
        GRUND_4700,
        kept("Z05", ["4700.00"], "nicht zeigen"),
        kept("Z06", ["4700.00"], "blocked", NO_LINK),
        kept("Z07", ["4700.00"], "blocked", PAGE),
        kept("Z08", ["4700.00"], "blocked", f"abgelehnt: gesperrte Zeile angekreuzt; {CUT_UNSURE}; {NO_LINK}"),
        kept("Z09", ["4700.00"], "undecided"),
        IN_FORCE_1368,
        kept("Z11", ["1368.00"], "nicht zeigen"),
    ]
    built = checked(["1368.00", "4700.00"], rows_)
    by = {b.position: b for b in built.positions}
    # 4700.00: a blocked row and an undecided one leave the check incomplete
    assert by["4700.00"].check.state == "incomplete"
    assert counts(by["4700.00"].check) == {"found": 6, "shown": 1, "not_shown": 1, "no_link": 1, "page_check": 1, "cut": 1, "undecided": 1}
    assert role_cases(by["4700.00"]) == {"no_in_force": "incomplete", "no_history": "incomplete"}
    # 1368.00: every found sentence decided, none under the reason or the history
    assert by["1368.00"].check.state == "complete"
    assert counts(by["1368.00"].check) == {"found": 2, "shown": 1, "not_shown": 1}
    assert role_cases(by["1368.00"]) == {"no_reason": "complete", "no_history": "complete"}
    # the pair: the sheet searched it and found nothing
    assert (built.pair.check.state, counts(built.pair.check)) == ("nothing_found", {})
    assert role_cases(built.pair) == {"no_connection": "nothing_found", "no_history": "nothing_found"}
    for check in (by["4700.00"].check, by["1368.00"].check, built.pair.check):
        assert check.text == ea.CHECK_STATES[check.state]
    for e in [*by["4700.00"].elements, *by["1368.00"].elements, *built.pair.elements]:
        if e.kind == "notice" and e.check:
            assert e.check_text == ea.CHECK_STATES[e.check]


def test_a_target_the_sheet_did_not_search_is_not_checked_never_nothing_found() -> None:
    for targets in ([], [["4700.00"]]):
        (block,) = checked(["1368.00"], [], targets).positions
        assert (block.check.state, block.check.counts) == ("not_checked", None)
        assert set(role_cases(block).values()) == {"not_checked"}
    (block,) = answer(["1368.00"]).positions  # an approvals file without targets
    assert block.check.state == "not_checked"


def test_without_a_list_of_targets_a_target_with_rows_was_searched_one_without_is_not_checked() -> None:
    rows_ = [GRUND_4700, kept("Z05", ["4700.00"], "blocked", NO_LINK)]
    built = checked(["1368.00", "4700.00"], rows_, targets=None)
    by = {b.position: b for b in built.positions}
    assert (by["4700.00"].check.state, counts(by["4700.00"].check)) == ("incomplete", {"found": 2, "shown": 1, "no_link": 1})
    assert by["1368.00"].check.state == "not_checked"
    assert built.pair.check.state == "not_checked"


def test_a_withheld_block_states_no_check_its_content_is_held_back() -> None:
    # counts beside a block that shows nothing would name sentences as shown or void that the
    # reader cannot see: a stale or missing position, and its pair, carry no check
    rows_ = [GRUND_4700, IN_FORCE_1368]
    for status in (ea.Currency(stale=["1368.00"]), ea.Currency(missing=["1368.00"])):
        built = ea.build(
            answer_id="ea-test", revision=1, created_at="2026-12-20T00:00:00+00:00", mode="Mock",
            question=ea.Question(positions=["1368.00", "4700.00"], from_edition=JAN, to_edition=JUL, comparison_key=KEY),
            status=status, briefs=briefs(), records=RECORDS, approvals={"targets": TARGETS, "rows": rows_},
            rows=rows_reader, search=ea.SearchInfo(state="ausstehend"),
        )
        by = {b.position: b for b in built.positions}
        assert (by["1368.00"].check, built.pair.check) == (None, None)
        assert by["4700.00"].check.state == "complete"


def test_an_approval_that_no_longer_holds_counts_as_void_and_leaves_the_check_incomplete() -> None:
    spoiled = {**GRUND_4700, "text_sha256": "0" * 64}
    (block,) = checked(["4700.00"], [spoiled]).positions
    assert (block.check.state, counts(block.check)) == ("incomplete", {"found": 1, "void": 1})
    assert "approval_void" in [e.code for e in block.elements if e.kind == "notice"]


def test_the_counts_and_cases_are_structured_and_the_texts_fixed() -> None:
    check = ea.Check(state="complete", text=ea.CHECK_STATES["complete"], counts=ea.CheckCounts(found=1, shown=1))
    with pytest.raises(ValueError):
        ea.Check(state="complete", text="Alles geprüft.", counts=check.counts)
    with pytest.raises(ValueError):  # the counts do not add up
        ea.CheckCounts(found=2, shown=1)
    with pytest.raises(ValueError):  # a state the counts contradict
        ea.Check(state="nothing_found", text=ea.CHECK_STATES["nothing_found"], counts=check.counts)
    with pytest.raises(ValueError):
        ea.Notice(code="no_reason", text=ea.NOTICES["no_reason"], check="complete", check_text="frei")
    with pytest.raises(ValueError):  # only a role notice carries a case
        ea.Notice(code="value_unconfirmed", text=ea.NOTICES["value_unconfirmed"], check="complete",
                  check_text=ea.CHECK_STATES["complete"])


def test_the_check_counts_the_sheet_and_not_what_a_search_found() -> None:
    # the sheet is not the whole commentary, and what the search ranked is another thing: «gefunden»
    # stands for neither in a check with sentences. A block speaks of its own rows («hierzu»): the
    # sheet holds undecided or blocked rows of another target beside a complete one
    assert ea.CHECK_COUNTS["found"] == "Sätze im Freigabebogen"
    assert ea.CHECK_STATES["complete"] == (
        "Im Freigabebogen entschieden: Zu jedem Satz, der hierzu im Bogen steht, liegt ein Entscheid vor"
    )
    assert ea.CHECK_STATES["incomplete"] == (
        "Im Freigabebogen nicht alles entschieden: Nicht jeder Satz, der hierzu im Bogen steht, konnte vorgelegt oder entschieden werden"
    )
    assert not [t for t in (*ea.CHECK_COUNTS.values(), ea.CHECK_STATES["complete"], ea.CHECK_STATES["incomplete"]) if "gefunden" in t]
    console = (Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "lib" / "evidence.ts").read_text(encoding="utf-8")
    assert 'export const FOUND_LABEL = "Unter den ersten zehn Suchtreffern";' in console and ea.SEARCH_K == 10


def test_no_fixed_text_of_the_answer_calls_it_complete_because_its_sheet_is_decided() -> None:
    # Erhan's finding of 23 December 2026: the state describes the work on the sheet; whether an answer is
    # complete against the original is judged apart
    assert ea.CHECK_HEADING == "Stand des Freigabebogens"
    texts = [ea.CHECK_HEADING, *ea.CHECK_STATES.values(), *ea.CHECK_COUNTS.values(), *ea.NOTICES.values()]
    assert not [t for t in texts if "ollständig" in t]
    console = (Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "lib" / "evidence.ts").read_text(encoding="utf-8")
    assert "ollständig geprüft" not in console


def test_the_console_knows_the_same_check_states_and_count_labels() -> None:
    console = (Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "lib" / "evidence.ts").read_text(encoding="utf-8")
    assert f'export const CHECK_HEADING = "{ea.CHECK_HEADING}";' in console
    for name, expected in (("CHECK_STATES", ea.CHECK_STATES), ("CHECK_COUNTS", ea.CHECK_COUNTS)):
        block = re.search(rf"export const {name} = \{{(.*?)\}} as const;", console, re.S)
        assert block is not None, name
        assert dict(re.findall(r'^\s*(\w+): "([^"]*)",$', block.group(1), re.M)) == expected, name
    assert set(typing.get_args(ea.CheckState)) == set(ea.CHECK_STATES)


def test_the_console_knows_the_same_roles_with_the_same_headings() -> None:
    console = (Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "lib" / "evidence.ts").read_text(encoding="utf-8")
    block = re.search(r"export const ROLE_HEADINGS = \{(.*?)\} as const;", console, re.S)
    assert block is not None
    headings = dict(re.findall(r'^\s*(\w+): "([^"]*)",$', block.group(1), re.M))
    assert headings == ea.ROLE_HEADINGS and list(headings) == list(ea.ROLES)
    accepted = re.search(r"role: z\.enum\(\[(.*?)\]\)", console)
    assert accepted is not None
    assert re.findall(r'"(\w+)"', accepted.group(1)) == list(ea.ROLES)
    assert typing.get_args(ea.CommentaryCard.model_fields["role"].annotation) == ea.ROLES


def test_the_console_knows_the_same_notice_codes_with_the_same_fixed_texts() -> None:
    console = Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "lib" / "evidence.ts"
    block = re.search(r"export const NOTICES = \{(.*?)\} as const;", console.read_text(encoding="utf-8"), re.S)
    assert block is not None
    assert dict(re.findall(r'^\s*(\w+): "([^"]*)",$', block.group(1), re.M)) == ea.NOTICES
    assert set(typing.get_args(ea.NoticeCode)) == set(ea.NOTICES)


@pytest.mark.parametrize("name,held", [("FIXED_NOTICES", ea.FIXED), ("DIFFERENCE_TEXTS", ea.DIFFERENCE_TEXTS)])
def test_the_console_knows_the_same_headings_of_the_fixed_notices_and_the_same_differences(name, held) -> None:
    console = (Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "lib" / "evidence.ts").read_text(encoding="utf-8")
    block = re.search(rf"export const {name}\b.*?= \{{(.*?)\n\}}", console, re.S)
    assert block is not None and dict(re.findall(r'^\s*(\w+): "([^"]*)",$', block.group(1), re.M)) == held


def test_the_console_knows_the_same_kinds_of_a_link() -> None:
    console = (Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "lib" / "evidence.ts").read_text(encoding="utf-8")
    block = re.search(r"const BridgeSchema = z\.strictObject\(\{\s*kind: z\.enum\(\[(.*?)\]\)", console, re.S)
    assert block is not None
    assert tuple(re.findall(r'"(\w)"', block.group(1))) == typing.get_args(ea.Bridge.model_fields["kind"].annotation)


# --- the overview: the parts the recorded answers do not reach --------------------------------------


def statements(built) -> list[tuple]:
    return [(s.form, s.text, s.label) for s in built.overview.statements]


def reworded(old: str, new: str) -> ea.TextCard:
    """The text card of 1012.00 with another pair of wordings."""
    (card,) = [e for e in answer(["1012.00"]).positions[0].elements if e.kind == "text"]
    return ea.TextCard(**{**card.model_dump(), "from_text": old, "to_text": new, "difference": ea.word_difference(old, new)})


def test_a_position_without_a_confirmed_value_has_no_name_and_no_statement() -> None:
    data = briefs()
    data["1012.00"]["records"][1]["tax_points"] = "17.6"  # confirmed nowhere; its text change is
    both = answer(["1012.00", "1745.00"], brief=data)
    assert [e.kind for e in both.positions[0].elements][:2] == ["notice", "text"]
    assert {p for s in both.overview.statements for p in s.positions} == {"1745.00"}
    assert answer(["1012.00"], brief=data).overview is None
    stale = answer(["1012.00", "1745.00"], status=ea.Currency(stale=["1012.00"]))
    assert {p for s in stale.overview.statements for p in s.positions} == {"1745.00"}


def test_without_an_approved_date_a_change_is_stated_without_one() -> None:
    assert statements(answer(["1012.00"]))[1] == (
        "text_changed", "Der Text ändert sich in der Spalte «Bemerkungen»: «01.02.2022» wird durch «01.02.2026» ersetzt.", "berechnet"
    )
    kept, undated = answer(["1012.00"]).overview.statements
    assert [s.kind for s in kept.sources] == ["full_list_pdf"] * 2  # what no sentence carries shows its card's originals
    assert [s.kind for s in undated.sources] == ["amendment_pdf", "full_list_xlsx", "full_list_xlsx"]
    dated = statements(answer(["1012.00"], approvals=[DATE_1012]))
    assert dated[1][1].startswith("Ab dem 1. Juli 2026 ändert sich der Text in der Spalte «Bemerkungen»: ")
    # the sentence proves the date, the amendment and the two cells the change
    dated_sources = answer(["1012.00"], approvals=[DATE_1012]).overview.statements[1].sources
    assert [s.kind for s in dated_sources] == ["commentary_pdf", *(s.kind for s in undated.sources)]


@pytest.mark.parametrize("old,new", [
    ("Gemäss Version 1, gültig ab 2022.", "Gemäss Version 2, gültig ab 2026."),  # two places
    ("Einmal pro Tag.", "Einmal pro Tag und Auftrag."),  # words only put in
    ("Siehe «alt».", "Siehe neu."),  # a quotation mark in the changed words
    ("a b c d e f g h", "i j k l m n o p"),  # too long to name
])
def test_a_wording_not_changed_at_one_place_is_only_said_to_have_changed(old, new) -> None:
    said = ea._changed(reworded(old, new), [])
    assert said.text == "Der Text ändert sich in der Spalte «Bemerkungen»."


def test_the_console_knows_the_same_forms_of_the_overview() -> None:
    console = (Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "lib" / "evidence.ts").read_text(encoding="utf-8")
    slots = dict(re.findall(r"^const (POINTS|DAY|CODES|PLACE) = String\.raw`(.*?)`;$", console, re.M))
    block = re.search(r"export const STATEMENT_FORMS = \{(.*?)\} as const;", console, re.S)
    assert block is not None and set(slots) == {"POINTS", "DAY", "CODES", "PLACE"}
    forms = dict(re.findall(r"^\s*(\w+): String\.raw`(.*?)`,$", block.group(1), re.M))
    for name, pattern in slots.items():
        forms = {form: text.replace("${" + name + "}", pattern) for form, text in forms.items()}
    assert forms == ea.STATEMENT_FORMS
    assert typing.get_args(ea.StatementForm) == tuple(ea.STATEMENT_FORMS)
    computed = re.search(r"const COMPUTED_FORMS: StatementForm\[\] = \[(.*?)\];", console)
    assert computed is not None and tuple(re.findall(r'"(\w+)"', computed.group(1))) == ea.COMPUTED_FORMS
    needed = re.search(r"const FORM_APPROVALS: .*? = \{(.*?)\};", console)
    assert needed is not None and {k: int(n) for k, n in re.findall(r"(\w+): (\d)", needed.group(1))} == ea.FORM_APPROVALS


def test_the_console_knows_the_approved_forms_and_what_stands_with_them() -> None:
    console = (Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "lib" / "evidence.ts").read_text(encoding="utf-8")
    day = re.search(r"^const DAY = String\.raw`(.*?)`;$", console, re.M).group(1)
    headings = re.search(r"export const STATEMENT_HEADINGS = \{(.*?)\} as const;", console, re.S).group(1)
    assert {k: v.replace("${DAY}", day) for k, v in re.findall(r"^\s*(\w+): String\.raw`(.*?)`,$", headings, re.M)} == ea.forms.HEADINGS
    names = lambda block: re.findall(r'"(\w+)"', re.search(rf"export const {block}: StatementForm\[\] = \[(.*?)\];", console, re.S).group(1))  # noqa: E731
    assert set(names("APPROVED_FORMS")) == set(ea.STATEMENT_FORMS) & set(ea.forms.WORDING)
    assert names("EDITORIAL_FORMS") == list(ea.forms.EDITORIAL)
    w = ea.forms.WORDING
    for text in (w["list_text_below"]["lead"], w["contents_only"]["note"], w["position_set"]["card"], *ea.forms.TABLE_HEAD,
                 w["reference_edition"]["before"], w["reference_edition"]["after"]):
        assert f'"{text}"' in console
