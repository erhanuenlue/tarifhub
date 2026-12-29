"""The runner stores every answer once, and score.py counts invented judgements to known results."""

import importlib.util
import json
import threading
import time

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from scripted import answer, reading, same, verdict

from reason_review import cases, config, flow, freeze, models, request, runner

UNTOUCHED = [i for i, c in cases.changes().items() if c["group"] == "untouched"]
spec = importlib.util.spec_from_file_location("score", config.EVIDENCE / "score.py")
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)


@pytest.fixture(autouse=True)
def no_freeze(monkeypatch):
    monkeypatch.setattr(freeze, "check", lambda: None)
    monkeypatch.setattr(freeze, "RULE", config.CASES)
    monkeypatch.setattr(freeze, "CALL", config.CASES)
    monkeypatch.setattr(runner.optimise, "check_winner", lambda: None)
    monkeypatch.setitem(config.INSTRUCTIONS, "gepa", config.INSTRUCTIONS["product"])


class Sender:
    """Marks S1 and S2; the large reader S1 only; the critic strikes S2."""

    def __init__(self):
        self.asked = []

    def __call__(self, model, text, schema, *, change_id, seed):
        self.asked.append((model, text, seed))
        if schema is request.CRITIC_SCHEMA:
            first = cases.section_of(change_id)["sentences"][0]["text"]
            return answer(verdict("bleibt" if f">>> {first}" in text else "weg"), model=model)
        both = [s for s in ("S1", "S2") if s in cases.sids(change_id)]
        return answer(reading(cases.sids(change_id), ["S1"] if model == config.LARGE else both), model=model)


def go(arm, folder, send):
    runner.run(arm, folder, send, say=lambda *a, **k: None)


def records(folder):
    return [json.loads(line) for file in folder.glob("*.jsonl") for line in file.read_text().splitlines()]


def tasks(given: dict[str, list[str]], **more) -> dict:
    return {i: {"grund": g, "gelesen": True, "nicht_entscheidbar": False, "anderswo": ""} | more.get(i, {}) for i, g in given.items()}


def test_every_answer_is_asked_for_once_and_the_critic_reads_the_stored_answers_of_s(tmp_path):
    send = Sender()
    go("S", tmp_path, send)
    assert len(send.asked) == 90 and sorted({seed for *_, seed in send.asked}) == [1, 2, 3]
    go("S", tmp_path, send)
    assert len(send.asked) == 90
    small = [text for _, text, _ in send.asked]
    go("SC", tmp_path, send)
    assert {model for model, *_ in send.asked[90:]} == {config.LARGE}  # no new reading
    before = len(send.asked)
    go("L", tmp_path, send)
    assert sorted(text for _, text, _ in send.asked[before:]) == sorted(small)  # the same request, another model
    header = json.loads((tmp_path / "S.jsonl").read_text().splitlines()[0])["start"]
    assert set(header["sha256"]) == {"cases", "rule", "call", "reader", "critic"} and header["commit"]

    result = score.count(cases.load(), tasks(same(UNTOUCHED, ["S1"])), records(tmp_path), None)
    assert (result["arms"]["L"]["error_free"], result["arms"]["SC"]["error_free"]) == (30, 30)
    alone = sum(len(cases.sids(i)) == 1 for i in UNTOUCHED)
    assert result["arms"]["S"]["error_free"] == alone and result["comparisons"]["A1"]["shown"]
    assert result["comparisons"]["A2"]["better"] == "SC" and result["comparisons"]["A3"]["satz"] == "Nicht durchgeführt."


def test_every_described_arm_runs_on_stored_answers(tmp_path):
    send = Sender()
    for arm in runner.ARMS:
        go(arm, tmp_path, send)
    result = score.count(cases.load(), tasks(same(UNTOUCHED, ["S1"])), records(tmp_path), None)
    assert set(result["arms"]) == set(runner.ARMS) == set(score.ARMS) | set(score.DESCRIBED)
    for name, given in runner.ARMS.items():
        reads, checks, passes = (score.ARMS | score.DESCRIBED)[name]
        assert (reads, passes) == (given.get("reads", name), given.get("passes", 1))
        assert checks == (given.get("checks", name) if given["critic"] else None)
    before = len(send.asked)
    for arm in runner.ARMS:
        go(arm, tmp_path, send)
    assert len(send.asked) == before


