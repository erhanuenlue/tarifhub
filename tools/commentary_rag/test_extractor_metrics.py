"""Offline tests for the frozen Z3 metric definitions and decision rule H2.

Synthetic sentences only. The definitions are those of the fine-tuning specification of
1 December 2026 ("Metriken") and SPEZIFIKATIONEN.md Z3; the freeze test checks that the module,
the test-evaluation script, the prompt and the template still hash to the values recorded
before the first Z3 model run.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_metrics as em

R = ce.ChangeRecord
S1 = "Die Position 1234.56 wird gestrichen, weil sie veraltet ist."
S2 = "Die Positionen 2345.67 und 3456.78 werden von 10 TP auf 12 TP angepasst."
S3 = "Die Position 4567.89 bleibt unverändert."


def gold_item(
    sentence_id: str,
    sentence: str,
    gold: list[R],
    *,
    group: str = "F-a|2022",
    primary: bool = True,
) -> dict:
    return {
        "sentence_id": sentence_id,
        "sentence": sentence,
        "edition": "2022-07-01",
        "group": group,
        "primary": primary,
        "gold": [g.to_json() for g in gold],
        "negative": not gold,
    }


def pred(sentence_id: str, records: list[R], **kwargs: object) -> em.Prediction:
    return em.Prediction(sentence_id=sentence_id, records=tuple(records), **kwargs)


G1 = R("1234.56", ("gestrichen",), "2022-07-01", None, None, (0, 36), (38, 60))
G2a = R("2345.67", ("tarif",), "2022-07-01", "10", "12", (0, 73), None)
G2b = R("3456.78", ("tarif",), "2022-07-01", "10", "12", (0, 73), None)
ITEMS = [
    gold_item("s1", S1, [G1]),
    gold_item("s2", S2, [G2a, G2b], group="F-b|2023"),
    gold_item("s3", S3, [], group="F-c|2024"),
]


def test_a_perfect_answer_scores_one_everywhere() -> None:
    preds = [pred("s1", [G1]), pred("s2", [G2a, G2b]), pred("s3", [])]
    m = em.score(ITEMS, preds)
    assert m["n_gold"] == 3 and m["n_pred"] == 3 and m["n_sentences"] == 3
    assert m["field_accuracy"]["overall"] == 1.0
    assert m["field_accuracy"]["without_input_field"] == 1.0
    assert m["change_type"]["macro_f1"] == 1.0
    assert m["change_type"]["classes_with_gold"] == ["tarif", "gestrichen"]
    assert m["change_type"]["classes_without_gold"] == ["neu", "text"]
    assert m["evidence_span_f1"]["mean"] == 1.0
    assert m["abstention"] == {"negative_sentences": 1, "abstained": 1, "rate": 1.0}
    assert m["validity"]["contract_valid"] == 3 and m["validity"]["json_failures"] == 0


def test_field_accuracy_per_field_and_unmatched_gold() -> None:
    wrong = R("2345.67", ("tarif", "text"), "2022-07-01", "10.0", None, (0, 10), None)
    m = em.score(ITEMS, [pred("s1", [G1]), pred("s2", [wrong]), pred("s3", [])])
    fa = m["field_accuracy"]
    assert fa["art"] == {"hits": 1, "n": 3, "value": pytest.approx(1 / 3)}
    assert fa["gueltig_ab"]["hits"] == 2  # 3456.78 unmatched: wrong in every field
    assert fa["tp_alt"]["hits"] == 2  # 10.0 equals 10 as a decimal
    assert fa["tp_neu"]["hits"] == 1
    assert fa["overall"] == pytest.approx((1 + 2 + 2 + 1) / 12)
    assert fa["without_input_field"] == pytest.approx((1 + 2 + 1) / 9)
    assert m["position"]["recall"] == pytest.approx(2 / 3)
    assert m["position"]["precision"] == 1.0


def test_macro_f1_counts_unmatched_predictions_as_false_positives() -> None:
    invented = R("9999.99", ("gestrichen",), "2022-07-01", None, None, (0, 5), None)
    duplicate = R("1234.56", ("gestrichen",), "2022-07-01", None, None, (0, 36), None)
    m = em.score(
        ITEMS, [pred("s1", [G1, duplicate, invented]), pred("s2", []), pred("s3", [])]
    )
    ct = m["change_type"]["per_class"]
    assert ct["gestrichen"] == {
        "tp": 1,
        "fp": 2,
        "fn": 0,
        "support": 1,
        "f1": pytest.approx(2 / 4),
    }
    assert ct["tarif"] == {"tp": 0, "fp": 0, "fn": 2, "support": 2, "f1": 0.0}
    assert ct["text"]["f1"] is None and ct["neu"]["support"] == 0
    assert m["change_type"]["macro_f1"] == pytest.approx((0.5 + 0.0) / 2)
    assert m["position"]["precision"] == pytest.approx(
        1 / 3
    )  # duplicate and invented are FP
    assert m["invented_positions"] == {
        "count": 1,
        "share_of_predictions": pytest.approx(1 / 3),
    }


def test_evidence_span_f1_is_token_f1_against_the_gold_span() -> None:
    partial = R("1234.56", ("gestrichen",), "2022-07-01", None, None, (4, 25), None)
    assert S1[4:25] == "Position 1234.56 wird"
    m = em.score(ITEMS[:1], [pred("s1", [partial])])
    # gold "Die Position 1234.56 wird gestrichen" has 5 tokens, the prediction 3, overlap 3
    assert m["evidence_span_f1"]["mean"] == pytest.approx(2 * 3 / (3 + 5))
    assert m["evidence_fidelity"]["rate"] == 1.0  # a valid span that names the position
    assert m["offset_error"]["mean_chars"] == pytest.approx((4 + 11) / 1)
    assert em.token_f1("«Troponin, T»", "troponin t") == 1.0
    assert em.token_f1("", "") == 1.0 and em.token_f1("a", "") == 0.0


def test_reason_presence_and_invented_reasons() -> None:
    no_reason = R("1234.56", ("gestrichen",), "2022-07-01", None, None, (0, 36), None)
    reason_for_s2 = R("2345.67", ("tarif",), "2022-07-01", "10", "12", (0, 73), (0, 10))
    m = em.score(
        ITEMS,
        [pred("s1", [no_reason]), pred("s2", [reason_for_s2, G2b]), pred("s3", [])],
    )
    reason = m["reason"]
    assert reason["gold_with_reason"] == 1
    assert reason["presence_accuracy"] == pytest.approx(1 / 3)
    assert reason["span_f1"] == 0.0
    assert reason["invented"] == 1


def test_numbers_not_written_in_the_sentence_are_unsupported() -> None:
    made_up = R("2345.67", ("tarif",), "2022-07-01", "11", "12", (0, 73), None)
    m = em.score(ITEMS[1:2], [pred("s2", [made_up, G2b])])
    assert m["unsupported_numbers"] == 1


def test_an_invalid_answer_has_no_records_and_counts_as_a_failure() -> None:
    preds = [
        pred("s1", [], json_valid=False, contract_valid=False, error="invalid JSON"),
        pred("s2", [], json_valid=True, contract_valid=False, error="contract"),
        pred("s3", [], json_valid=False, contract_valid=False, truncated=True),
    ]
    m = em.score(ITEMS, preds)
    assert m["validity"] == {
        "n": 3,
        "json_valid": 1,
        "contract_valid": 0,
        "json_failures": 2,
        "contract_failures": 3,
        "truncated": 1,
        "json_valid_rate": pytest.approx(1 / 3),
        "contract_valid_rate": 0.0,
    }
    assert m["abstention"]["abstained"] == 0  # an invalid answer is no abstention
    assert m["field_accuracy"]["overall"] == 0.0


def test_every_item_needs_exactly_one_prediction() -> None:
    with pytest.raises(ValueError, match="missing"):
        em.score(ITEMS, [pred("s1", [G1])])
    with pytest.raises(ValueError, match="unknown"):
        em.score(ITEMS[:1], [pred("s1", [G1]), pred("zz", [])])


def test_groups_are_reported_separately() -> None:
    m = em.score(ITEMS, [pred("s1", [G1]), pred("s2", []), pred("s3", [])])
    assert m["per_group"]["F-a|2022"]["n_gold"] == 1
    assert m["per_group"]["F-a|2022"]["field_accuracy"] == 1.0
    assert m["per_group"]["F-b|2023"]["field_accuracy"] == 0.0
    assert m["per_group"]["F-c|2024"]["n_gold"] == 0


def summary(
    fa: float, macro: float, valid: float = 1.0, n_gold: int = 30, classes: int = 3
) -> dict:
    with_gold = list(ce.ARTEN[:classes])
    return {
        "n_gold": n_gold,
        "field_accuracy": {"overall": fa},
        "change_type": {
            "macro_f1": macro,
            "classes_with_gold": with_gold,
            "classes_without_gold": list(ce.ARTEN[classes:]),
        },
        "validity": {"contract_valid_rate": valid},
    }


@pytest.mark.parametrize(
    ("adapters", "base", "verdict"),
    [
        ([summary(0.7, 0.7)] * 3, summary(0.6, 0.6), "gestuetzt"),
        ([summary(0.5, 0.5)] * 3, summary(0.6, 0.6), "widerlegt"),
        ([summary(0.7, 0.55)] * 3, summary(0.6, 0.6), "unentschieden"),
        ([summary(0.7, 0.7, valid=0.9)] * 3, summary(0.6, 0.6), "unentschieden"),
        (
            [summary(0.9, 0.9), summary(0.9, 0.9), summary(0.59, 0.59)],
            summary(0.6, 0.6),
            "unentschieden",
        ),
        (
            [summary(0.7, 0.7, n_gold=19)] * 3,
            summary(0.6, 0.6, n_gold=19),
            "nicht entscheidbar",
        ),
        (
            [summary(0.7, 0.7, classes=2)] * 3,
            summary(0.6, 0.6, classes=2),
            "nicht entscheidbar",
        ),
    ],
)
def test_decision_rule_h2(adapters: list[dict], base: dict, verdict: str) -> None:
    assert em.decide_h2(base, adapters)["verdict"] == verdict


def test_h2_needs_three_seeds() -> None:
    with pytest.raises(ValueError, match="three"):
        em.decide_h2(summary(0.6, 0.6), [summary(0.7, 0.7)] * 2)


def test_freeze_record_pins_the_definitions_before_any_model_run() -> None:
    record = json.loads(em.FREEZE_FILE.read_text(encoding="utf-8"))
    here = Path(em.__file__).resolve().parent
    for name in ("extractor_metrics.py", "extractor_test_eval.py"):
        digest = hashlib.sha256((here / name).read_bytes()).hexdigest()
        assert record["files"][name] == digest, name
    assert (
        record["prompt_sha256"] == hashlib.sha256(ce.SYSTEM_PROMPT.encode()).hexdigest()
    )
    assert record["template_sha256"] == ce.TEMPLATE_SHA256 == ce.template_sha256()
    assert (
        record["split_sha256"]
        == "01c8f767473fe89994a57cd65c19ab1fe2d69d378b11b4cf52d17f3fc8fa1e7c"
    )
    assert record["frozen_before"] == "the first Z3 model run"
