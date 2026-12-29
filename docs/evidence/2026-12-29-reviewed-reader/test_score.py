"""Every condition of rule.md can fail on its own, and a missing reading stops the count."""

import hashlib
import json
import shutil
from pathlib import Path

import pytest
import score

HERE = Path(__file__).resolve().parent


@pytest.fixture
def world(tmp_path):
    """Perfect readings and an empty sheet: nobody's judgement, only the form of it."""
    cases = json.loads((HERE / "cases.json").read_text())
    first_cases, first = score.load(score.FIRST_CASES), score.load(score.FIRST / "judgement.json")
    known = score.load(score.KNOWN)
    sheet = {"tasks": {c["id"]: {"grund": [], "gelesen": True, "nicht_entscheidbar": False} for c in cases["new"]}}
    ticks = {k: v["grund"] for t in (first, known, sheet) for k, v in t["tasks"].items()}
    rows = [
        {"case": c["id"], "group": g["gid"], "status": "read", "reasons": list(ticks[c["id"]]), "statements": []}
        for c in (*cases["new"], *cases["known"])
        for g in c["groups"]
    ] + [
        {"case": c["id"], "group": "", "status": "read", "reasons": list(ticks[c["id"]]), "statements": []}
        for c in first_cases["changes"]
        if c["group"] == "untouched"
    ]
    passes = {n: json.loads(json.dumps(rows)) for n in score.PASSES}

    def run():
        shutil.rmtree(tmp_path / "r", ignore_errors=True)
        (tmp_path / "r").mkdir()
        for n, listed in passes.items():
            data = {"schema": "reviewed-reader-readings/1", "arm": "reviewed", "pass": n, "readings": listed}
            (tmp_path / "r" / f"reviewed-{n}.json").write_text(json.dumps(data))
        return score.count(cases, sheet, first_cases, first, score.load(score.FIRST / "results.json"), known, tmp_path / "r")

    def row(n, case, group=None):
        return next(r for r in passes[n] if r["case"] == case and group in (None, r["group"]))

    return type("World", (), {"run": staticmethod(run), "row": staticmethod(row), "passes": passes, "sheet": sheet})


def failed(result):
    return [name.split()[0] for name, held in result["conditions"].items() if not held]


def test_perfect_readings_switch_on(world):
    result = world.run()
    assert result["decision"] == "reviewed" and failed(result) == []
    assert result["untouched"]["error_free"] == 30 and result["counts"]["known_july"][1]["reasons_found"] == 10


def test_two_new_cases_with_a_wrong_reason_in_one_pass_keep_it_off(world):
    world.row(2, "N01")["reasons"] = ["S1"]
    assert world.run()["decision"] == "reviewed"
    world.row(2, "N12")["reasons"] = ["S1"]
    result = world.run()
    assert result["decision"] == "local" and failed(result) == ["N"]


def test_too_few_judged_new_cases_keep_it_off(world):
    for n in range(1, 4):
        world.sheet["tasks"][f"N{n:02d}"]["nicht_entscheidbar"] = True
    assert world.run()["decision"] == "reviewed"  # 13 of 16, and 8 of the 11 fresh ones
    world.sheet["tasks"]["N04"]["nicht_entscheidbar"] = True  # 12 of 16, but only 7 of the 11
    result = world.run()
    assert failed(result) == ["N"] and result["left_out"]["N01"] == "not decidable"


def test_the_untouched_changes_count_twice(world):
    cases = [r["case"] for r in world.passes[1] if r["group"] == ""]
    for case in cases[:12]:  # nothing found any more on twelve changes: no wrong sentence, but no longer better
        for n in score.PASSES:
            world.row(n, case)["reasons"] = []
    more = world.run()
    for case in cases[:26]:
        for n in score.PASSES:
            world.row(n, case)["reasons"] = []
    assert "U1" in failed(world.run()) and more["untouched"]["error_free"] < 30
    world.row(1, cases[0])["reasons"] = ["X1", "X2", "X3", "X4"]
    assert {"U1", "U2"} <= set(failed(world.run()))


def test_the_known_changes_can_only_stop_it(world):
    for sid in ("S1", "S2", "S3"):
        world.row(3, "A08")["reasons"].append(sid)
    assert failed(world.run()) == ["K"]


def test_an_unread_case_in_the_shown_pass_keeps_it_off(world):
    world.row(2, "N03").update(status="failed", reasons=[])
    assert world.run()["decision"] == "reviewed"
    world.row(1, "N03").update(status="failed", reasons=[])
    assert failed(world.run()) == ["R"]


def test_a_group_that_shows_a_sentence_counts_for_its_case(world):
    world.row(1, "A06", "G11")["reasons"] = ["S1", "S5"]
    result = world.run()
    case = result["cases"][1]["A06"]
    assert case["wrong"] == ["S1"] and not case["error_free"]
    assert case["found"] == {"S10": 0.9, "S11": 0.9, "S12": 0.9, "S5": 1.0}  # nine of ten groups show the other three


def test_one_group_that_misses_a_sentence_does_not_lose_it(world):
    world.row(1, "A06", "G11")["reasons"] = []
    result = world.run()
    assert result["counts"]["known_july"][1]["reasons_found"] == 9.6 and result["decision"] == "reviewed"
    for group in ("G1", "G2", "G3", "G5", "G6", "G7", "G8", "G9", "G10"):
        world.row(1, "A06", group)["reasons"] = []
    world.row(1, "A01")["reasons"] = []  # 10 - 4 - 2 = 4 of his reasons are left
    assert failed(world.run()) == ["K"]


def test_a_missing_or_doubled_reading_stops(world):
    gone = world.passes[1].pop()
    with pytest.raises(SystemExit, match="not complete"):
        world.run()
    world.passes[1] += [gone, gone]
    with pytest.raises(SystemExit, match="twice"):
        world.run()


def test_the_cases_are_the_judged_ones():
    cases = json.loads((HERE / "cases.json").read_text())
    assert len(cases["new"]) == 16 and len({c["id"] for c in cases["new"]}) == 16
    assert hashlib.sha256((HERE / "cases.json").read_bytes()).hexdigest() in (HERE / "rule.md").read_text()
