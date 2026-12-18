"""The answer check's tax-point steps and effective dates (Erhan's request of 2026-12-03).

Offline regressions at the public seam, product_evidence.verify: each stated tax-point step is
checked against the official record of the position it is asserted for, an amount is never read as
a position, a step whose position the wording leaves open is withheld as not checkable, and a
claimed effective date must be the date from which the brief's official edition applies the
change (decision, publication and edition dates are not effective dates). Expected values are
hand-written literals of the fixtures, never recomputed by the code under test.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import product_evidence as pe
import second_check
from test_answer_gate import judges
from test_change_brief import brief, build_three
from test_change_brief import env  # noqa: F401 - the shared repository fixture
from test_product_evidence import (
    AUFTRAGSTAXE,
    EXCERPTS,
    JUL,
    MICROARRAY,
    MICROARRAY_CONTENT,
    RECORDS,
    S22_1,
    S24_1,
    S24_3,
    S25_5,
    S25_7,
    S41_1,
    SCREENING,
)

APR = "2026-04-01"
# An added position (no value before) and a removed one (no value after), as the brief gives them
ADDED = {
    "requested": "1779.00",
    "code": "1779",
    "bag_code": "1779.00",
    "status": "added",
    "designation": None,
    "valid_from": JUL,
    "changes": [{"field": "tax_points", "from_value": None, "to_value": "73.3"}],
    "text_changes": [],
    "checks": [
        {"source": "official_amendment", "edition": JUL, "status": "confirmed", "page": 30}
    ],
    "commentary": [],
    "coverage": [],
    "open_points": [],
    "notes": [],
}
REMOVED = {
    **ADDED,
    "requested": "8888.00",
    "code": "8888",
    "bag_code": "8888.00",
    "status": "removed",
    "valid_from": None,
    "changes": [{"field": "tax_points", "from_value": "12.5", "to_value": None}],
    "checks": [],
}


def withheld(claims, positions, citations=(S25_5,), earlier=None):
    """(kind, index) of every withheld claim; each claim cites the given passages."""
    answer = {
        "status": "answered",
        "claims": [{"text": text, "citations": list(citations)} for text in claims],
        "missing_evidence": [],
    }
    result = pe.verify(
        answer, positions, RECORDS, [S24_1, S25_5, S25_7], EXCERPTS, earlier=earlier
    )
    return [(w["kind"], w["index"]) for w in result["withheld"]]


# --- tax-point steps ------------------------------------------------------------------------


def test_an_amount_written_like_a_position_number_is_still_checked():
    # "1620.00" has the form of a position number but is an amount (TP follows): no exemption
    assert withheld(["Position 4700.00 sinkt von 1620.00 TP auf 16.6 TP."], [AUFTRAGSTAXE]) == [
        ("value", 0)
    ]
    assert withheld(["Position 4700.00 sinkt von 1620.0 TP auf 16.6 TP."], [AUFTRAGSTAXE]) == [
        ("value", 0)
    ]


def test_a_genuine_unselected_position_does_not_exempt_a_selected_one():
    wrong = "Position 4700.00 sinkt von 21.6 TP auf 19.0 TP, ähnlich wie Position 1779.00."
    right = "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP, ähnlich wie Position 1779.00."
    assert withheld([wrong, right], [AUFTRAGSTAXE]) == [("value", 0)]


def test_a_step_asserted_for_two_positions_must_hold_for_both():
    both = "Die Positionen 4700.00 und 1368.00 steigen beide von 59.4 TP auf 64.4 TP."
    assert withheld([both], [AUFTRAGSTAXE, SCREENING]) == [("value", 0)]


def test_paired_steps_stay_and_swapped_ones_are_withheld():
    claims = [
        "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP und Position 1368.00 steigt von 59.4 TP "
        "auf 64.4 TP.",
        "Die Positionen 4700.00 und 1368.00 ändern sich von 21.6 TP auf 16.6 TP beziehungsweise "
        "von 59.4 TP auf 64.4 TP.",
        "Position 4700.00 steigt von 59.4 TP auf 64.4 TP und Position 1368.00 sinkt von 21.6 TP "
        "auf 16.6 TP.",
        "Die Positionen 4700.00 und 1368.00 ändern sich von 59.4 TP auf 64.4 TP beziehungsweise "
        "von 21.6 TP auf 16.6 TP.",
    ]
    assert withheld(claims, [AUFTRAGSTAXE, SCREENING]) == [("value", 2), ("value", 3)]


def test_a_true_denial_stays_beside_a_true_step_of_another_position():
    claim = (
        "Die Taxpunkte der Position 6107.35 wurden nicht geändert; Position 4700.00 sinkt von "
        "21.6 TP auf 16.6 TP."
    )
    assert withheld([claim], [MICROARRAY, AUFTRAGSTAXE]) == []


def test_an_invented_step_of_an_added_or_removed_position_is_withheld_without_an_error():
    assert withheld(["Position 1779.00 steigt von 70.0 TP auf 73.3 TP."], [ADDED]) == [
        ("value", 0)
    ]
    assert withheld(["Position 8888.00 sinkt von 12.5 TP auf 10.0 TP."], [REMOVED]) == [
        ("value", 0)
    ]
    # what the brief says stays: the added position's value, the removed one's last value
    assert withheld(["Position 1779.00 ist neu und hat 73.3 TP."], [ADDED]) == []


def test_a_step_whose_position_the_wording_leaves_open_is_not_checkable():
    # two positions, a step in a statement of its own: which one it belongs to is not said
    claim = (
        "Die Positionen 4700.00 und 1368.00 werden angepasst; die Taxpunkte steigen von 59.4 TP "
        "auf 64.4 TP."
    )
    assert withheld([claim], [AUFTRAGSTAXE, SCREENING]) == [("uncheckable", 0)]


def test_a_continuation_belongs_to_the_one_position_its_sentence_names():
    claim = (
        "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP und steigt dann von 59.4 TP auf 64.4 TP."
    )
    assert withheld([claim], [AUFTRAGSTAXE, SCREENING]) == [("value", 0)]


def test_a_step_belongs_to_the_positions_named_last_before_it():
    # the shapes of correct answers the agent gave on 2 December 2026, which must stay shown: a
    # heading naming both positions, then a clause about one; an unselected pair right before the
    # step; one clause per position, the first by designation
    claims = [
        "Zusammenhang zwischen 1368.00 und 4700.00: Die Erhöhung von 1368.00 gleicht aus, dass die "
        "Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP sinkt.",
        "Wegen der Senkung der Auftragstaxe sinkt die Kumulierbarkeit der Zuschläge 4707.10 und "
        "4707.20 von 18 auf 13 TP.",
        "Die Reduktion der Auftragstaxe von 21.6 TP auf 16.6 TP wird durch eine Erhöhung für die "
        "Position 1368.00 von 59.4 TP auf 64.4 TP ausgeglichen.",
        "Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 16.6 TP, die Taxpunkte des "
        "Screenings steigen von 59.4 TP auf 64.4 TP.",
    ]
    assert withheld(claims, [AUFTRAGSTAXE, SCREENING]) == []


def test_a_step_stated_by_designation_is_checked():
    assert withheld(["Die Auftragstaxe sinkt von 21.6 TP auf 19.0 TP."], [AUFTRAGSTAXE]) == [
        ("value", 0)
    ]
    assert withheld(["Die Auftragstaxe sinkt von 21.6 TP auf 16.6 TP."], [AUFTRAGSTAXE]) == []


def test_a_designation_found_by_casefolding_keeps_its_place_in_the_text():
    # casefold() turns "ß" into "ss": the mention must still point into the original text
    position = {**AUFTRAGSTAXE, "designation": "Straßenzulage"}
    text = "Die Größe der Straßenzulage steigt; die STRASSENZULAGE auch."
    assert sorted(at for at, _end, _p in pe._mentions(text, [position])) == [
        text.index("Straßenzulage"),
        text.index("STRASSENZULAGE"),
    ]


def test_a_step_in_a_claim_that_names_no_position_is_still_checked():
    # one selected position: an unnamed step can only be its own; with two, which one is open
    claims = [
        "Die Taxpunkte sinken von 21.6 TP auf 99.0 TP.",
        "Die Taxpunkte sinken von 21.6 TP auf 16.6 TP.",
    ]
    assert withheld(claims, [AUFTRAGSTAXE]) == [("value", 0)]
    assert withheld(
        ["Die Taxpunkte steigen von 59.4 TP auf 64.4 TP."], [AUFTRAGSTAXE, SCREENING]
    ) == [("uncheckable", 0)]


def test_a_position_named_in_parentheses_is_not_the_subject_of_the_step():
    aside = "Position 4700.00 (nicht zu verwechseln mit Position 1368.00) {} von {} TP auf {} TP."
    claims = [
        aside.format("steigt", "59.4", "64.4"),
        aside.format("sinkt", "21.6", "16.6"),
        "Die Positionen 4700.00 (Auftragstaxe) und 1368.00 ändern sich von 21.6 TP auf 16.6 TP "
        "beziehungsweise von 59.4 TP auf 64.4 TP.",
    ]
    assert withheld(claims, [AUFTRAGSTAXE, SCREENING]) == [("value", 0)]


def test_a_number_pair_without_tax_points_is_no_tax_point_step():
    # the correction of a legal reference (6107.35) states no step; a pair stated as a fall does
    assert withheld(["Position 6107.35: Berichtigung der SR-Nummer 11.11 → 811.11."], [MICROARRAY]) == []
    assert withheld(["Position 4700.00 sinkt von 21.6 auf 19.0."], [AUFTRAGSTAXE]) == [("value", 0)]


def test_a_step_stated_in_missing_evidence_is_checked_too():
    answer = {
        "status": "answered",
        "claims": [],
        "missing_evidence": [
            "Es fehlt ein Beleg dafür, warum Position 4700.00 von 21.6 TP auf 99.0 TP gesunken ist.",
            "Es fehlt ein Beleg dafür, warum Position 4700.00 von 21.6 TP auf 16.6 TP gesunken ist.",
        ],
    }
    result = pe.verify(answer, [AUFTRAGSTAXE], RECORDS, [S24_1, S25_5, S25_7], EXCERPTS)
    assert [(w["where"], w["index"], w["kind"]) for w in result["withheld"]] == [
        ("missing_evidence", 0, "value")
    ]


@pytest.fixture
def three(tmp_path, env, capsys, monkeypatch):  # noqa: F811 - the fixture imported above
    """4700.00 from the synthetic three-edition repository: 21.6 (January), 19.0 (April) and
    16.6 TP (July), each step confirmed by its own edition's amendment."""
    env["manifest"] = build_three(tmp_path / "three")
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'three' / 'al.db'}")
    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]
    return auftragstaxe


