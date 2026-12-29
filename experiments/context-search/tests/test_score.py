"""The number of a question, the comparisons and the test, on invented rankings with known places."""

import copy
import json
import os
import py_compile
import shutil
import subprocess
import sys

import pytest
import score
from common import HERE
from wilcoxon import wilcoxon

IDS = [f"p{n}" for n in range(1, 41)]
PLACES = {"e/1/S1": [["p1"]], "e/1/S2": [["p2", "p3"]], "e/2/S1": [["p5"], ["p9"]], "e/3/S1": [["p35"]], "e/4/S1": [["p4"]]}


def order(*first):
    """A ranking that starts with these passages; the others follow in their order."""
    return [*first, *(pid for pid in IDS if pid not in first)]


def needed(*chosen):
    return [[PLACES[s] for s in selection] for selection in chosen]


def task(auswahl, **changed):
    return {"art": "alltag", "vorschlag": "Frage?", "frage": "Frage?", "gestrichen": False, "auswahl": auswahl, "fertig": True, "bemerkung": "", "zeit": None} | changed


@pytest.mark.parametrize(
    ("ranking", "selections", "number"),
    [
        (order(), needed(["e/1/S1"]), 1),
        (order(), needed(["e/1/S2"]), 3),  # a sentence over two passages: both have to be read
        (order("p3"), needed(["e/1/S2"]), 3),
        (order("p3", "p2"), needed(["e/1/S2"]), 2),
        (order("p9"), needed(["e/2/S1"]), 1),  # a sentence that stands in two places: the earlier one is enough
        (order(), needed(["e/1/S1", "e/1/S2", "e/4/S1"]), 4),  # everything of a selection
        (order(), needed(["e/3/S1"], ["e/4/S1"]), 4),  # the second selection is found earlier
        (order(), needed(["e/3/S1"]), 30),  # place 35 counts as 30
        (["p1", "p2"], needed(["e/4/S1"]), 30),  # outside a restricted search
    ],
)
def test_how_many_passages_must_be_read(ranking, selections, number):
    assert score.read_until(ranking, selections) == number


def sheet(tasks):
    return {"tasks": tasks}


def stored(rankings):
    """rankings[arm][question] as the runner stores them."""
    return {"passages": IDS, "rows": [{"question": q, "arm": arm, "ranking": [IDS.index(p) for p in r]} for arm, held in rankings.items() for q, r in held.items()]}


TASKS = {
    "q1": task([["e/1/S1"]]),
    "q2": task([["e/1/S2"]], art="zeit", vorschlag=None),
    "q3": task([["e/3/S1"], ["e/4/S1"]], frage="Anders gefragt?"),
    "q4": task([["e/2/S1"], []], art="verlauf"),
    "struck": task([["e/1/S1"]], gestrichen=True),
    "unfinished": task([["e/1/S1"]], fertig=False),
    "no wording": task([["e/1/S1"]], frage=" ", vorschlag=None),
    "no sentence": task([[], []]),
}
RANKINGS = {
    "T": {"q1": order("p7", "p8"), "q2": order(), "q3": order(), "q4": order()},
    "U": {"q1": order("p7"), "q2": order(), "q3": order(), "q4": order()},
    "K": {"q1": order(), "q2": order("p9", "p8"), "q3": order(), "q4": order("p5")},
    "T-dates": {"q1": ["p5"], "q2": order(), "q3": order(), "q4": order()},
}


def test_struck_unfinished_and_empty_questions_do_not_count():
    results = score.score(stored(RANKINGS), sheet(TASKS), PLACES)
    assert list(results["questions"]) == ["q1", "q2", "q3", "q4"]
    assert [results["questions"][q]["T"] for q in ("q1", "q2", "q3", "q4")] == [3, 3, 4, 5]
    assert [results["questions"][q]["K"] for q in ("q1", "q2", "q3", "q4")] == [1, 5, 4, 1]
    assert results["all"]["K_against_T"] == {"fewer": 2, "more": 1, "same": 1}
    assert results["all"]["U_against_T"] == {"fewer": 1, "more": 0, "same": 3}
    assert results["all"]["arms"]["T"] == {"questions": 4, "mean": 3.75, "median": 3.5, "first_5": 4, "first_10": 4}
    assert results["by_kind"]["zeit"]["K_against_T"] == {"fewer": 0, "more": 1, "same": 0}
    assert results["by_origin"]["self_written"]["arms"]["T"]["questions"] == 1
    assert results["described_only"]["T-dates"]["mean"] == (30 + 3 + 4 + 5) / 4
    assert results["decision"] == {"tested": False, "why": "fewer than 30 questions: described only"}
    assert results["sheet"] == {
        "proposed": 6, "unchanged": 4, "reworded": 1, "struck": 1, "self_written": 1, "self_written_empty_or_struck": 1, "tasks": 8, "counted": 4,
    }  # fmt: skip


def test_one_swapped_place_changes_the_result():
    changed = copy.deepcopy(RANKINGS)
    ranking = changed["K"]["q1"]
    ranking[0], ranking[1] = ranking[1], ranking[0]
    before, after = (score.score(stored(r), sheet(TASKS), PLACES) for r in (RANKINGS, changed))
    assert (before["questions"]["q1"]["K"], after["questions"]["q1"]["K"]) == (1, 2)
    assert before["all"] != after["all"]


