"""The runner without a model: every answer is kept and never asked for twice, a stop can go on, the judgement stays out."""

import json
import shutil
from pathlib import Path

import describe
import measure
import pytest
import reviewed_reader as rr
import score

HERE = Path(__file__).resolve().parent


class Model:
    """Calls the first sentence a reason and the last one the description; the critic lets everything stand."""

    def __init__(self, fail_at: int | None = None, broken: str = "") -> None:
        self.asked, self.fail_at, self.broken = [], fail_at, broken

    def ask(self, role, text, schema, sid, attempt):
        """One answer, or none."""
        if self.fail_at is not None and len(self.asked) >= self.fail_at:
            raise rr.Unavailable("APIConnectionError", "no route")
        self.asked.append((role, sid, attempt, text))
        if self.broken and self.broken in text:
            return rr.Answer("", "max_tokens", 10, 10, 0.1)
        if role == "critic":
            raw = {"gilt_fuer": "x", "trifft_zu": "ja", "erklaert_warum": "ja", "urteil": "bleibt"}
        else:
            sids = list(schema["properties"])
            raw = {s: {"gilt_fuer": "x", "grund": s == sids[0], "aenderung": s == sids[-1]} for s in sids}
        return rr.Answer(json.dumps(raw), "end_turn", 1000, 100, 0.1, "m", "msg")


@pytest.fixture
def here(tmp_path, monkeypatch):
    for name in ("cases.json", "inputs.json"):
        shutil.copy(HERE / name, tmp_path / name)
    monkeypatch.setattr(measure, "HERE", tmp_path)
    monkeypatch.setattr(measure, "check_freeze", lambda: None)
    return tmp_path


def test_what_is_asked_are_the_cases_of_the_rule():
    measure.check_cases()
    assert len(measure.pairs()) == 49 and len(measure.units()) == 79


def test_three_passes_a_stop_and_going_on(here, monkeypatch):
    first = Model(fail_at=20)
    monkeypatch.setattr(measure, "_model", lambda: first)
    with pytest.raises(SystemExit, match="run it again"):
        measure.run()
    kept = (here / "answers/reviewed-1.jsonl").read_text()
    assert len(kept.splitlines()) == 20 and not (here / "readings").exists()
    with (here / "answers/reviewed-1.jsonl").open("a") as file:
        file.write('{"unit": "half a li')  # the machine stopped here
    second = Model()
    monkeypatch.setattr(measure, "_model", lambda: second)
    measure.run()
    assert (here / "answers/reviewed-1.jsonl").read_text().startswith(kept)
    assert len(first.asked) + len(second.asked) == 3 * 79 * 2
    again = Model()
    monkeypatch.setattr(measure, "_model", lambda: again)
    measure.run()
    assert again.asked == []
    measure.readings()
    rows = json.loads((here / "readings/reviewed-2.json").read_text())["readings"]
    assert [r["status"] for r in rows if r["case"] == "A08"] == ["not_asked"]
    assert {r["status"] for r in rows if r["case"] != "A08"} == {"read"}
    assert len(json.loads((here / "readings/beside-1.json").read_text())["readings"]) == 4
    july = json.loads((here / "readings/first-pass-july.json").read_text())
    assert len(july["readings"]) == 25 and not (here / "readings/first-pass-july-2.json").exists()
    text = (here / "readings/reviewed-2.json").read_text()
    (here / "readings/reviewed-2.json").write_text(text.replace('"S1"', '"S2"', 1))
    with pytest.raises(SystemExit, match="DIFFERENT"):
        measure.readings()


def test_the_readings_have_the_form_the_count_reads(here, monkeypatch):
    monkeypatch.setattr(measure, "_model", Model)
    measure.run()
    cases = json.loads((HERE / "cases.json").read_text())
    sheet = {"tasks": {c["id"]: {"grund": [], "gelesen": True, "nicht_entscheidbar": False} for c in cases["new"]}}
    first_cases, first, known = score.load(score.FIRST_CASES), score.load(score.FIRST / "judgement.json"), score.load(score.KNOWN)
    result = score.count(cases, sheet, first_cases, first, score.load(score.FIRST / "results.json"), known, here / "readings")
    assert result["decision"] == "local" and result["unread"] == {1: 0, 2: 0, 3: 0}
    data = {"cases": cases, "sheet": sheet, "first_cases": first_cases, "first": first, "known": known}
    beside = describe.describe(data, here / "readings")
    for name, ids in (("N", "new"), ("U", "untouched"), ("K", "known_july")):
        assert beside[name]["reviewed 2"]["wrong"] == result["counts"][ids][2]["sentences_wrong"]
        assert beside[name]["reviewed 2"]["hits"] == result["counts"][ids][2]["reasons_found"]
        assert beside[name]["refuses everything"]["precision"] is None