def test_each_step_of_a_three_edition_brief_is_checked_against_its_own_edition(three):
    claims = [
        "Position 4700.00 sinkt im April von 21.6 TP auf 19.0 TP.",
        "Position 4700.00 sinkt im Juli von 19.0 TP auf 16.6 TP.",
        "Position 4700.00 sinkt insgesamt von 21.6 TP auf 16.6 TP.",
        "Position 4700.00 sinkt von 21.6 TP auf 18.0 TP.",
        "Die Senkung der Position 4700.00 von 21.6 TP auf 19.0 TP gilt ab 1. April 2026.",
        "Die Senkung der Position 4700.00 von 19.0 TP auf 16.6 TP gilt ab 1. April 2026.",
    ]
    assert withheld(claims, [three]) == [("value", 3), ("validity_date", 5)]


def test_each_date_of_a_three_edition_brief_belongs_to_its_own_step(three):
    claims = [
        "Position 4700.00 sinkt per 1. April 2026 von 21.6 TP auf 19.0 TP und per 1. Juli 2026 von "
        "19.0 TP auf 16.6 TP.",
        "Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 19.0 TP und per 1. April 2026 von "
        "19.0 TP auf 16.6 TP.",
    ]
    assert withheld(claims, [three]) == [("validity_date", 1)]


# --- effective dates --------------------------------------------------------------------------


def test_a_claimed_effective_date_must_be_the_one_of_the_official_edition():
    # January to July: 4700.00 changes with the July edition. S25_5 names 4700.00 (related) but
    # carries no date; S25_7 carries "per 1. Juli 2026" for 1368.00 only (unrelated)
    position = {**AUFTRAGSTAXE, "valid_from": JUL}
    january = "Die Senkung der Position 4700.00 gilt ab 1. Januar 2026."
    july = "Die Senkung der Position 4700.00 tritt per 1. Juli 2026 in Kraft."
    assert withheld([january], [position]) == [("validity_date", 0)]
    assert withheld([july], [position]) == []
    assert withheld([july], [position], citations=(S25_7,)) == [("validity_citation", 0)]


def test_a_text_change_applies_from_the_later_edition():
    # cited by section 4.1, the passage that carries 6107.35's change by content
    position = {**MICROARRAY_CONTENT, "valid_from": JUL}
    claims = [
        "Die Textänderung der Position 6107.35 gilt ab 1. Juli 2026.",
        "Die Textänderung der Position 6107.35 gilt ab 1. Januar 2026.",
    ]
    assert withheld(claims, [position], citations=(S41_1,)) == [("validity_date", 1)]


def test_decision_publication_and_edition_dates_are_not_effective_dates():
    position = {**AUFTRAGSTAXE, "valid_from": JUL}
    claims = [
        "Die am 3. März 2026 beschlossene Senkung der Position 4700.00 tritt per 1. Juli 2026 in "
        "Kraft.",
        "Die Änderung der Position 4700.00, publiziert in der AS vom 20. März 2026, gilt ab "
        "1. Juli 2026.",
        "Gegenüber der Fassung vom 1. Januar 2026 gilt für Position 4700.00 ab 1. Juli 2026 ein "
        "neuer Tarif.",
        "Die Senkung der Position 4700.00 gilt ab 3. März 2026.",
    ]
    assert withheld(claims, [position]) == [("validity_date", 3)]


def test_a_step_an_earlier_edition_dates_is_not_dated_to_the_later_one():
    # April's amendment lowers 4700.00 from 21.6 to 16.6 TP; July carries 16.6 TP unchanged
    carried = {
        **AUFTRAGSTAXE,
        "valid_from": JUL,
        "checks": [
            {
                "source": "official_amendment",
                "edition": APR,
                "status": "confirmed",
                "expected": "21.6 -> 16.6",
            }
        ],
    }
    claims = [
        "Die Senkung der Position 4700.00 von 21.6 TP auf 16.6 TP gilt ab 1. April 2026.",
        "Die Senkung der Position 4700.00 von 21.6 TP auf 16.6 TP gilt ab 1. Juli 2026.",
    ]
    assert withheld(claims, [carried]) == [("validity_date", 1)]


def test_a_date_before_the_comparison_is_checked_unless_it_describes_the_old_state():
    position = {**AUFTRAGSTAXE, "valid_from": JUL}
    claims = [
        "Die Senkung der Position 4700.00 gilt ab 1. Juli 2025.",
        "Der seit 1. Juli 2025 geltende Tarif der Position 4700.00 sinkt per 1. Juli 2026 auf "
        "16.6 TP.",
    ]
    assert withheld(claims, [position], earlier="2026-01-01") == [("validity_date", 0)]


def test_mit_wirkung_vom_gives_an_effective_date():
    position = {**AUFTRAGSTAXE, "valid_from": JUL}
    claims = [
        "Die Senkung der Position 4700.00 gilt mit Wirkung vom 1. März 2026.",
        "Die Senkung der Position 4700.00 gilt mit Wirkung vom 1. Juli 2026.",
    ]
    assert withheld(claims, [position]) == [("validity_date", 0)]


def test_a_date_the_brief_leaves_open_is_never_shown_as_checked():
    # a removed position: the brief names no date from which the removal applies
    assert withheld(["Position 8888.00 entfällt per 1. Juli 2026."], [REMOVED]) == [
        ("validity_open", 0)
    ]


# --- round of 4 December: one subject, dates per clause, step formats, frozen steps ---------------


def test_a_step_in_ordinary_german_formats_is_checked():
    claims = [
        "Position 4700.00: Von 21.6 TP auf 99.0 TP.",
        "Position 4700.00: 21.6 Taxpunkte → 99.0 Taxpunkte.",
        "Position 4700.00: Von 21.6 TP auf 16.6 TP.",
        "Position 4700.00: 21.6 Taxpunkte → 16.6 Taxpunkte.",
    ]
    assert withheld(claims, [AUFTRAGSTAXE]) == [("value", 0), ("value", 1)]


def test_the_date_of_a_step_that_names_no_position_belongs_to_the_step_s_position():
    one = [{**AUFTRAGSTAXE, "valid_from": JUL}]
    claims = [
        "Die Taxpunkte sinken von 21.6 TP auf 16.6 TP per 1. Januar 2026.",
        "Die Taxpunkte sinken von 21.6 TP auf 16.6 TP per 1. Juli 2026.",
        # names no position and states no step: about the handbook, not the position (the shape of
        # a correct statement of 2 December)
        "Das Handbuch zur Analysenliste tritt per 1. Januar 2026 in Kraft.",
    ]
    assert withheld(claims, one) == [("validity_date", 0)]