def test_questions_that_share_a_section_with_an_earlier_one_are_left_out():
    tasks = {"a": task([["e/1/S1"], ["e/2/S1"]]), "b": task([["e/2/S1"]]), "c": task([["e/3/S1"]]), "d": task([["e/1/S2"], ["e/4/S1"]])}
    assert score.dissimilar(tasks) == ["a", "c"]


def many(before, after):
    ids = [f"q{n}" for n in range(len(before))]
    return dict(zip(ids, before, strict=True)), dict(zip(ids, after, strict=True)), ids


def test_b2_is_tested_only_if_b1_is_shown():
    t, k, ids = many([9] * 20 + [1] * 20, [2] * 20 + [1] * 20)
    shown = score.decide({"T": t, "U": t, "K": k}, ids)
    assert (shown["B1_K_against_T"]["shown"], shown["B1_K_against_T"]["direction"]) == (True, "fewer")
    assert (shown["B2_K_against_U"]["role"], shown["B2_K_against_U"]["shown"]) == ("tested", True)
    hint = score.decide({"T": k, "U": t, "K": k}, ids)
    assert not hint["B1_K_against_T"]["shown"]
    assert (hint["B2_K_against_U"]["role"], hint["B2_K_against_U"]["below_level"], hint["B2_K_against_U"]["shown"]) == ("hint only", True, False)
    worse = score.decide({"T": k, "U": k, "K": t}, ids)
    assert (worse["B1_K_against_T"]["shown"], worse["B1_K_against_T"]["direction"]) == (True, "more")


def test_the_three_known_p_values():
    done = subprocess.run([sys.executable, str(HERE / "wilcoxon.py"), str(HERE / "tests/trial-ranks.json")], capture_output=True, text=True, check=True)
    assert [row.rsplit(" ", 1)[1] for row in done.stdout.splitlines()] == ["0.0025}", "0.1084}", "0.0017}"]


def test_the_exact_test_on_small_cases_by_hand():
    assert wilcoxon([0, 0])[0] == 1
    assert float(wilcoxon([1, 2, 3])[0]) == 0.25  # 2 of 8 signs
    assert float(wilcoxon([1, 1, 1, 1, 1, 1])[0]) == 0.03125  # ties: 2 of 64


@pytest.fixture
def folder(tmp_path):
    """The files of the count in a folder of their own."""
    for name in (*score.COUNTED_WITH, "docs/evidence/2026-12-29-context-search/rule.md"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(score.ROOT / name, tmp_path / name)
    return tmp_path


def ask(folder, code):
    """The count of that folder as a program of its own."""
    start = "import sys; sys.path.insert(0, 'docs/evidence/2026-12-29-context-search'); import score; " + code
    return subprocess.run([sys.executable, "-c", start], cwd=folder, capture_output=True, text=True, check=False)


def test_a_changed_script_of_the_count_is_named(folder):
    named = "print(score.changed((score.HERE / 'rule.md').read_text(encoding='utf-8')))"
    assert ask(folder, named).stdout.strip() == "[]"
    cap = folder / score.WILCOXON
    cap.write_text(cap.read_text(encoding="utf-8").replace("CAP = 30", "CAP = 25"), encoding="utf-8")
    assert ask(folder, named).stdout.strip() == f"['{score.WILCOXON}']"


def test_the_count_runs_what_it_has_read_and_no_stored_compiled_file(folder):
    cap = folder / score.WILCOXON
    true, when = cap.read_text(encoding="utf-8"), cap.stat().st_mtime
    cap.write_text(true.replace("CAP = 30", "CAP = 25"), encoding="utf-8")
    os.utime(cap, (when, when))
    py_compile.compile(str(cap))
    cap.write_text(true, encoding="utf-8")
    os.utime(cap, (when, when))
    assert ask(folder, "print(score.CAP)").stdout.strip() == "30"


@pytest.mark.parametrize("name", [score.WILCOXON, score.PLACES])
def test_a_missing_file_of_the_count_is_named_in_one_sentence(folder, name):
    (folder / name).unlink()
    assert ask(folder, "").stderr == f"refused: missing, and nothing works without it: {name}\n"


def test_the_file_belongs_to_its_export(tmp_path, monkeypatch):
    monkeypatch.setattr(score, "HERE", tmp_path)
    for name in ("export.json", "rule.md"):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    (tmp_path / "rankings.json").write_text(json.dumps({"inputs_sha256": {"export": "0", "places": "0", "rule": "0"}}), encoding="utf-8")
    with pytest.raises(SystemExit, match="another export"):
        score.main(write=False)


@pytest.mark.skipif(not (score.HERE / "results.json").exists(), reason="not measured yet")
def test_the_stored_results_are_what_score_gives():
    done = subprocess.run([sys.executable, str(score.HERE / "score.py")], capture_output=True, text=True, check=False)
    assert (done.returncode, done.stderr) == (0, "")