def test_an_arm_that_needs_another_one_is_refused_without_it(tmp_path):
    with pytest.raises(freeze.Refused, match="arm S holds no answer"):
        go("SC", tmp_path, Sender())


def test_a_stored_answer_to_another_request_is_refused(tmp_path, monkeypatch):
    go("S", tmp_path, Sender())
    monkeypatch.setitem(config.INSTRUCTIONS, "hand", config.INSTRUCTIONS["critic"])
    with pytest.raises(freeze.Refused, match="belongs to another request"):
        go("S", tmp_path, Sender())


def test_a_stored_answer_of_another_call_is_refused(tmp_path, monkeypatch):
    go("S", tmp_path, Sender())
    assert {r["call"] for r in records(tmp_path) if "raw" in r} == {freeze.sha256(str(freeze.CALL.relative_to(config.REPO)))}
    monkeypatch.setattr(freeze, "CALL", config.INSTRUCTIONS["hand"])  # the call changed after the first answer
    with pytest.raises(freeze.Refused, match="or to another call"):
        go("S", tmp_path, Sender())
    monkeypatch.setattr(freeze, "CALL", config.CASES)
    lines = [json.loads(line) for line in (tmp_path / "S.jsonl").read_text().splitlines()]
    (tmp_path / "S.jsonl").write_text("".join(json.dumps({k: v for k, v in line.items() if k != "call"}) + "\n" for line in lines))
    with pytest.raises(freeze.Refused, match="or to another call"):  # an answer of the time before the repair
        go("S", tmp_path, Sender())


def test_no_arm_starts_while_any_arm_holds_an_answer_of_another_call(tmp_path):
    go("S", tmp_path, Sender())
    lines = [json.loads(line) for line in (tmp_path / "S.jsonl").read_text().splitlines()]
    (tmp_path / "S.jsonl").write_text("".join(json.dumps({k: v for k, v in line.items() if k != "call"}) + "\n" for line in lines))
    send = Sender()
    with pytest.raises(freeze.Refused, match="stored answers of S belong to another call"):
        go("L", tmp_path, send)  # L borrows nothing from S, and still does not start
    assert send.asked == [] and not (tmp_path / "L.jsonl").exists()


def test_the_runner_is_refused_when_the_freeze_is(tmp_path, monkeypatch):
    def no():
        raise freeze.Refused("not frozen")

    monkeypatch.setattr(freeze, "check", no)
    with pytest.raises(freeze.Refused, match="not frozen"):
        go("S", tmp_path, Sender())
    with pytest.raises(freeze.Refused, match="not frozen"):
        models.send(config.SMALL, request.reader_text("", UNTOUCHED[0]), {}, change_id=UNTOUCHED[0])
    assert not list(tmp_path.iterdir())


def test_a_second_process_on_the_same_arm_is_refused(tmp_path):
    with freeze.alone(tmp_path), pytest.raises(freeze.Refused, match="another process works on"):
        go("S", tmp_path, Sender())
    go("S", tmp_path, Sender())


def test_two_folders_of_runs_share_the_lock_of_the_same_answers(tmp_path, monkeypatch):
    """The second runner starts in the middle of the first one, from another folder of runs."""
    monkeypatch.setattr(config, "RUNS", tmp_path / "runs-1")
    second = Sender()

    class First(Sender):
        def __call__(self, *args, **more):
            if len(self.asked) == 3:
                monkeypatch.setattr(config, "RUNS", tmp_path / "runs-2")
                with pytest.raises(freeze.Refused, match="another process works on"):
                    go("S", tmp_path / "answers", second)
            return super().__call__(*args, **more)

    first = First()
    go("S", tmp_path / "answers", first)
    assert (len(first.asked), len(second.asked)) == (90, 0)