def test_a_date_stated_under_missing_evidence_is_checked_too():
    position = {**AUFTRAGSTAXE, "valid_from": JUL}
    answer = {
        "status": "partial",
        "claims": [],
        "missing_evidence": [
            "Es fehlt ein Beleg dafür, dass die Senkung der Position 4700.00 ab 1. Januar 2026 "
            "gilt.",
            "Es fehlt ein Beleg dafür, dass die Senkung der Position 4700.00 ab 1. Juli 2026 gilt.",
        ],
    }
    result = pe.verify(answer, [position], RECORDS, [S24_1, S25_5, S25_7], EXCERPTS)
    assert [(w["where"], w["index"], w["kind"]) for w in result["withheld"]] == [
        ("missing_evidence", 0, "validity_date")
    ]


@pytest.fixture
def three_both(tmp_path, env, capsys, monkeypatch):  # noqa: F811 - the fixture imported above
    """4700.00 (lowered in April and in July) and 1368.00 (raised in July only) from the synthetic
    three-edition repository."""
    env["manifest"] = build_three(tmp_path / "three")
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'three' / 'al.db'}")
    return brief(env, capsys, "4700.00", "1368.00")["positions"]


def test_each_clause_dates_the_positions_it_names(three_both):
    claims = [
        "Position 4700.00 sinkt per 1. April 2026 von 21.6 TP auf 19.0 TP; Position 1368.00 "
        "steigt per 1. Juli 2026 von 59.4 TP auf 64.4 TP.",
        "Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 19.0 TP; Position 1368.00 "
        "steigt per 1. April 2026 von 59.4 TP auf 64.4 TP.",
    ]
    assert withheld(claims, three_both) == [("validity_date", 1)]


def test_a_step_whose_amendment_prints_only_the_new_value_is_dated_by_the_frozen_records(
    tmp_path,
    env,  # noqa: F811 - the fixture imported above
    capsys,
    monkeypatch,
):
    # April lowers 4700.00 from 21.6 to 16.6 TP and its amendment prints only the new value;
    # July keeps 16.6 TP and its amendment does not list the position
    env["manifest"] = build_three(
        tmp_path / "three", april_tp=16.6, april_sheet=("16.6",), july_sheet=None, july_pair=None
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'three' / 'al.db'}")
    (position,) = brief(env, capsys, "4700.00")["positions"]
    claims = [
        "Die Senkung der Position 4700.00 von 21.6 TP auf 16.6 TP gilt ab 1. April 2026.",
        "Die Senkung der Position 4700.00 von 21.6 TP auf 16.6 TP gilt ab 1. Juli 2026.",
    ]
    assert withheld(claims, [position]) == [("validity_date", 1)]


def test_a_denied_reason_the_brief_finds_is_told_apart_from_an_unsupported_one():
    denied = "Der Kommentar nennt keinen Grund für die Erhöhung der Position 1368.00."
    assert withheld([denied], [SCREENING]) == [("reason", 0)]


FORMS = (
    "von {a} TP auf {b} TP",
    "Von {a} TP auf {b} TP",
    "von {a} Taxpunkten auf {b} Taxpunkte",
    "{a} TP → {b} TP",
    "{a} Taxpunkte → {b} Taxpunkte",
    "{a} -> {b} TP",
)


@pytest.mark.parametrize("where", ["claims", "missing_evidence"])
@pytest.mark.parametrize("subject", ["Position 4700.00 sinkt", "Die Taxpunkte sinken"])
@pytest.mark.parametrize("form", FORMS)
def test_every_form_of_a_step_and_its_date_is_checked(form, subject, where):
    # January to July, 4700.00 alone selected: the right step and date stay, a wrong value or a
    # wrong date is withheld, whatever the form, the subject or the list the statement stands in
    position = {**AUFTRAGSTAXE, "valid_from": JUL}
    texts = [
        f"{subject} {form.format(a='21.6', b=b)} per {day}."
        for b, day in (("16.6", "1. Juli 2026"), ("99.0", "1. Juli 2026"), ("16.6", "1. Januar 2026"))
    ]
    answer = {
        "status": "partial",
        "claims": [{"text": t, "citations": [S25_5]} for t in texts] if where == "claims" else [],
        "missing_evidence": texts if where == "missing_evidence" else [],
    }
    result = pe.verify(answer, [position], RECORDS, [S24_1, S25_5, S25_7], EXCERPTS)
    assert [(w["index"], w["kind"]) for w in result["withheld"]] == [
        (1, "value"),
        (2, "validity_date"),
    ]

# --- net changes across editions, a date per clause, the sign of an amount ------------------------


def _reason(claim: str, positions: list, earlier: str | None = None) -> str:
    """The reason the check gives for withholding the one claim (cited by S25_5)."""
    answer = {
        "status": "answered",
        "claims": [{"text": claim, "citations": [S25_5]}],
        "missing_evidence": [],
    }
    result = pe.verify(answer, positions, RECORDS, [S24_1, S25_5, S25_7], EXCERPTS, earlier=earlier)
    (held,) = result["withheld"]
    return held["reason"]


def _status(claim: str, positions: list, earlier: str | None) -> str:
    """How the console shows the one claim (cited by S25_5): verified, contradicted, not
    checkable, or unsupported (apps/tarifguard/lib/analyst.ts)."""
    answer = {
        "status": "answered",
        "claims": [{"text": claim, "citations": [S25_5]}],
        "missing_evidence": [],
    }
    result = pe.verify(answer, positions, RECORDS, [S24_1, S25_5, S25_7], EXCERPTS, earlier=earlier)
    held = [w["kind"] for w in result["withheld"]]
    if not held:
        return "verified"
    (kind,) = held
    if kind in {"uncheckable", "validity_open"}:
        return "not checkable"
    return "unsupported" if kind in {"validity_citation", "reason_citation"} else "contradicted"


# 4700.00 in three editions: 21.6 TP (January, the earlier edition), 19.0 TP from 1 April 2026 and
# 16.6 TP from 1 July 2026. An edition's own step carries its edition's effective date; the net
# change 21.6 → 16.6 is no edition's step and carries none: it stands only where the statement
# marks it as the change across the editions (in its own clause or in one that states no step),
# and a full effective date in its own clause (other than the earlier edition's, where the span
# may start) contradicts it, a marked one included. A date the check does not read as an
# effective date ("am", "im", "Fassung vom"), a month without a day, an edition word or another
# time word leaves it not checkable, and so does any date where the brief names no edition's own
# step ("unstepped"). With two editions (January and July) the net change is the July edition's
# own step.
@pytest.fixture
def unstepped(three):
    """4700.00 as in "three", from a brief that names no edition's own step (one of an earlier
    derivation): no tax_point_steps, and amendment checks that print only the new value."""
    checks = [
        {**c, "expected": str(c.get("expected") or "").rpartition(" -> ")[2]}
        if c.get("source") == "official_amendment"
        else c
        for c in three.get("checks") or []
    ]
    return {**three, "tax_point_steps": [], "checks": checks}


