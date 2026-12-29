"""The two groups described afterwards, on invented rankings with known places, and the stored file."""

import json

import afterwards
import pytest
from common import EVIDENCE
from test_score import order, stored, task

PLACES = {"2022/1/S1": [["p1"]], "2022/1/S2": [["p2"]], "2023/1/S1": [["p3"]], "2023/2/S1": [["p35"]]}
TASKS = {
    "both": task([["2022/1/S1", "2023/1/S1"]], art="verlauf"),
    "both, other kind": task([["2022/1/S2", "2023/1/S1"], ["2022/1/S1", "2023/2/S1"]], art="zeit"),
    "one of two": task([["2022/1/S1", "2023/1/S1"], ["2022/1/S2"]], art="verlauf"),
    "one": task([["2022/1/S1", "2022/1/S2"], []]),
    "struck": task([["2022/1/S1", "2023/1/S1"]], art="verlauf", gestrichen=True),
}
RANKINGS = {
    "T": dict.fromkeys(TASKS, order("p7", "p8")),  # p1 at 3, p2 at 4, p3 at 5
    "U": dict.fromkeys(TASKS, order()),
    "K": dict.fromkeys(TASKS, order("p2")),
    "T-e5": dict.fromkeys(TASKS, order("p35")),
}


def test_the_groups_follow_from_the_selections_alone():
    found = afterwards.described(stored(RANKINGS), {"tasks": TASKS}, PLACES)
    several, one = found["needs_several_editions"], found["one_edition_is_enough"]
    assert (several["questions"], one["questions"]) == (2, 2)
    assert one["with_a_selection_across_editions_too"] == ["one of two"]
    assert found["differs_from_kind_verlauf"] == {
        "several_editions_but_another_kind": ["both, other kind"],
        "verlauf_but_one_edition_is_enough": ["one of two"],
    }
    assert several["arms"]["T"] == {"questions": 2, "mean": 5, "median": 5, "first_5": 2, "first_10": 2}
    assert several["K_against_T"] == {"fewer": 2, "more": 0, "same": 0}
    assert several["K_against_U"] == {"fewer": 0, "more": 0, "same": 2}
    assert one["K_against_T"] == {"fewer": 2, "more": 0, "same": 0}
    assert one["K_against_U"] == {"fewer": 1, "more": 0, "same": 1}


@pytest.mark.skipif(not (EVIDENCE / "results.json").exists(), reason="not measured yet")
def test_the_stored_file_is_what_the_stored_rankings_give():
    read = {name: json.loads((EVIDENCE / f"{name}.json").read_text(encoding="utf-8")) for name in ("rankings", "export", "afterwards", "results")}
    places = json.loads((afterwards.ROOT / afterwards.PLACES).read_text(encoding="utf-8"))
    assert afterwards.described(read["rankings"], read["export"], places) == read["afterwards"]
    groups = [read["afterwards"][name] for name in ("needs_several_editions", "one_edition_is_enough")]
    for pair in ("K_against_T", "K_against_U"):  # together they are the counts of the measurement
        assert {way: sum(g[pair][way] for g in groups) for way in ("fewer", "more", "same")} == read["results"]["all"][pair]
    assert sum(g["questions"] for g in groups) == read["results"]["sheet"]["counted"]