def test_after_an_error_no_further_request_goes_out(tmp_path):
    """Four checks are under way; one fails, and the three others answer after it."""
    go("S", tmp_path, Sender())
    gate, broken, started = threading.Barrier(4), threading.Event(), []

    def send(model, text, schema, *, change_id, seed):
        started.append(change_id)
        if len(started) > 4:
            return answer(verdict("bleibt"), model=model)
        if gate.wait(timeout=10) == 0:
            broken.set()
            raise ConnectionError("no answer")
        broken.wait(timeout=10)
        time.sleep(0.3)  # the error has arrived before these three answers do
        return answer(verdict("bleibt"), model=model)

    with pytest.raises(ConnectionError):
        go("SC", tmp_path, send)
    assert len(started) == 4


def test_the_first_error_ends_the_run_and_the_next_one_goes_on(tmp_path):
    class Breaks(Sender):
        def __call__(self, *args, **more):
            if len(self.asked) >= 5:
                raise ConnectionError("no answer")
            return super().__call__(*args, **more)

    send = Breaks()
    with pytest.raises(ConnectionError):
        go("L", tmp_path, send)
    assert len(send.asked) == 5 and sum("raw" in r for r in records(tmp_path)) == 5
    rest = Sender()
    go("L", tmp_path, rest)
    assert len(rest.asked) == 85


# --- counting ---------------------------------------------------------------------------------------------------


def stored(arm, marks: dict[str, list[str]], passes=3, **odd) -> list[dict]:
    """Invented reader answers: ``marks`` per change, ``odd`` replaces the answer of one «change_pass_attempt»."""
    found = []
    for i, given in marks.items():
        for n in range(1, passes + 1):
            for attempt in (1, 2):
                raw = odd.get(f"{i}_{n}_{attempt}", answer(reading(cases.sids(i), given)) if attempt == 1 else None)
                if raw:
                    found.append({"arm": arm, "change": i, "pass": n, "role": "reader", "round": 1, "attempt": attempt} | raw)
    return found


def two_arms(only_l: int, only_s: int) -> dict:
    """L alone is right on the first ``only_l`` changes, S alone on the next ``only_s``, both on the rest."""
    right = same(UNTOUCHED, ["S1"])
    wrong_s, wrong_l = UNTOUCHED[:only_l], UNTOUCHED[only_l : only_l + only_s]
    s = right | same(wrong_s, [])
    large = right | same(wrong_l, [])
    return score.count(cases.load(), tasks(right), stored("S", s) + stored("L", large), None)["comparisons"]["A1"]


@pytest.mark.parametrize(
    ("only_l", "only_s", "p", "shown"),
    [(6, 0, 0.03125, True), (5, 0, 0.0625, False), (8, 1, 0.03906, True), (7, 1, 0.07031, False), (10, 2, 0.03857, True), (9, 2, 0.06543, False), (0, 6, 0.03125, True), (0, 0, 1.0, False)],
)
def test_known_results_of_the_sign_test(only_l, only_s, p, shown):
    got = two_arms(only_l, only_s)
    assert (got["only_a"], got["only_b"], got["p"], got["shown"]) == (only_l, only_s, p, shown)
    assert got["better"] == ((("L" if only_l > only_s else "S")) if shown else None)


def test_one_changed_answer_changes_the_result():
    marks = same(UNTOUCHED, ["S1"])
    s, large = marks | same(UNTOUCHED[:6], []), stored("L", marks)
    judged = tasks(marks)
    first = UNTOUCHED[0]
    better = answer(reading(cases.sids(first), ["S1"]))
    assert score.count(cases.load(), judged, stored("S", s) + large, None)["comparisons"]["A1"]["shown"]
    one = score.count(cases.load(), judged, stored("S", s, **{f"{first}_1_1": better}) + large, None)
    assert one["comparisons"]["A1"]["shown"] and one["arms"]["S"]["wrongly_missed"] == 17  # one of three passes is not enough
    two = score.count(cases.load(), judged, stored("S", s, **{f"{first}_1_1": better, f"{first}_2_1": better}) + large, None)
    assert not two["comparisons"]["A1"]["shown"] and two["comparisons"]["A1"]["only_a"] == 5