STEP_FORMS = [
    pytest.param(
        "three", "Position 4700.00 sinkt von 19.0 TP auf 16.6 TP.", "verified", id="own-undated"
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt per 1. Juli 2026 von 19.0 TP auf 16.6 TP.",
        "verified",
        id="own-own-date",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt per 1. April 2026 von 19.0 TP auf 16.6 TP.",
        "contradicted",
        id="own-another-edition-s-date",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt per 1. März 2026 von 19.0 TP auf 16.6 TP.",
        "contradicted",
        id="own-no-edition-s-date",
    ),
    pytest.param(
        "three",
        "Mit der Juli-Fassung sinkt Position 4700.00 von 19.0 TP auf 16.6 TP.",
        "verified",
        id="own-edition-word-not-read",
    ),
    pytest.param(
        "three",
        "Ab Juli sinkt Position 4700.00 von 19.0 TP auf 16.6 TP.",
        "verified",
        id="own-month-without-year-not-read",
    ),
    pytest.param(
        "three", "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.", "not checkable", id="net-bare"
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt insgesamt von 21.6 TP auf 16.6 TP.",
        "verified",
        id="net-insgesamt",
    ),
    pytest.param(
        "three",
        "Über die drei Fassungen sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "verified",
        id="net-over-the-editions",
    ),
    pytest.param(
        "three",
        "Von der ersten bis zur letzten Fassung sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "verified",
        id="net-first-to-last-edition",
    ),
    pytest.param(
        "three",
        "Vom 1. Januar 2026 bis 1. Juli 2026 sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "verified",
        id="net-span-of-dates",
    ),
    pytest.param(
        "three",
        "Von Januar bis Juli 2026 sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "verified",
        id="net-span-of-months",
    ),
    pytest.param(
        "three",
        "Von der Januar-Fassung bis zur Juli-Fassung sinkt Position 4700.00 von 21.6 TP auf "
        "16.6 TP.",
        "verified",
        id="net-span-of-editions",
    ),
    pytest.param(
        "three",
        "Gegenüber der Fassung vom 1. Januar 2026 sinkt Position 4700.00 insgesamt von 21.6 TP "
        "auf 16.6 TP.",
        "verified",
        id="net-insgesamt-against-the-earlier-edition",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt per 1. April 2026 von 21.6 TP auf 19.0 TP und per 1. Juli 2026 "
        "von 19.0 TP auf 16.6 TP, insgesamt also von 21.6 TP auf 16.6 TP.",
        "verified",
        id="net-insgesamt-after-the-dated-steps",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 16.6 TP.",
        "contradicted",
        id="net-last-edition-s-date",
    ),
    pytest.param(
        "three",
        "Mit Wirkung ab 1. Juli 2026 sinkt 4700.00 von 21.6 TP auf 16.6 TP.",
        "contradicted",
        id="net-mit-wirkung-ab",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt per 01.07.2026 von 21.6 TP auf 16.6 TP.",
        "contradicted",
        id="net-numeric-date",
    ),
    pytest.param(
        "three",
        "Die Senkung der Position 4700.00 von 21.6 TP auf 16.6 TP gilt ab 1. Juli 2026.",
        "contradicted",
        id="net-gilt-ab",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt per 1. April 2026 von 21.6 TP auf 16.6 TP.",
        "contradicted",
        id="net-middle-edition-s-date",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt per 1. März 2026 von 21.6 TP auf 16.6 TP.",
        "contradicted",
        id="net-no-edition-s-date",
    ),
    pytest.param(
        "three",
        "Per 1. Juli 2026 sinkt Position 4700.00 insgesamt von 21.6 TP auf 16.6 TP.",
        "contradicted",
        id="net-insgesamt-with-a-full-date",
    ),
    pytest.param(
        "three",
        "Ab Juli 2026 sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-month-and-year",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt im Juli 2026 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-im-month-and-year",
    ),
    pytest.param(
        "three",
        "Ab Juli sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-month-without-year",
    ),
    pytest.param(
        "three",
        "Mit der Juli-Fassung sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-edition-word",
    ),
    pytest.param(
        "three",
        "Mit der Fassung vom 1. Juli 2026 sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-edition-s-publication-date",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt am 1. Juli 2026 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-am-date",
    ),
    pytest.param(
        "three",
        "Seit Sommer 2026 sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-season",
    ),
    pytest.param(
        "three",
        "Mit der letzten Anpassung sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-last-adjustment",
    ),
    pytest.param(
        "three",
        "Ab Juli sinkt Position 4700.00 insgesamt von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-insgesamt-with-a-month",
    ),
    pytest.param(
        "three",
        "Mit der Juli-Fassung sinkt Position 4700.00 insgesamt von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-insgesamt-with-an-edition-word",
    ),
    pytest.param(
        "three",
        "Vom 1. April 2026 bis 1. Juli 2026 sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-span-not-from-the-earlier-edition",
    ),
    pytest.param(
        "three",
        "Gegenüber der Fassung vom 1. Januar 2026 sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-against-the-earlier-edition-only",
    ),
    pytest.param(
        "three",
        "Seit 1. Januar 2026 sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-earlier-edition-s-date",
    ),
    pytest.param(
        "both",
        "Position 1368.00 steigt insgesamt von 59.4 TP auf 64.4 TP, Position 4700.00 sinkt von "
        "21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-insgesamt-of-another-step",
    ),
    pytest.param(
        "both",
        "Über die drei Fassungen hinweg, vom 1. Januar 2026 bis 1. Juli 2026, sinkt Position "
        "4700.00 von 21.6 TP auf 16.6 TP.",
        "verified",
        id="net-mark-in-a-clause-of-its-own",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP, gültig ab 1. Juli 2026.",
        "not checkable",
        id="net-date-behind-a-comma",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt insgesamt von 21.6 TP auf 16.6 TP, und zwar per 1. Juli 2026.",
        "not checkable",
        id="net-insgesamt-date-behind-a-comma",
    ),
    pytest.param(
        "three",
        "Position 4700.00 sinkt insgesamt von 21.6 TP auf 16.6 TP; die Senkung gilt ab 1. Juli "
        "2026.",
        "not checkable",
        id="net-insgesamt-dated-in-the-next-part",
    ),
    pytest.param(
        "both",
        "Per 1. Juli 2026 steigt Position 1368.00 von 59.4 TP auf 64.4 TP und sinkt Position "
        "4700.00 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="net-date-ahead-of-und",
    ),
    pytest.param(
        "unstepped",
        "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="unstepped-net-bare",
    ),
    pytest.param(
        "unstepped",
        "Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 16.6 TP.",
        "not checkable",
        id="unstepped-net-dated",
    ),
    pytest.param(
        "unstepped",
        "Position 4700.00 sinkt insgesamt von 21.6 TP auf 16.6 TP.",
        "verified",
        id="unstepped-net-insgesamt",
    ),
    pytest.param(
        "two", "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.", "verified", id="two-undated"
    ),
    pytest.param(
        "two",
        "Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 16.6 TP.",
        "verified",
        id="two-own-date",
    ),
    pytest.param(
        "two",
        "Position 4700.00 sinkt per 1. April 2026 von 21.6 TP auf 16.6 TP.",
        "contradicted",
        id="two-another-date",
    ),
    pytest.param(
        "two",
        "Ab Juli sinkt Position 4700.00 von 21.6 TP auf 16.6 TP.",
        "verified",
        id="two-month-without-year-not-read",
    ),
]


@pytest.mark.parametrize(("editions", "claim", "expected"), STEP_FORMS)
def test_a_step_and_its_date_are_judged_by_the_edition_that_applies_the_step(
    editions, claim, expected, request
):
    if editions == "two":
        positions = [AUFTRAGSTAXE]
    elif editions == "both":  # 4700.00 as in "three", and 1368.00 raised in July only
        positions = request.getfixturevalue("three_both")
    else:  # "three", or "unstepped": a brief that names no edition's own step
        positions = [request.getfixturevalue(editions)]
    assert _status(claim, positions, "2026-01-01") == expected


def test_the_reason_names_the_steps_a_net_change_sums_up(three, unstepped):
    net = (
        "Laut Brief ist 21.6 → 16.6 von 4700.00 kein Schritt einer Fassung, sondern die "
        "Gesamtänderung über mehrere Fassungen (die Schritte 21.6 → 19 ab 1. April 2026 und "
        "19 → 16.6 ab 1. Juli 2026); "
    )
    dated = "Mit Wirkung ab 1. Juli 2026 sinkt 4700.00 von 21.6 TP auf 16.6 TP."
    bare = "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP."
    tied = "Mit der Juli-Fassung sinkt Position 4700.00 insgesamt von 21.6 TP auf 16.6 TP."
    assert _reason(dated, [three], "2026-01-01") == (
        net + "sie gilt ab keinem Stichtag, die Aussage nennt 1. Juli 2026."
    )
    assert _reason(bare, [three], "2026-01-01") == (
        net + "die Aussage weist sie nicht als Gesamtänderung aus (etwa mit «insgesamt»), der "
        "Taxpunkt-Schritt ist nicht geprüft."
    )
    assert _reason(tied, [three], "2026-01-01") == (
        net + "die Aussage bezieht sie auf «Juli-Fassung», der Taxpunkt-Schritt ist nicht geprüft."
    )
    later = (
        "Position 4700.00 sinkt insgesamt von 21.6 TP auf 16.6 TP; die Senkung gilt ab 1. Juli "
        "2026."
    )
    assert _reason(later, [three], "2026-01-01") == (
        "Der Brief nennt kein Datum, ab dem die Gesamtänderung 21.6 → 16.6 von 4700.00 gilt: sie "
        "fasst die Schritte 21.6 → 19 ab 1. April 2026 und 19 → 16.6 ab 1. Juli 2026 zusammen; das "
        "Datum der Aussage ist nicht geprüft."
    )
    # a brief that names no edition's own step: the reason claims none
    assert _reason(dated, [unstepped], "2026-01-01") == (
        "Laut Brief ist 21.6 → 16.6 von 4700.00 die Gesamtänderung über mehrere Fassungen, deren "
        "einzelne Schritte der Brief nicht nennt; die Aussage weist sie nicht als Gesamtänderung "
        "aus (etwa mit «insgesamt»), der Taxpunkt-Schritt ist nicht geprüft."
    )


