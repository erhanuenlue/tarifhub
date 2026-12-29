"""The rates on made-up readings, and what stays undefined."""

import describe


def test_what_has_no_denominator_stays_empty():
    assert describe.rates(0, 0, 0) == {"hits": 0, "wrong": 0, "missed": 0, "precision": None, "recall": None, "f1": None}
    assert describe.rates(0, 0, 4)["precision"] is None and describe.rates(0, 0, 4)["recall"] == 0 == describe.rates(0, 0, 4)["f1"]
    assert describe.rates(0, 2, 0) == {"hits": 0, "wrong": 2, "missed": 0, "precision": 0.0, "recall": None, "f1": 0.0}


def test_hits_count_with_the_share_of_the_groups():
    ticks = {"a": {"S1", "S2"}, "b": set(), "c": {"S3"}}
    groups = {
        "a": {"G1": {"status": "read", "reasons": ["S1", "S4"]}, "G2": {"status": "read", "reasons": ["S1", "S2"]}},
        "b": {"G3": {"status": "read", "reasons": ["S5", "S6"]}},
        "c": {"G4": {"status": "failed", "reasons": []}},
    }
    r = describe.counted({c: describe.score.compare(groups[c], ticks[c]) for c in ticks}, ticks)
    assert (r["hits"], r["wrong"], r["missed"]) == (1.5, 3, 1.5)
    assert (r["precision"], r["recall"], r["f1"]) == (0.333, 0.5, 0.4)
    assert r["without_a_reason"] == {"cases": 1, "cases_wrong": 1, "sentences_wrong": 2}
    assert r["with_a_reason"]["cases_with_every_reason"] == 0 and r["with_a_reason"]["precision"] == 0.6