def test_an_unjudged_pair_is_counted_only_for_completion(here, monkeypatch):
    monkeypatch.setattr(measure, "_model", Model)
    measure.run()
    cases = score.load(here / "cases.json")
    sheet = {"tasks": {}}
    first_cases = score.load(score.FIRST_CASES)
    first, known = score.load(score.FIRST / "judgement.json"), score.load(score.KNOWN)
    small = score.load(score.FIRST / "results.json")

    def count():
        return score.count(cases, sheet, first_cases, first, small, known, here / "readings")

    complete = count()
    done = measure.read("reviewed-1", None, measure.units())
    beside = score.load(here / "readings/beside-1.json")["readings"][0]
    unit = f"{beside['edition']}/s{beside['section']}/{beside['group']}"
    done[unit] = rr.Review("failed")
    measure._keep(measure.reviewed_files(1, done), compare=False)
    failed = count()
    assert failed["unread"] == {1: 1, 2: 0, 3: 0}
    assert not failed["conditions"]["R nothing left unread"]
    assert failed["counts"] == complete["counts"]
    assert failed["cases"] == complete["cases"]


def test_freeze_includes_request_and_matching_helpers():
    assert {"corpus.py", "change_brief.py"} <= {p.name for p in measure.FROZEN}


def test_many_unusable_answers_halt_the_run(here, monkeypatch):
    monkeypatch.setattr(measure, "_model", lambda: Model(broken="ABSCHNITT"))
    with pytest.raises(SystemExit, match="HALT"):
        measure.run()


def test_no_pass_after_the_judgement(here, monkeypatch):
    (here / "judgement.json").write_text("{}")
    monkeypatch.setattr(measure, "_model", lambda: pytest.fail("asked"))
    with pytest.raises(SystemExit, match="the judgement is here"):
        measure.run()


def test_an_answer_of_another_request_is_refused(here, monkeypatch):
    unit, case = next(iter(measure.units().items()))
    measure.read("x", Model(), {unit: case})
    monkeypatch.setattr(rr, "reader_text", lambda _: "something else")
    with pytest.raises(SystemExit, match="another request"):
        measure.read("x", Model(), {unit: case})


def test_a_complete_last_answer_without_a_newline_is_not_asked_again(here):
    unit, case = next(iter(measure.units().items()))
    measure.read("x", Model(), {unit: case})
    path = here / "answers/x.jsonl"
    original = path.read_bytes()
    path.write_bytes(original[:-1])
    again = Model()
    measure.read("x", again, {unit: case})
    assert not again.asked
    assert path.read_bytes() == original


def test_replay_refuses_duplicate_and_unused_answers(here):
    unit, case = next(iter(measure.units().items()))
    measure.read("x", Model(), {unit: case})
    path = here / "answers/x.jsonl"
    original = path.read_bytes()
    path.write_bytes(original + original)
    with pytest.raises(measure.Stop, match="second answer"):
        measure.read("x", None, {unit: case})
    path.write_bytes(original)
    with pytest.raises(measure.Stop, match="unused"):
        measure.read("x", None, {})


def test_a_changed_file_breaks_the_freeze(tmp_path, monkeypatch):
    for name in ("cases.json", "inputs.json"):
        shutil.copy(HERE / name, tmp_path / name)
    monkeypatch.setattr(measure, "HERE", tmp_path)
    monkeypatch.setattr(measure, "REPO", tmp_path)
    monkeypatch.setattr(measure, "FROZEN", (tmp_path / "cases.json", tmp_path / "inputs.json"))
    monkeypatch.setattr(measure, "_git", lambda *a: "freeze.json" if a[0] == "ls-files" else "")
    measure.freeze()
    measure.check_freeze()
    (tmp_path / "inputs.json").write_text("{}")
    with pytest.raises(SystemExit, match=r"changed after the freeze: inputs.json"):
        measure.check_freeze()