def test_a_date_after_its_step_behind_a_comma_stays_unbound(three):
    # a date set off by commas after a step ("..., gültig ab 1. April 2026, und ...") is not bound
    # to the step before it: a date shared by both steps reads the same way, so binding it would
    # let a shared wrong date pass. In either order the dates are not checkable
    claims = [
        "Position 4700.00 sinkt von 21.6 TP auf 19.0 TP, gültig ab 1. April 2026, und von 19.0 TP "
        "auf 16.6 TP, gültig ab 1. Juli 2026.",
        "Position 4700.00 sinkt von 21.6 TP auf 19.0 TP, gültig ab 1. Juli 2026, und von 19.0 TP "
        "auf 16.6 TP, gültig ab 1. April 2026.",
    ]
    assert withheld(claims, [three]) == [("validity_open", 0), ("validity_open", 1)]


def test_a_date_belongs_to_the_one_step_of_its_own_clause(three):
    # a date per clause: each step with its own date in its own clause, the position named twice,
    # stays, and is contradicted with the dates swapped. One date beside two steps of different
    # editions may belong to either: the evidence cannot establish which, so it is not checkable;
    # a date that neither step has is contradicted
    claims = [
        "Position 4700.00 sinkt per 1. April 2026 von 21.6 TP auf 19.0 TP, und Position 4700.00 "
        "sinkt per 1. Juli 2026 von 19.0 TP auf 16.6 TP.",
        "Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 19.0 TP, und Position 4700.00 "
        "sinkt per 1. April 2026 von 19.0 TP auf 16.6 TP.",
        "Position 4700.00 sinkt von 21.6 TP auf 19.0 TP und per 1. April 2026 von 19.0 TP auf "
        "16.6 TP.",
        "Position 4700.00 sinkt per 1. April 2026 von 21.6 TP auf 19.0 TP und von 19.0 TP auf "
        "16.6 TP.",
        "Position 4700.00 sinkt von 21.6 TP auf 19.0 TP und per 1. März 2026 von 19.0 TP auf "
        "16.6 TP.",
    ]
    assert withheld(claims, [three]) == [
        ("validity_date", 1),
        ("validity_open", 2),
        ("validity_open", 3),
        ("validity_date", 4),
    ]
    assert _reason(claims[2], [three]) == (
        "Die Aussage lässt offen, zu welcher Änderung das Datum 1. April 2026 gehört: laut Brief "
        "gilt der Schritt 21.6 → 19.0 von 4700.00 ab 1. April 2026, der Schritt 19.0 → 16.6 von "
        "4700.00 ab 1. Juli 2026; das Datum der Aussage ist nicht geprüft."
    )


def test_two_positions_joined_by_a_comma_and_und_keep_each_its_own_date(three_both):
    # a date per clause of two positions: 4700.00 is lowered in April (21.6 → 19.0 TP), 1368.00
    # raised in July (59.4 → 64.4 TP)
    claims = [
        "Position 4700.00 sinkt per 1. April 2026 von 21.6 TP auf 19.0 TP, und Position 1368.00 "
        "steigt per 1. Juli 2026 von 59.4 TP auf 64.4 TP.",
        "Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 19.0 TP, und Position 1368.00 "
        "steigt per 1. April 2026 von 59.4 TP auf 64.4 TP.",
    ]
    assert withheld(claims, three_both) == [("validity_date", 1)]


def test_a_sign_belongs_to_its_amount_and_a_mark_of_open_role_leaves_the_step_unchecked():
    # the sign of an amount: 4700.00 goes from 21.6 to 16.6 TP. A sign written directly before an
    # amount ("-", the minus sign "−", "+") is part of it, before either amount of either form, so
    # the step is checked with it. A hyphen or dash set apart from the number may be a sign or a dash: a step
    # the brief lacks under both readings is contradicted, one it has under either is not
    # checkable. A mark joined to the number before it (a range or a difference), or two amounts
    # joined by one, leave the step not checkable
    claims = [
        "Position 4700.00: -21.6 TP → 16.6 TP.",
        "Position 4700.00: −21.6 TP → 16.6 TP.",
        "Position 4700.00: 21.6 TP → -16.6 TP.",
        "Position 4700.00: 21.6 TP → −16.6 TP.",
        "Position 4700.00 sinkt von −21.6 TP auf 16.6 TP.",
        "Position 4700.00 sinkt von 21.6 TP auf -16.6 TP.",
        "Position 4700.00: 21.6 TP → +99.0 TP.",
        "Position 4700.00: - 21.6 TP → 99.0 TP.",
        "Position 4700.00: 21.6 TP → – 99.0 TP.",
        "Position 4700.00: - 21.6 TP → 16.6 TP.",
        "Position 4700.00: 21.6 TP → - 16.6 TP.",
        "Position 4700.00 – 21.6 TP → 16.6 TP.",
        "Position 4700.00: 19.0-21.6 TP → 16.6 TP.",
        "Position 4700.00: 21.6-16.6 TP.",
        "Position 4700.00: 21.6 TP – 16.6 TP.",
    ]
    assert withheld(claims, [AUFTRAGSTAXE]) == [("value", n) for n in range(9)] + [
        ("uncheckable", n) for n in range(9, 15)
    ]
    assert _reason(claims[1], [AUFTRAGSTAXE]).startswith(
        "Der Brief hat diesen Taxpunkt-Schritt nicht: -21.6 → 16.6 (4700.00); belegt sind"
    )
    assert _reason(claims[7], [AUFTRAGSTAXE]).startswith(
        "Der Brief hat diesen Taxpunkt-Schritt nicht: 21.6 → 99.0 (4700.00); belegt sind"
    )
    assert _reason(claims[10], [AUFTRAGSTAXE]) == (
        "Die Aussage lässt offen, ob ein Strich bei den Taxpunkt-Beträgen ein Vorzeichen, einen "
        "Bereich, eine Differenz oder einen Gedankenstrich bezeichnet; der Taxpunkt-Schritt ist "
        "nicht geprüft."
    )


def test_a_dash_joins_two_tax_point_amounts_never_a_position_number(three_both):
    # a dash joins two amounts only where the second is a tax-point amount: before the next
    # position's number, a count or a date it joins none, and each step on either side of it is
    # checked like any other
    claims = [
        "4700.00 liegt neu bei 16.6 TP – 1368.00 steigt von 59.4 TP auf 64.4 TP.",
        "4700.00 liegt neu bei 16.6 TP – 1368.00 steigt von 59.4 TP auf 99.0 TP.",
        "4700.00 sinkt von 19.0 TP auf 16.6 TP – 1368.00 steigt von 59.4 TP auf 64.4 TP.",
        "4700.00 sinkt von 19.0 TP auf 99.0 TP – 1368.00 steigt von 59.4 TP auf 64.4 TP.",
        "4700.00 sinkt von 19.0 TP auf 16.6 TP – 1368.00 steigt von 59.4 TP auf 99.0 TP.",
        "4700.00 sinkt von 19.0 TP auf 16.6 TP – 3 weitere Positionen bleiben gleich.",
        "4700.00 sinkt von 19.0 TP auf 99.0 TP – 3 weitere Positionen bleiben gleich.",
        "4700.00 sinkt von 19.0 TP auf 16.6 TP – 1. Juli 2026.",
    ]
    assert withheld(claims, three_both) == [
        ("value", 1),
        ("value", 3),
        ("value", 4),
        ("value", 6),
    ]


def test_every_signed_notation_that_was_right_stays():
    # marks beside the amounts of a right step: the hyphen of the arrow "->", explicit plus signs,
    # a bullet, a signed difference beside the step and a franc amount ("CHF 5.-") leave it as it is
    claims = [
        "Position 4700.00: 21.6 TP → 16.6 TP.",
        "Position 4700.00 sinkt 21.6 -> 16.6 TP.",
        "Position 4700.00: +21.6 TP → +16.6 TP.",
        "- Position 4700.00: 21.6 TP → 16.6 TP.",
        "Position 4700.00 sinkt um -5 TP von 21.6 TP auf 16.6 TP.",
        "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP (−5 TP).",
        "Die Auftragstaxe 4700.00 sinkt um CHF 5.- (von 21.6 TP auf 16.6 TP).",
    ]
    assert withheld(claims, [AUFTRAGSTAXE]) == []


# --- the console's date check ---------------------------------------------------------------------

CONSOLE = Path(__file__).resolve().parents[2] / "apps/tarifguard/tests/fixtures/analyst-dates.json"
COMMENTARY = "fe1856df9f7d0023aac52e13dc61a0055a7105b4810f18cc8822366625af5105"  # of 1 July 2026


