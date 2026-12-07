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


def test_consensus_takes_agreements_and_documented_adjudications_only() -> None:
    first = {"X01": "ja", "X02": "nein", "X03": "teilweise"}
    second = {"X01": "ja", "X02": "teilweise", "X03": "teilweise"}
    with pytest.raises(za.Unadjudicated) as missing:
        za.consensus(first, second, {})
    assert missing.value.keys == ["X02"]  # never averaged, never guessed
    assert za.consensus(first, second, {"X02": "nein"}) == {
        "X01": "ja",
        "X02": "nein",
        "X03": "teilweise",
    }
    with pytest.raises(ValueError):  # an adjudication of an agreement is refused
        za.consensus(first, second, {"X01": "nein", "X02": "nein"})
    with pytest.raises(ValueError):
        za.consensus(first, {"X01": "ja"}, {})  # the raters rated different answers


def test_judge_against_consensus_counts_no_judgement_as_disagreement() -> None:
    # Judge: ja, (none), nein, ja, teilweise against ja, ja, nein, nein, teilweise.
    # po = 3/5. Consensus: ja 2, nein 2, teilweise 1; judge: ja 2, kein_urteil 1, nein 1,
    # teilweise 1. pe = (2x2 + 2x1 + 1x1 + 0x1) / 25 = 7/25; kappa = (3/5 - 7/25) / (18/25) = 4/9.
    keys = ["X1", "X2", "X3", "X4", "X5"]
    agreed = dict(zip(keys, ["ja", "ja", "nein", "nein", "teilweise"], strict=True))
    judge = dict(zip(keys, ["ja", None, "nein", "ja", "teilweise"], strict=True))
    result = za.judge_against_consensus(judge, agreed)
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
