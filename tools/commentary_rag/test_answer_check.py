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

import product_evidence as pe
from test_change_brief import brief, build_three
from test_change_brief import env  # noqa: F401 - the shared repository fixture
from test_product_evidence import (
    AUFTRAGSTAXE,
    EXCERPTS,
    JUL,
    MICROARRAY,
    RECORDS,
    S22_1,
    S24_1,
    S25_5,
    S25_7,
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
    assert withheld(claims, [three], citations=()) == [("value", 3), ("validity_date", 5)]


def test_each_date_of_a_three_edition_brief_belongs_to_its_own_step(three):
    claims = [
        "Position 4700.00 sinkt per 1. April 2026 von 21.6 TP auf 19.0 TP und per 1. Juli 2026 von "
        "19.0 TP auf 16.6 TP.",
        "Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 19.0 TP und per 1. April 2026 von "
        "19.0 TP auf 16.6 TP.",
    ]
    assert withheld(claims, [three], citations=()) == [("validity_date", 1)]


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
    position = {**MICROARRAY, "valid_from": JUL}
    claims = [
        "Die Textänderung der Position 6107.35 gilt ab 1. Juli 2026.",
        "Die Textänderung der Position 6107.35 gilt ab 1. Januar 2026.",
    ]
    assert withheld(claims, [position], citations=()) == [("validity_date", 1)]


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
    assert withheld(["Position 8888.00 entfällt per 1. Juli 2026."], [REMOVED], citations=()) == [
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
    assert withheld(claims, three_both, citations=()) == [("validity_date", 1)]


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
    assert withheld(claims, [position], citations=()) == [("validity_date", 1)]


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

# --- the console's date check ---------------------------------------------------------------------

CONSOLE = Path(__file__).resolve().parents[2] / "apps/tarifguard/tests/fixtures/analyst-dates.json"


def _synthetic_run(run_id: str, position: Mapping, claims: list, passages: list) -> dict:
    """An agent run as the API returns it, around hand-written claims (no model call): its
    verification is what product_evidence.verify, the service's check, says about them."""
    records = {pid: RECORDS[pid] for pid in passages}
    answer = {"status": "answered", "claims": claims, "missing_evidence": []}
    question = f"Was hat sich zum 1. Juli 2026 bei der Position {position['bag_code']} geändert?"
    return {
        "run_id": run_id,
        "brief_run_id": None,
        "created_at": "2026-12-03T00:00:00+00:00",
        "provider": {"route": "local", "model": "synthetisch, kein Modellaufruf", "base": "none"},
        "question": question,
        "editions": [JUL],
        "outcome": "answer",
        "status": "answered",
        "detail": None,
        "answer": answer,
        "passages": [
            {
                "passage_id": pid,
                "edition": JUL,
                "page": r["page"],
                "section": r["section"],
                "section_title": r["section_title"],
                "text": r["text"],
                "document_sha256": None,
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
        "verification": pe.verify(answer, [position], records, list(records), EXCERPTS),
        "cost_usd": 0,
        "elapsed_ms": 0,
        "books": {"ledger": "none", "limit_usd": 0},
    }


def console_fixture() -> dict:
    return {
        "_provenance": (
            "Synthetic, 2026-12-03: hand-written claims over the synthetic passages and brief "
            "items of tools/commentary_rag/test_product_evidence.py (no model call, no BAG "
            "document). Each verification is product_evidence.verify's output; "
            "test_answer_check.py re-derives this file and fails when it differs."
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
                    "citations": [S25_5],
                },
                {
                    "text": "Laut Kommentar gilt die Senkung der Position 4700.00 ab 1. Juli 2026.",
                    "citations": [S25_7],
                },
            ],
            [S24_1, S25_5, S25_7],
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
    held = {k: [(w["kind"], w["index"]) for w in v["verification"]["withheld"]] for k, v in fixture.items() if k != "_provenance"}
    assert held == {
        "comparison": [("validity_date", 0), ("validity_citation", 2)],
        "open": [("validity_open", 1)],
    }
    assert json.loads(CONSOLE.read_text(encoding="utf-8")) == fixture
