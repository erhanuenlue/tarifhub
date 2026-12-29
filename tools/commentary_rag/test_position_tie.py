"""Where the commentary ties a passage to the asked position (position_tie.py): invented texts, then the counts over the
author's judgements in the repository. No network, no model."""

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

import position_tie as pt

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "docs/evidence/2026-12-29-position-check/scripts"


def rec(section, text, edition="2099-01-01", title=None):
    return {"edition": edition, "section": section, "text": text, "section_title": title}


R = {
    "a1": rec("2.1", "2.1 Position 9001.00 «Mondstaub» wird neu aufgenommen. Sie ist nicht kumulierbar mit 9002.00."),
    "a2": rec("2.1", "Die Position ist auf Vollmond beschränkt."),
    "b1": rec("2.2", "2.2 Tarif Die Grundgebühr sinkt um CHF 5.-."),
    "b2": rec("2.2", "Betroffen sind die Zuschläge."),
    "b3": rec("2.2", "9003.00, 9004.50"),
    "c1": rec("2.3", "Die Position 9005.00 «Grundgebühr» kostet 21 TP."),
    "d1": rec("2.4", "Das Handbuch wird revidiert. Es kostet 9001.00 TP und CHF 9002.00."),
    "e1": rec("3.1", "3.1 Sternenlicht im Praxislabor. Der Antrag wurde abgelehnt."),
    "f1": rec("2.1", "Die Position 9001.00 gilt weiter.", edition="2098-01-01"),
}


def kind(cited, code, designation="", records=R):
    return pt.tie(cited, {"bag_code": code, "designation": designation}, records).kind


@pytest.mark.parametrize(("cited", "code", "want"), [
    (["a1"], "9001.00", "cited"),
    (["a1"], "9002.00", "cited"),        # printed is not the same as meant: no release by code
    (["a2"], "9001.00", "completed"),    # another passage of the section
    (["b1"], "9004.50", "completed"),    # the list below the section
    (["b1"], "9005.00", "completed"),    # by the short name the commentary ties to the number elsewhere
    (["b2"], "9001.00", "none"),
    (["d1"], "9001.00", "none"),         # an amount is no position
    (["d1"], "9002.00", "none"),
    ([], "9001.00", "none"),
    (["gone"], "9001.00", "none"),
])  # fmt: skip
def test_kinds(cited, code, want):
    assert kind(cited, code) == want


def test_the_designation_is_a_hint_and_no_tie():
    assert kind(["e1"], "9010.00", "Sternenlicht, quantitativ") == "designation"
    assert kind(["e1"], "9010.00", "Stern, quantitativ") == "none"  # five letters are no name


def test_ranges_and_short_numbers():
    assert pt.prints("Positionen 1901.00 - 1901.40 «X»", "1901.10")
    assert not pt.prints("Positionen 1901.00 - 1901.40 «X»", "1901.50")
    assert pt.prints("Positionen 1774 Amyloid 1776 Hyperphos", "1776.00")
    assert not pt.prints("im Jahr 1776 wurde", "1776.00")
    assert not pt.prints("mit 1776 Taxpunkten", "1776.00")
    assert not pt.prints("11776.00", "1776.00")


def test_a_heading_that_stands_in_no_passage_ties_its_section_and_adds_no_passage():
    records = {"h1": rec("2.7", "Die Limitation entfällt.", title="Position 9009.00 «Sonnenwind»"), **R}
    assert pt.tie(["h1"], {"bag_code": "9009.00"}, records) == pt.Tie("completed", "heading", ())
    without = {"h1": {k: v for k, v in records["h1"].items() if k != "section_title"}}
    assert kind(["h1"], "9009.00", records=without) == "none"  # a record without a title is read all the same


def test_evidence_holds_the_section_and_every_place_that_prints_the_position_and_stays_in_the_edition():
    assert pt.tie(["a2"], {"bag_code": "9001.00"}, R).evidence == ("a1",)
    assert pt.tie(["b1"], {"bag_code": "9005.00"}, R).evidence == ("b2", "b3", "c1")
    many = R | {f"z{n}": rec(f"5.{n}", "Siehe 9001.00.") for n in range(9)}
    assert len(pt.tie(["a2"], {"bag_code": "9001.00"}, many).evidence) == 10  # every place, not the first few


def test_the_evidence_is_in_the_commentarys_order_whatever_the_order_of_the_records():
    ids = ["2099-01-01/p3/s2.4/1", "2099-01-01/p4/s2.4/1", "2099-01-01/p4/s2.4/2", "2099-01-01/p4/s2.4/fn1", "2099-01-01/p5/s2.4/1"]
    records = {i: rec("2.4", f"9001.00 {i}") for i in ids}
    for order in (ids, ids[::-1], sorted(ids, key=lambda i: i[::-1])):
        shuffled = {i: records[i] for i in order}
        assert list(pt.tie([ids[2]], {"bag_code": "9001.00"}, shuffled).evidence) == [ids[0], ids[1], ids[3], ids[4]]


def test_passages_without_a_section_are_no_section_together():
    records = {"n1": rec(None, "Vorwort."), "n2": rec(None, "Die Position 9001.00 fehlt.")}
    found = pt.tie(["n1"], {"bag_code": "9001.00"}, records)
    assert (found.kind, found.evidence) == ("none", ("n2",))


def test_with_several_positions_the_nearest_counts_and_the_evidence_of_all_is_kept():
    asked = [{"bag_code": "9003.00"}, {"bag_code": "9001.00"}]
    found = pt.together(["a1"], asked, R)
    assert (found.kind, found.evidence) == ("cited", ("a2", "b3"))
    assert pt.together(["a1"], [], R).kind == "none"


# --- the counts of the evidence page, from the author's judgements in the repository -----------------


def test_the_counts_over_the_authors_judgements_are_those_of_the_page():
    sys.path.insert(0, str(SCRIPTS))
    import tie_counts  # noqa: PLC0415 - the script lives beside its evidence page

    recorded = json.loads((SCRIPTS.parent / "tie-counts.json").read_text(encoding="utf-8"))
    assert tie_counts.counts() == recorded
    first = Counter({(r["class"], r["verdict"]): r["statements"] for r in recorded["entry_14"]})
    assert first["cited", "belegt"] == 35
    assert first["completed", "teilweise"] == 28
    assert not any(n for (kind, verdict), n in first.items() if kind == "none" and verdict == "belegt")