def test_an_unreadable_answer_costs_the_pass_and_a_missing_one_the_arm():
    marks = same(UNTOUCHED, [])
    first, bad = UNTOUCHED[0], answer("{")
    with pytest.raises(score.Missing):  # unreadable once, and never asked again
        score.count(cases.load(), tasks(marks), stored("S", marks, **{f"{first}_1_1": bad}), None)
    both = {f"{first}_{n}_{a}": bad for n in (1, 2) for a in (1, 2)}
    arm = score.count(cases.load(), tasks(marks), stored("S", marks, **both), None)["arms"]["S"]
    assert arm["error_free"] == 29 and arm["unreadable"] == [[first, 1], [first, 2]]  # although nothing was the right answer
    with pytest.raises(score.Missing):
        score.count(cases.load(), tasks(marks), stored("S", marks)[1:], None)


def test_what_he_left_out_is_counted_and_not_judged_and_few_changes_are_not_tested():
    marks = same(UNTOUCHED, ["S1"])
    left = {UNTOUCHED[0]: {"nicht_entscheidbar": True}, UNTOUCHED[1]: {"gelesen": False}, UNTOUCHED[2]: {"anderswo": "Seite 9"}}
    result = score.count(cases.load(), tasks(marks, **left), stored("S", marks) + stored("L", marks), None)
    assert result["judged"] == 28 and result["undecidable"] == [UNTOUCHED[0]] and result["not_finished"] == [UNTOUCHED[1]]
    assert result["reason_elsewhere"] == [UNTOUCHED[2]]
    few = same(UNTOUCHED[:19], ["S1"])
    result = score.count(cases.load(), tasks(few), stored("S", same(marks, [])) + stored("L", marks), None)
    assert result["judged"] == 19 and not result["comparisons"]["A1"]["tested"] and not result["comparisons"]["A1"]["shown"]


def test_an_arm_must_be_complete_for_changes_that_do_not_count_too():
    marks = same(UNTOUCHED, ["S1"])
    left = tasks(marks, **{UNTOUCHED[-1]: {"nicht_entscheidbar": True}})
    assert score.count(cases.load(), left, stored("S", marks), None)["arms"]["S"]["answers"] == 87
    with pytest.raises(score.Missing):
        score.count(cases.load(), left, stored("S", marks)[:-1], None)


def test_an_incomplete_arm_is_refused_even_if_no_judgement_counts():
    marks = same(UNTOUCHED, ["S1"])
    unfinished = tasks(marks, **{i: {"gelesen": False} for i in UNTOUCHED})
    assert score.count(cases.load(), unfinished, stored("S", marks), None)["judged"] == 0
    with pytest.raises(score.Missing):
        score.count(cases.load(), unfinished, stored("S", marks)[:-1], None)


def test_a_kept_instruction_is_said_before_any_arm_is_counted():
    marks = same(UNTOUCHED, ["S1"])
    kept = {"winner": 0, "metric_calls": 5, "candidates": [{"score": 0.5}]}
    for arms in ([], stored("L", marks)):
        result = score.count(cases.load(), tasks(marks), arms, kept)
        assert result["comparisons"]["A3"]["satz"] == "Das Programm fand keine bessere Anweisung als die von Hand."


def test_a_missing_comparison_closes_the_ones_after_it():
    marks, nothing = same(UNTOUCHED, ["S1"]), same(UNTOUCHED, [])
    only = score.count(cases.load(), tasks(marks), stored("S", nothing) + stored("SG", marks), None)["comparisons"]
    assert set(only) == {"A3"} and not only["A3"]["tested"]
    two = score.count(cases.load(), tasks(marks), stored("S", nothing) + stored("L", marks) + stored("SG", marks), None)["comparisons"]
    assert two["A1"]["shown"] and not two["A3"]["tested"]


def test_a_winner_that_is_not_measured_yet_is_no_failed_search():
    marks = same(UNTOUCHED, ["S1"])
    found = {"winner": 1, "metric_calls": 5, "candidates": [{"score": 0.5}, {"score": 0.6}]}
    result = score.count(cases.load(), tasks(marks), stored("S", marks), found)
    assert result["comparisons"]["A3"]["satz"] == "Die Anweisung vom Programm ist noch nicht gemessen."


