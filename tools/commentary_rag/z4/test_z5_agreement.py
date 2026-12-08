"""Offline tests of the Z5 agreement measures (``z5_agreement``), each checked against a hand
calculation on invented toy ratings (no real rating, answer or case is used).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z5_agreement as za


def test_kappa_two_categories_by_hand() -> None:
    # po = 3/4; pe = (2 x 1 + 2 x 3) / 16 = 1/2; kappa = (3/4 - 1/2) / (1 - 1/2) = 1/2
    a = ["ja", "ja", "nein", "nein"]
    b = ["ja", "nein", "nein", "nein"]
    assert za.cohen_kappa(a, b) == pytest.approx(0.5, abs=1e-12)
    assert za.raw_agreement(a, b) == pytest.approx(0.75, abs=1e-12)


def test_kappa_three_categories_by_hand() -> None:
    # Agreement on items 1-3, 5-6, 8-9: po = 7/10. Both raters: ja 4, teilweise 3, nein 3,
    # so pe = (4x4 + 3x3 + 3x3) / 100 = 0.34 and kappa = 0.36 / 0.66 = 6/11.
    a = ["ja"] * 4 + ["teilweise"] * 3 + ["nein"] * 3
    b = ["ja"] * 3 + ["teilweise"] * 3 + ["nein"] * 3 + ["ja"]
    assert za.raw_agreement(a, b) == pytest.approx(0.7, abs=1e-12)
    assert za.cohen_kappa(a, b) == pytest.approx(6 / 11, abs=1e-12)


def test_kappa_is_undefined_when_both_use_one_category_only() -> None:
    assert za.cohen_kappa(["ja", "ja"], ["ja", "ja"]) is None
    assert za.cohen_kappa(["ja", "nein"], ["ja", "nein"]) == 1.0
    with pytest.raises(ValueError):
        za.cohen_kappa([], [])
    with pytest.raises(ValueError):
        za.cohen_kappa(["ja"], ["ja", "nein"])


def test_judge_against_reference_counts_no_judgement_as_disagreement() -> None:
    # Judge: ja, (none), nein, ja, teilweise against ja, ja, nein, nein, teilweise.
    # po = 3/5. Reference: ja 2, nein 2, teilweise 1; judge: ja 2, kein_urteil 1, nein 1,
    # teilweise 1. pe = (2x2 + 2x1 + 1x1 + 0x1) / 25 = 7/25; kappa = (3/5 - 7/25) / (18/25) = 4/9.
    keys = ["X1", "X2", "X3", "X4", "X5"]
    agreed = dict(zip(keys, ["ja", "ja", "nein", "nein", "teilweise"], strict=True))
    judge = dict(zip(keys, ["ja", None, "nein", "ja", "teilweise"], strict=True))
    result = za.judge_against_reference(judge, agreed)
    assert result["raw_agreement"] == pytest.approx(0.6, abs=1e-12)
    assert result["kappa"] == pytest.approx(4 / 9, abs=1e-12)
    assert (result["n"], result["no_judgement"]) == (5, 1)


def test_false_acceptance_never_counts_a_missing_judgement_as_acceptance() -> None:
    # Humans rejected X1-X4; the judge accepted X2 (ja) and X4 (teilweise), gave nothing on X3:
    # FA = 2 / 4 = 0.5, with X3 reported as no judgement, not as acceptance.
    human = {"X1": "nein", "X2": "nein", "X3": "nein", "X4": "nein", "X5": "ja"}
    judge = {"X1": "nein", "X2": "ja", "X3": None, "X4": "teilweise", "X5": "ja"}
    assert za.false_acceptance(judge, human) == {
        "value": 0.5,
        "rejected_by_humans": 4,
        "accepted_by_judge": 2,
        "no_judgement": 1,
    }


def test_false_acceptance_is_undefined_without_a_rejected_answer() -> None:
    result = za.false_acceptance(
        {"X1": "nein", "X2": "ja"}, {"X1": "ja", "X2": "teilweise"}
    )
    assert result == {
        "value": None,
        "rejected_by_humans": 0,
        "accepted_by_judge": 0,
        "no_judgement": 0,
    }


@pytest.mark.parametrize(
    ("kappa", "fa", "reliable", "reason"),
    [
        (0.6, 0.2, True, None),
        (0.59, 0.1, False, "kappa_below_threshold"),
        (0.7, 0.21, False, "false_acceptance_above_threshold"),
        (None, 0.1, False, "kappa_undefined"),
        (0.8, None, False, "false_acceptance_undefined"),
    ],
)
def test_the_judge_rule_frozen_in_the_specification(
    kappa, fa, reliable: bool, reason
) -> None:
    decision = za.judge_decision(kappa, fa)
    assert decision["reliable"] is reliable
    assert decision["reasons"] == ([] if reason is None else [reason])
    assert decision["thresholds"] == {"kappa_min": 0.6, "false_acceptance_max": 0.2}


def test_auroc_is_the_share_of_pairs_the_score_puts_in_order() -> None:
    # Positives 0.9, 0.8, 0.4; negatives 0.7, 0.3. Of the 6 pairs, 5 have the positive higher.
    scores = {"X1": 0.9, "X2": 0.8, "X3": 0.4, "X4": 0.7, "X5": 0.3}
    positive = {"X1": True, "X2": True, "X3": True, "X4": False, "X5": False}
    assert za.auroc(scores, positive) == {
        "value": pytest.approx(5 / 6),
        "n": 5,
        "positives": 3,
        "negatives": 2,
        "no_score": 0,
    }


def test_auroc_counts_a_tie_as_half_and_leaves_out_an_answer_without_a_score() -> None:
    # Positive 0.5 against negatives 0.5 (a tie, 0.5) and 0.2 (in order, 1): 1.5 of 2.
    scores = {"X1": 0.5, "X2": 0.5, "X3": 0.2, "X4": None}
    positive = {"X1": True, "X2": False, "X3": False, "X4": True}
    result = za.auroc(scores, positive)
    assert result["value"] == pytest.approx(0.75)
    assert (result["n"], result["no_score"]) == (3, 1)


def test_auroc_is_undefined_when_the_reference_holds_one_class_only() -> None:
    assert za.auroc({"X1": 0.9, "X2": 0.1}, {"X1": True, "X2": True})["value"] is None
    with pytest.raises(ValueError):
        za.auroc({"X1": 0.9}, {"X2": True})