def _synthetic_run(run_id: str, position: Mapping, claims: list, passages: list) -> dict:
    """An agent run as the API returns it, around hand-written claims (no model call): the release
    gate (answer_gate.gate) with two stand-in judges that support everything they read, so what is
    not released here is what the code checks stop."""
    records = {pid: {"context": "", **RECORDS[pid]} for pid in passages}
    answer = {"status": "answered", "claims": claims, "missing_evidence": []}
    question = f"Was hat sich zum 1. Juli 2026 bei der Position {position['bag_code']} geändert?"
    gated = answer_gate.gate(
        answer,
        positions=[position],
        records=records,
        supplied=list(records),
        excerpts=EXCERPTS,
        anchors=[],
        editions=[JUL],
        earlier=None,
        judges=judges(),
        second=second_check.BASELINE,
    )
    gated.verification["source_check"] |= {"latency_s": None, "cost_usd": None}  # nobody ran
    return {
        "run_id": run_id,
        "brief_run_id": None,
        "created_at": "2026-12-03T00:00:00+00:00",
        "provider": {"route": "local", "model": "synthetisch, kein Modellaufruf", "base": "none"},
        "question": question,
        "editions": [JUL],
        "outcome": "answer",
        "detail": None,
        "answer": gated.answer,
        "passages": [
            {
                "passage_id": pid,
                "edition": JUL,
                "page": r["page"],
                "section": r["section"],
                "section_title": r["section_title"],
                "text": r["text"],
                "context": None,
                "document_sha256": COMMENTARY,  # a place the console can open (#194)
                "how": "initial",
                "rank": n,
            }
            for n, (pid, r) in enumerate(records.items(), start=1)
        ],
        "searches": [],
        "calls": [],
        "evidence": {
            "mode": "brief",
            "question": question,
            "facts": "",
            "seeded": [],
            "follow_ups": [],
            "agent_search_rounds": 0,
            "search": {"source": "passage_index", "schema": "analyst_index", "revision": 0},
            "uncovered": [],
            "searches": {"budget": 2, "service": 0, "model": 0, "left": 2},
        },
        "verification": gated.verification,
        "cost_usd": 0,
        "elapsed_ms": 0,
        "books": {"ledger": "none", "limit_usd": 0},
    }


def console_fixture() -> dict:
    return {
        "_provenance": (
            "Synthetic, 2026-12-03: hand-written claims over the synthetic passages and brief "
            "items of tools/commentary_rag/test_product_evidence.py (no model call, no BAG "
            "document). Each answer and verification is the release gate's output (answer_gate.gate, "
            "issue #182) with two stand-in judges that support every claim; test_answer_check.py "
            "re-derives this file and fails when it differs."
        ),
        # January to July 2026: 4700.00 changes with the July edition
        "comparison": _synthetic_run(
            "synthetisch-4700.00",
            {**AUFTRAGSTAXE, "valid_from": JUL},
            [
                {
                    "text": "Die Senkung der Position 4700.00 von 21.6 TP auf 16.6 TP gilt ab "
                    "1. Januar 2026.",
                    "citations": [S24_1],
                },
                {
                    "text": "Die Senkung der Position 4700.00 tritt per 1. Juli 2026 in Kraft.",
                    "citations": [S25_5, S24_3],
                },
                {
                    "text": "Laut Kommentar gilt die Senkung der Position 4700.00 ab 1. Juli 2026.",
                    "citations": [S25_7],
                },
            ],
            [S24_1, S24_3, S25_5, S25_7],
        ),
        # a removed position: the brief names no date from which the removal applies
        "open": _synthetic_run(
            "synthetisch-8888.00",
            REMOVED,
            [
                {
                    "text": "Position 8888.00 ist in der späteren Fassung nicht mehr gelistet.",
                    "citations": [S22_1],
                },
                {"text": "Position 8888.00 entfällt per 1. Juli 2026.", "citations": [S22_1]},
            ],
            [S22_1],
        ),
    }


def test_the_console_shows_what_the_service_check_says_about_dates():
    fixture = console_fixture()
    held = {
        k: [(w["cause"], w["index"]) for w in v["verification"]["not_released"]]
        for k, v in fixture.items()
        if k != "_provenance"
    }
    assert held == {
        "comparison": [("brief_unconfirmed", 0), ("citation_unrelated", 2)],
        "open": [("number_not_in_citation", 0), ("uncheckable", 1)],
    }
    assert json.loads(CONSOLE.read_text(encoding="utf-8")) == fixture


# --- claims without a citation, single tax-point values, "unverändert" and "gestrichen" (#135) -----


def _held(claims: list[dict], positions: list, missing: tuple[str, ...] = ()) -> list[dict]:
    """Every withheld statement of one answer, after checking that the answer was not rewritten."""
    answer = {"status": "answered", "claims": claims, "missing_evidence": list(missing)}
    before = json.dumps(answer, sort_keys=True)
    result = pe.verify(answer, positions, RECORDS, [S24_1, S25_5, S25_7], EXCERPTS)
    assert json.dumps(answer, sort_keys=True) == before
    return result["withheld"]


def test_a_claim_without_a_citation_is_withheld_with_its_text_kept():
    text = "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP."
    (held,) = _held([{"text": text, "citations": []}], [AUFTRAGSTAXE])
    assert (held["where"], held["index"], held["kind"], held["text"]) == ("claims", 0, "uncited", text)
    assert held["reason"] == "Die Aussage zitiert keine Passage; sie ist nicht belegt."
    # the same claim with a citation stays, and missing evidence carries no citations by design
    assert _held([{"text": text, "citations": [S25_5]}], [AUFTRAGSTAXE]) == []
    assert _held([], [AUFTRAGSTAXE], missing=("Keine Passage nennt ein Inkrafttreten.",)) == []


def test_a_wrong_single_tax_point_value_of_a_position_of_the_brief_is_withheld():
    wrong = "Die Auftragstaxe (4700.00) beträgt neu 15.6 TP."
    (held,) = _held([{"text": wrong, "citations": [S25_5]}], [AUFTRAGSTAXE])
    assert (held["kind"], held["text"], held["positions"]) == ("single_value", wrong, ["4700.00"])
    assert held["reason"] == (
        "Der Brief hat für 4700.00 keinen Taxpunktwert 15.6; belegt ist 4700.00: Taxpunkte "
        "21.6 → 16.6; Änderungsdokument S. 25."
    )
    right = "Die Auftragstaxe (4700.00) beträgt neu 16.6 TP."
    assert _held([{"text": right, "citations": [S25_5]}], [AUFTRAGSTAXE]) == []


def test_a_changed_position_called_unchanged_is_withheld():
    claim = "Die Taxpunkte der Position 4700.00 bleiben unverändert."
    (held,) = _held([{"text": claim, "citations": [S25_5]}], [AUFTRAGSTAXE])
    assert (held["kind"], held["text"]) == ("position_status", claim)
    assert held["reason"] == (
        "Der Brief belegt eine Änderung: 4700.00: Taxpunkte 21.6 → 16.6; Änderungsdokument S. 25."
    )


def test_a_kept_position_called_struck_is_withheld():
    claim = "Die Position 4700.00 wird per 1. Juli 2026 gestrichen."
    (held,) = _held([{"text": claim, "citations": [S25_5]}], [AUFTRAGSTAXE])
    assert (held["kind"], held["text"]) == ("position_status", claim)
    assert held["reason"] == (
        "Der Brief führt 4700.00 in der späteren Ausgabe weiter; gestrichen ist sie nicht."
    )


def test_true_values_differences_and_other_amounts_stay():
    claims = [
        "Position 4700.00 sinkt um 5 TP auf 16.6 TP.",  # a difference, and the right new value
        "Die Auftragstaxe wird neu mit 16.6 TP vergütet.",
        "Die Auftragstaxe betrug 21.6 TP.",  # the value before the change
        "Der Antrag des Labors von 10 TP wurde nicht übernommen.",  # no value of the position
        "Position 1779.00 beträgt 99.0 TP.",  # a position the brief does not cover
    ]
    assert withheld(claims, [AUFTRAGSTAXE]) == []
    # a value of the earlier edition stated as the new one is wrong
    assert withheld(["Position 4700.00 sinkt auf 21.6 TP."], [AUFTRAGSTAXE]) == [
        ("single_value", 0)
    ]


def test_a_value_belongs_to_the_position_its_own_segment_names():
    right = "Position 4700.00 sinkt auf 16.6 TP und Position 1368.00 steigt auf 64.4 TP."
    swapped = "Position 4700.00 sinkt auf 64.4 TP und Position 1368.00 steigt auf 16.6 TP."
    assert withheld([right, swapped], [AUFTRAGSTAXE, SCREENING]) == [("single_value", 1)]


def test_a_wrong_single_value_under_missing_evidence_is_withheld_too():
    held = _held([], [AUFTRAGSTAXE], missing=("Offen ist, warum 4700.00 neu 15.6 TP beträgt.",))
    assert [(w["where"], w["kind"]) for w in held] == [("missing_evidence", "single_value")]