def test_a_measured_winner_without_its_partner_is_not_called_unmeasured():
    marks = same(UNTOUCHED, ["S1"])
    found = {"winner": 1, "metric_calls": 5, "candidates": [{"score": 0.5}, {"score": 0.6}]}

    def says(judged, arms):
        return score.count(cases.load(), judged, arms, found)["comparisons"]["A3"]["satz"]

    alone = says(tasks(marks), stored("SG", marks))
    assert alone == "Noch nicht verglichen: Der kleine Leser allein ist noch nicht gemessen."
    unfinished = tasks(marks, **{i: {"gelesen": False} for i in UNTOUCHED})
    assert says(unfinished, stored("S", marks) + stored("SG", marks)) == "Nicht verglichen: Kein Urteil zählt."
    assert says(tasks(marks), stored("S", marks)) == "Die Anweisung vom Programm ist noch nicht gemessen."


def test_the_count_refuses_a_foreign_sheet():
    raw = config.CASES.read_bytes()
    good = {"schema": "reason-review-answers/1", "sheet": config.SHEET, "cases_sha256": config.CASES_SHA256, "tasks": tasks({"c003": ["S1"]})}
    assert score.sheet(good, raw) == good["tasks"]
    for wrong in ({"schema": "x"}, {"sheet": "x"}, {"cases_sha256": "x"}, {"tasks": tasks({"c999": []})}, {"tasks": tasks({"c003": ["S99"]})}):
        with pytest.raises(SystemExit, match="STOP"):
            score.sheet(good | wrong, raw)


def test_after_a_question_without_an_answer_the_next_ones_are_hints_only():
    marks = same(UNTOUCHED, ["S1"])
    nothing = same(UNTOUCHED, [])
    arms = stored("S", nothing) + stored("L", nothing) + stored("SG", marks)
    result = score.count(cases.load(), tasks(marks), arms, None)["comparisons"]
    assert result["A1"]["tested"] and not result["A1"]["shown"]
    assert result["A3"]["only_a"] == 30 and not result["A3"]["tested"] and "Hinweis" in result["A3"]["satz"]
    kept = {"winner": 0, "metric_calls": 5, "candidates": [{"score": 0.5}]}
    result = score.count(cases.load(), tasks(marks), stored("S", marks), kept)
    assert result["comparisons"]["A3"]["satz"].startswith("Das Programm fand keine bessere")


def test_both_readers_of_an_answer_agree():
    """score.py shares no code with the flow; on good and bad answers they must see the same."""
    sids = cases.sids("A07")
    good = reading(sids, ["S6", "S3"])
    odd = [good, reading(sids[:-1], []), reading([*sids, "S2"], []), reading([*sids, "S99"], ["S99"]), "{", {}, [], {"saetze": None}, {"saetze": [1]}]
    for raw in [answer(x) for x in odd] + [answer(good, stop="length"), answer(good, stop="refusal")]:
        rows, _ = request.read_reader(raw, sids)
        assert score.marked(raw, sids) == (None if rows is None else [r["s"] for r in rows if r["grund"]])
    for raw in [verdict("bleibt"), verdict("weg", s="S9"), {"urteil": "bleibt"}, verdict("bleibt") | {"trifft_zu": "x"}, "", verdict("weg") | {"urteil": "ja"}]:
        read, _ = request.read_critic(answer(raw))
        assert score.verdict(answer(raw)) == (read and read["urteil"])


def test_flow_and_score_show_the_same_sentences_on_the_same_stored_answers(tmp_path):
    send = Sender()
    for arm in ("S", "SC", "described-reread"):
        go(arm, tmp_path, send)
    stored_answers = {runner.Answers.key(r["arm"], r["change"], r): r for r in records(tmp_path) if "raw" in r}
    ask = runner.asker("described-reread", runner.Answers(tmp_path), send=None)
    for i in UNTOUCHED[:8]:
        app = flow.build(ask, InMemorySaver())
        flow.advance(app, "r", i, {"critic": "large", "reread": True})
        arm = score.Arm("described-reread", stored_answers, {i: cases.sids(i)})
        assert arm.shown(i, 1) == (True, flow.halt(app, "r")["shown"])