def test_true_statements_of_an_unchanged_tariff_or_a_struck_position_stay():
    claims = [
        "Die Taxpunkte der Position 6107.35 bleiben unverändert.",  # only its text changed
        "Die Gesamtvergütung für 4700.00 und 1368.00 bleibt unverändert.",  # a total
        "Position 8888.00 wird gestrichen.",  # removed in the later edition
        "Bei 6107.35 wurde der Verweis auf SR 11.11 gestrichen.",  # a part of the text
        "Position 4700.00 wird nicht gestrichen.",  # negated
        "Offen ist, ob 4700.00 unverändert bleibt.",  # an open question
        "Position 4700.00 sinkt, Position 9999.00 wird gestrichen.",  # another position is struck
    ]
    assert withheld(claims, [AUFTRAGSTAXE, SCREENING, MICROARRAY, REMOVED]) == []
    # a position whose text changed is not unchanged as a whole
    assert withheld(["Position 6107.35 bleibt unverändert."], [MICROARRAY]) == [
        ("position_status", 0)
    ]


# --- the correction round of the review of 0bd6761 (#135) ----------------------------------------


def test_a_wrong_value_in_every_value_form_is_withheld():
    claims = [
        "Die Auftragstaxe wird neu mit 15.6 TP vergütet.",  # R1: "neu mit"
        "Ab 1. Juli 2026 beträgt die Auftragstaxe 21.6 TP.",  # R2: the earlier value, dated
        "Die Auftragstaxe bleibt insgesamt unverändert.",  # R4: "insgesamt" is no total here
        "Im Brief wird die Auftragstaxe genannt. Diese Position wird gestrichen.",  # R5
    ]
    assert withheld(claims, [AUFTRAGSTAXE]) == [
        ("single_value", 0),
        ("single_value", 1),
        ("position_status", 2),
        ("position_status", 3),
    ]
    # the dated value of its own edition stays
    assert withheld(["Ab 1. Juli 2026 beträgt die Auftragstaxe 16.6 TP."], [AUFTRAGSTAXE]) == []


def test_a_value_or_a_status_stated_for_positions_named_together_holds_for_each():
    both = "Die Positionen 4700.00 und 1368.00 liegen neu bei 64.4 TP."  # R3
    assert withheld([both], [AUFTRAGSTAXE, SCREENING]) == [("single_value", 0)]
    struck = "Die Positionen 4700.00 und 8888.00 werden gestrichen."
    assert withheld([struck], [AUFTRAGSTAXE, REMOVED]) == [("position_status", 0)]


def test_the_amount_of_a_change_is_no_value_of_the_position():
    # R6: the passage states the cut of 5 TP
    assert withheld(["Die Senkung der Auftragstaxe beträgt 5 TP."], [AUFTRAGSTAXE]) == []


def test_a_removed_position_has_no_new_value():
    # R7
    (held,) = _held([{"text": "Position 8888.00 beträgt neu 10 TP.", "citations": [S25_5]}], [REMOVED])
    assert (held["kind"], held["reason"]) == (
        "single_value",
        "Der Brief führt 8888.00 in der späteren Ausgabe nicht mehr; einen neuen Taxpunktwert hat "
        "sie nicht.",
    )


def test_an_earlier_value_stated_as_the_new_one_is_named_as_such():
    # R8
    (held,) = _held([{"text": "Position 4700.00 sinkt auf 21.6 TP.", "citations": [S25_5]}], [AUFTRAGSTAXE])
    assert held["reason"] == (
        "Der Brief hat 21.6 als früheren Taxpunktwert von 4700.00, nicht als neuen; belegt ist "
        "4700.00: Taxpunkte 21.6 → 16.6; Änderungsdokument S. 25."
    )


# --- the four regressions of the correction round, on Erhan's list for #144 -------------------------


def test_a_wrong_new_value_of_the_one_selected_position_is_withheld():
    # regression 1: "diese Position" with nothing named before falls back to the one position
    assert withheld(["Diese Position sinkt auf 21.6 TP."], [AUFTRAGSTAXE]) == [("single_value", 0)]


def test_each_value_is_dated_only_by_its_own_clause():
    # regression 2: the date of the second predicate does not date the first value
    claim = "Die Auftragstaxe betrug 21.6 TP und ab 1. Juli 2026 beträgt sie 16.6 TP."
    assert withheld([claim], [AUFTRAGSTAXE]) == []


def test_unchanged_said_of_another_subject_is_no_status_of_the_position():
    # regression 3: the designation is the subject of the second sentence, not the position
    claim = "Die Auftragstaxe sinkt auf 16.6 TP. Die Bezeichnung bleibt unverändert."
    assert withheld([claim], [AUFTRAGSTAXE]) == []


def test_a_negated_value_is_not_read_as_stated():
    # regression 4: "nicht" is no word of an inverted subject
    assert withheld(["Die Auftragstaxe beträgt nicht 59.4 TP."], [AUFTRAGSTAXE]) == []


# --- the three-position control of #167: the tariff of 6107.35 beside its text change ---------------

# The control's positions as the persisted comparison gives them: 4700.00 21.6 -> 16.6 TP, 1368.00
# 59.4 -> 64.4 TP, 6107.35 with 1620 TP in both editions and only its Limitationen text changed.
CONTROL = [AUFTRAGSTAXE, SCREENING, MICROARRAY_CONTENT]


def _control(*missing: str, records: Mapping = RECORDS) -> list[dict]:
    """Every withheld statement of an answer to the control, with the passages the run supplied:
    the commentary on 4700.00 and 1368.00, and section 4.1, which carries the change of 6107.35."""
    answer = {"status": "partial", "claims": [], "missing_evidence": list(missing)}
    supplied = [S24_1, S25_5, S25_7, S41_1]
    return pe.verify(answer, CONTROL, records, supplied, EXCERPTS, earlier="2026-01-01")["withheld"]


def test_an_unchanged_tariff_said_in_its_own_subordinate_clause_stays():
    # run ca-20261212T185233Z-3aeac273 (local model), missing evidence 4, verbatim and true:
    # "unverändert" is said of the tariff in its own "dass" clause, the Limitation in another
    true = (
        "Es fehlt eine Belegung für die Aussage, dass die Änderung in der Limitation von 6107.35 "
        "eine Änderung des Tarifs darstellt, da die verifizierten Angaben besagen, dass der Tarif "
        "unverändert bleibt."
    )
    assert _control(true) == []


def test_a_denied_tariff_change_in_its_own_subordinate_clause_stays():
    # the same run, missing evidence 1, verbatim and true: the "da" clause denies a change of the
    # tariff of 6107.35 alone; 1368.00 stands in the main clause, and the conjunct after "und"
    # states the Limitation change, it does not deny it
    true = (
        "Es fehlt eine direkte Erklärung für den dokumentierten Zusammenhang zwischen den "
        "Änderungen bei Position 1368.00 und 6107.35, da die Position 6107.35 keine Änderung im "
        "Tarif hat und die Änderung in der Limitation nur eine Redaktionssache ist."
    )
    assert _control(true) == []


def test_the_two_statements_stay_in_the_other_words_of_their_forms():
    # the few words a form leaves open say the same thing, and each statement is true of 6107.35
    true = (
        "Es fehlt eine Erklärung für den Zusammenhang zwischen den Änderungen bei den Positionen "
        "1368.00 und 6107.35, weil Position 6107.35 keine Änderung im Tarif hat und die Änderung "
        "in der Limitation lediglich eine Redaktionssache ist.",
        "Es fehlt eine direkte Erklärung für den dokumentierten Zusammenhang zwischen den "
        "Änderungen bei Position 4700.00 und 6107.35, da die Position 6107.35 keine Änderung im "
        "Tarif hat.",
        "Es fehlt ein Beleg für die Aussage, dass die Änderung in der Limitation von Position "
        "6107.35 eine Änderung des Tarifs darstellt, weil die verifizierten Angaben besagen, dass "
        "der Tarif unverändert bleibt.",
    )
    assert _control(*true) == []


def test_the_control_s_denial_of_the_documented_link_stays_withheld():
    # runs ca-20261212T183801Z-8c0177df (missing evidence 0) and ca-20261212T185233Z-3aeac273
    # (missing evidence 0), verbatim and false: the passage they name states the link itself
    # ("... indem der Tarif für die Position 1368.00 ... erhöht wird, da die Auftragstaxe ...
    # reduziert wird")
    false = (
        "Der dokumentierte Zusammenhang zwischen den Änderungen bei Positionen 4700.00 und 1368.00 "
        "wird nur indirekt durch die Begründung in der Passage 2026-07-01/p6/s2.5/5 erklärt, aber "
        "keine explizite Verknüpfung zwischen den beiden Positionen wird direkt dargelegt.",
        "Der dokumentierte Zusammenhang zwischen den Änderungen bei Position 4700.00 und 1368.00 "
        "wird nur indirekt durch die Begründung in der Passage 2026-07-01/p6/s2.5/5 erwähnt, aber "
        "keine explizite Verknüpfung zwischen den beiden Positionen wird dargestellt.",
    )
    held = _control(*false)
    assert [(w["index"], w["kind"], w["positions"]) for w in held] == [
        (0, "relationship", ["4700.00", "1368.00"]),
        (1, "relationship", ["4700.00", "1368.00"]),
    ]
    assert {w["reason"] for w in held} == {
        "Passage 2026-07-01/p6/s2.5/5 nennt 4700.00 und 1368.00 zusammen."
    }


# False statements of the kinds the two forms touch: each is withheld before and after them.
STILL_WITHHELD = (
    # the plain forms
    ("Zwischen den Positionen 4700.00 und 1368.00 ist kein Zusammenhang dokumentiert.", "relationship"),
    ("Die Taxpunkte der Position 4700.00 bleiben unverändert.", "position_status"),
    ("Die Position 4700.00 wird per 1. Juli 2026 gestrichen.", "position_status"),
    ("Die Auftragstaxe (4700.00) beträgt neu 15.6 TP.", "single_value"),
    ("Für die Position 4700.00 ist keine Änderung dokumentiert.", "change"),
    ("Position 6107.35 bleibt unverändert.", "position_status"),
    # "unverändert" in a clause of its own: of a tariff that changed, or of the text
    ("Es ist belegt, dass der Tarif von 4700.00 unverändert bleibt.", "position_status"),
    (
        "Die verifizierten Angaben besagen, dass die Limitation von 6107.35 unverändert bleibt.",
        "position_status",
    ),
    (
        "Die verifizierten Angaben besagen, dass Limitation und Tarif von 6107.35 unverändert "
        "bleiben.",
        "position_status",
    ),
    # the other clause says that the text stays, or denies its change
    (
        "Der Tarif von 6107.35 bleibt unverändert, da auch die Limitation gleich bleibt.",
        "position_status",
    ),
    (
        "Zu 6107.35 ist belegt, dass der Tarif unverändert bleibt und die Änderung der Limitation "
        "nicht erfolgt ist.",
        "position_status",
    ),
    ("Position 6107.35 hat keine Änderung im Tarif, da die Limitation dieselbe ist.", "change"),
    # a denied change that covers the text too
    (
        "Es fehlt eine Erklärung, da die Position 6107.35 keine Änderung im Tarif hat und keine "
        "Änderung in der Limitation.",
        "change",
    ),
    (
        "Es fehlt eine Erklärung, da die Position 6107.35 keine Änderung im Tarif hat und die "
        "Änderung in der Limitation nicht belegt ist.",
        "change",
    ),
    (
        "Es fehlt eine Erklärung, da die Position 6107.35 keine Änderung im Tarif hat und ebenso "
        "wenig eine Änderung der Limitation.",
        "change",
    ),
    (
        "Es gibt keine Belege, dass sich die Limitation von 6107.35 geändert hat, da der Tarif von "
        "6107.35 nicht geändert wurde.",
        "change",
    ),
    # a denied tariff change of a position whose tariff changed, named in the denial or before it
    (
        "Es fehlt eine Erklärung zu 6107.35, da die Position 1368.00 keine Änderung im Tarif hat.",
        "change",
    ),
    (
        "Bei Position 4700.00 gibt es nichts, da wie bei 6107.35 keine Änderung der Taxpunkte "
        "erfolgte.",
        "change",
    ),
    # The six statements of the review of this change (Codex, 2026-12-13): a rule that read the
    # tariff's clause apart from the rest of its sentence let each of them pass.
    # 6107.35 only compared with, the denial is about 4700.00
    (
        "Beim Vergleich mit 6107.35 zeigt sich für 4700.00, dass der Tarif wie bei 6107.35 nicht "
        "geändert wurde.",
        "change",
    ),
    (
        "Der Tarif von 6107.35 wurde nicht geändert; wie bei 6107.35 gilt auch für 4700.00, dass "
        "der Tarif nicht geändert wurde.",
        "change",
    ),
    # a second negation, or one verb, that reaches the text change
    (
        "Bei 6107.35 wurde der Tarif nicht geändert und es ist nicht belegt, dass die Limitation "
        "angepasst wurde.",
        "change",
    ),
    (
        "Im Brief zu 6107.35 fehlen die Änderung der Taxpunkte und die Änderung der Limitation.",
        "change",
    ),
    # "unverändert" said of the Limitation by a pronoun, and a change said not to have happened
    (
        "Für die Limitation von 6107.35 zeigt das Änderungsdokument, dass sie wie der Tarif "
        "unverändert bleibt.",
        "position_status",
    ),
    (
        "Der Tarif von 6107.35 bleibt unverändert, da die Änderung der Limitation ausblieb.",
        "position_status",
    ),
    # the words of a form with one fact of the brief against them: the tariff of its own position
    # changed (1368.00, 4700.00), or its own position is not one of the two whose link is open
    (
        "Es fehlt eine direkte Erklärung für den dokumentierten Zusammenhang zwischen den "
        "Änderungen bei Position 1368.00 und 6107.35, da die Position 1368.00 keine Änderung im "
        "Tarif hat und die Änderung in der Limitation nur eine Redaktionssache ist.",
        "change",
    ),
    (
        "Es fehlt eine direkte Erklärung für den dokumentierten Zusammenhang zwischen den "
        "Änderungen bei Position 4700.00 und 1368.00, da die Position 6107.35 keine Änderung im "
        "Tarif hat.",
        "change",
    ),
    (
        "Es fehlt eine Belegung für die Aussage, dass die Änderung in der Limitation von 4700.00 "
        "eine Änderung des Tarifs darstellt, da die verifizierten Angaben besagen, dass der Tarif "
        "unverändert bleibt.",
        "position_status",
    ),
    # a form with one word more is no longer the form
    (
        "Es fehlt eine direkte Erklärung für den dokumentierten Zusammenhang zwischen den "
        "Änderungen bei Position 1368.00 und 6107.35, da die Position 6107.35 wie 1368.00 keine "
        "Änderung im Tarif hat.",
        "change",
    ),
    (
        "Es fehlt eine direkte Erklärung für den dokumentierten Zusammenhang zwischen den "
        "Änderungen bei Position 1368.00 und 6107.35, da auch die Position 6107.35 keine Änderung "
        "im Tarif hat und die Änderung in der Limitation nur eine Redaktionssache ist.",
        "change",
    ),
    (
        "Es fehlt eine Belegung für die Aussage, dass die Änderung in der Limitation von 6107.35 "
        "eine Änderung des Tarifs darstellt, da die verifizierten Angaben besagen, dass auch der "
        "Tarif unverändert bleibt.",
        "position_status",
    ),
    # and so is a form with a sentence after it: "Dasselbe" carries its denial on to 4700.00, whose
    # tariff changed, or its "unverändert" on to the Limitation, whose text changed
    (
        "Es fehlt eine direkte Erklärung für den dokumentierten Zusammenhang zwischen den "
        "Änderungen bei Position 1368.00 und 6107.35, da die Position 6107.35 keine Änderung im "
        "Tarif hat. Dasselbe gilt für 4700.00.",
        "change",
    ),
    (
        "Es fehlt eine Belegung für die Aussage, dass die Änderung in der Limitation von 6107.35 "
        "eine Änderung des Tarifs darstellt, da die verifizierten Angaben besagen, dass der Tarif "
        "unverändert bleibt. Dasselbe gilt für die Limitation.",
        "position_status",
    ),
)


@pytest.mark.parametrize(("false", "kind"), STILL_WITHHELD)
def test_false_statements_of_the_same_kinds_stay_withheld(false, kind):
    assert [w["kind"] for w in _control(false)] == [kind]


def test_a_form_whose_passages_say_otherwise_stays_withheld():
    # the verbatim statement of the run against other passages. Where a supplied passage names the
    # two positions together, their link is documented; where the passage that carries the change
    # of 6107.35 does not call it editorial, "nur eine Redaktionssache" has no support.
    statement = (
        "Es fehlt eine direkte Erklärung für den dokumentierten Zusammenhang zwischen den "
        "Änderungen bei Position 1368.00 und 6107.35, da die Position 6107.35 keine Änderung im "
        "Tarif hat und die Änderung in der Limitation nur eine Redaktionssache ist."
    )
    together = "Die Positionen 1368.00 und 6107.35 werden gemeinsam angepasst."
    plain = "In einigen Positionen wird der Verweis auf das MedBG (SR 811.11) angepasst."
    for text in (together, plain):
        records = {**RECORDS, S41_1: {**RECORDS[S41_1], "text": text}}
        assert [w["kind"] for w in _control(statement, records=records)] == ["change"]
