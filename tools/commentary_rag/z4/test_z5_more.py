"""The 100 further answers (z5_more.py) on invented questions, answers and verdicts: no network, no
model, no data of the measurement."""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import generation
import z5_judge as zj
import z5_more as zm

EDITION = "2031-07-01"
GOOD = {"status": "answered", "claims": [{"text": "Erfunden.", "citations": ["2031/p01"]}],
        "missing_evidence": []}  # fmt: skip


def _kept(n: int) -> dict:
    """An invented ranking of ``n`` questions over twelve passages."""
    passages = {
        f"2031/p{k:02d}": {"passage_id": f"2031/p{k:02d}", "edition": EDITION, "page": k,
                           "page_label": str(k), "section": "2.1", "section_title": "Erfunden",
                           "document_title": "Kommentar", "context": None, "text": f"Satz {k}."}
        for k in range(1, 13)
    }  # fmt: skip
    return {"passages": passages, "rankings": {f"q{i:02d}": list(passages) for i in range(1, n + 1)}}


class Provider(httpx.BaseTransport):
    """Both providers' wire: counts, then answers as the script says, by the question's number."""

    def __init__(self, script=None) -> None:
        self.script = script or {}  # number of the question: what each call to it brings
        self.asked: list[int] = []
        self.bodies: list[dict] = []
        self.timeouts: list[dict] = []

    def handle_request(self, request):
        """One reply, by the number of the question in the request."""
        body = json.loads(request.content)
        local = request.url.path == "/api/chat"
        self.bodies.append(body)
        self.timeouts.append(request.extensions.get("timeout") or {})
        if request.url.path.endswith("/count_tokens"):
            return httpx.Response(200, json={"input_tokens": 9})
        if local and body["options"]["num_predict"] == 1:
            return httpx.Response(200, json={"message": {"content": "x"}, "prompt_eval_count": 9})
        text = json.dumps(body["messages"], ensure_ascii=False)
        number = int(text.split("Frage ")[1][:2]) if "Frage " in text else 0
        self.asked.append(number)
        left = self.script.get(number)
        what = left.pop(0) if isinstance(left, list) and left else left or GOOD
        if isinstance(what, BaseException):
            raise what
        if isinstance(what, int):
            return httpx.Response(what, json={"type": "error", "error": {"type": "x", "message": "x"}})
        stop, said = what if isinstance(what, tuple) else ("end", what)
        said = said if isinstance(said, str) else json.dumps(said)
        if local:
            return httpx.Response(200, json={
                "message": {"role": "assistant", "content": said}, "prompt_eval_count": 9,
                "eval_count": 5, "done_reason": "length" if stop == "cut" else "stop"})  # fmt: skip
        return httpx.Response(200, json={
            "id": "m", "type": "message", "role": "assistant", "model": generation.MODEL,
            "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": said}],
            "stop_reason": {"end": "end_turn", "cut": "max_tokens"}.get(stop, stop),
            "stop_sequence": None, "usage": {"input_tokens": 9, "output_tokens": 5}})  # fmt: skip


def _writer(folder: Path, provider: Provider, n: int = 3, name: str = zm.CLAUDE, **more) -> zm.Writer:
    wanted = [zm.Asked(f"main-q{i:02d}", f"Frage {i:02d}?", (EDITION,), name) for i in range(1, n + 1)]
    kept = _kept(n)
    return zm.Writer(
        name=name, wanted=wanted, kept=kept, listed=zm.digests(wanted, kept),
        ledger=zm.Ledger("answers-x.jsonl", run=folder / "run", copy=folder / "copy"),
        inner=provider, say=lambda *a, **k: None, **more,
    )  # fmt: skip


def _slow() -> httpx.ReadTimeout:
    return httpx.ReadTimeout("no reply")


def _all(writer: zm.Writer) -> dict[str, str]:
    """The outcomes of a finished run, also where more than 5 % of so few fell out."""
    try:
        return writer.run()
    except zm.Refused as refused:
        assert str(refused).endswith("fell out: find the cause")
        return writer.state()


# --- the two requests as sent ------------------------------------------------------------------


def test_the_request_to_claude_carries_the_values_of_december(tmp_path: Path) -> None:
    provider = Provider()
    _writer(tmp_path, provider, 1).run()
    count, sent = provider.bodies
    assert sent["model"] == "claude-opus-5-5" and sent["max_tokens"] == 32_000
    assert sent["output_config"]["effort"] == "high" and sent["thinking"] == {"type": "adaptive"}
    assert sent["output_config"]["format"] == {
        "type": "json_schema", "schema": generation.ANSWER_SCHEMA}  # fmt: skip
    assert sent["system"] == generation.SYSTEM_PROMPT
    assert not {"temperature", "seed", "tools", "top_p"} & set(sent)
    assert provider.timeouts[1]["read"] == 600.0
    text = sent["messages"][0]["content"]
    assert text.startswith("<frage>Frage 01?</frage>\n<ausgaben>2031-07-01</ausgaben>")
    assert text.count("<passage id=") == 10 and "2031/p11" not in text  # the ten best, no more
    assert {k: v for k, v in sent.items() if k != "max_tokens"} == count


def test_the_request_to_the_local_model_carries_the_values_of_the_product(tmp_path: Path) -> None:
    provider = Provider()
    _writer(tmp_path, provider, 1, zm.LOCAL).run()
    count, sent = provider.bodies
    assert sent["model"] == "qwen3.5:9b-q4_K_M" and sent["think"] is False
    assert sent["options"] == {
        "temperature": 0, "seed": 0, "num_ctx": 16_384, "num_predict": 8_192}  # fmt: skip
    assert sent["format"] == generation.ANSWER_SCHEMA and sent["stream"] is False
    assert [m["role"] for m in sent["messages"]] == ["system", "user"]
    assert sent["messages"][0]["content"] == generation.SYSTEM_PROMPT
    # since 29 December the limit holds for the whole call: what is left of its 900 seconds
    assert "tools" not in sent and provider.timeouts[1]["read"] == pytest.approx(900, abs=2)
    assert count == {**sent, "options": {**sent["options"], "num_predict": 1}}


def test_a_request_that_is_not_on_the_list_is_not_sent(tmp_path: Path) -> None:
    provider = Provider()
    writer = _writer(tmp_path, provider)
    writer.kept["passages"]["2031/p10"]["text"] = "Another text."
    with pytest.raises(zm.Refused, match="not on the list"):
        writer.run()
    assert provider.bodies == []
    assert zm.replies(writer.ledger.rows) == {}


def test_the_digest_holds_the_order_inside_a_field_and_not_that_of_the_outermost_names() -> None:
    assert zm.canonical({"a": 1, "b": {"x": 1, "y": 2}}) == zm.canonical({"b": {"x": 1, "y": 2}, "a": 1})
    assert zm.canonical({"b": {"x": 1, "y": 2}}) != zm.canonical({"b": {"y": 2, "x": 1}})


# --- what falls out ----------------------------------------------------------------------------

OUTSIDE = {**GOOD, "claims": [{"text": "Erfunden.", "citations": ["2031/p11"]}]}


@pytest.mark.parametrize("name", [zm.CLAUDE, zm.LOCAL])
@pytest.mark.parametrize(
    ("reply", "outcome"),
    [
        (("cut", '{"status": "answ'), zm.CUT),
        (("cut", GOOD), zm.CUT),
        ("Das ist kein JSON.", zm.FORM),
        ({"status": "answered"}, zm.FORM),
        (OUTSIDE, zm.OUTSIDE),
        (GOOD, zm.ANSWER),
    ],
)
def test_a_reply_is_read_once_and_kept_whole(tmp_path: Path, name, reply, outcome) -> None:
    provider = Provider({2: reply})
    writer = _writer(tmp_path, provider, name=name)
    assert _all(writer)["main-q02"] == outcome
    assert provider.asked == [1, 2, 3]  # none of the last three classes is asked again
    raw = zm.replies(writer.ledger.rows)["main-q02"]["raw"]
    said = raw["message"]["content"] if name == zm.LOCAL else raw["content"][1]["text"]
    wanted = reply[1] if isinstance(reply, tuple) else reply
    assert said == (wanted if isinstance(wanted, str) else json.dumps(wanted))
    copy = tmp_path / "copy" / "answers-x.jsonl"
    assert copy.read_bytes() == (tmp_path / "run" / "answers-x.jsonl").read_bytes()


def test_a_declined_reply_is_not_the_asked_form(tmp_path: Path) -> None:
    writer = _writer(tmp_path, Provider({1: ("refusal", "")}))
    assert _all(writer)["main-q01"] == zm.FORM


def test_a_call_without_a_reply_is_made_once_more_at_the_end(tmp_path: Path) -> None:
    provider = Provider({1: [_slow(), GOOD], 2: [_slow(), 529]})
    done = _writer(tmp_path, provider).run
    with pytest.raises(zm.Refused, match="1 of all 3 fell out"):
        done()
    assert provider.asked == [1, 2, 3, 1, 2]
    rows = zm.Ledger("answers-x.jsonl", run=tmp_path / "run", copy=tmp_path / "copy").rows
    assert [r["class"] for r in rows if r["kind"] == "failure"] == [
        "ReadTimeout", "ReadTimeout", "HTTP 529"]  # fmt: skip
    assert zm.tries(rows) == Counter({"main-q01": 1, "main-q02": 2})


@pytest.mark.parametrize("status", zm.REJECTED)
def test_a_refused_request_stops_the_run_at_once(tmp_path: Path, status: int) -> None:
    provider = Provider({1: status})
    with pytest.raises(zm.Refused, match=f"HTTP {status}"):
        _writer(tmp_path, provider).run()
    assert provider.asked == [1]


def test_two_of_the_first_twenty_stop_the_generator_until_the_cause_is_noted(tmp_path: Path) -> None:
    provider = Provider({3: "kein JSON", 5: ("cut", "")})
    writer = _writer(tmp_path, provider, 45)
    with pytest.raises(zm.Refused, match="2 of the first 20 fell out"):
        writer.run()
    assert len(provider.asked) == 20
    with pytest.raises(zm.Refused, match="2 of the first 20 fell out"):
        writer.run()
    writer.ledger.keep({"kind": "cause", "answer": "", "stop": "the first 20", "text": "the model"})
    done = writer.run()  # 2 of 45 are no more than 5 %
    assert Counter(done.values()) == {zm.ANSWER: 43, zm.FORM: 1, zm.CUT: 1}


def test_the_first_twenty_are_the_first_twenty_questions(tmp_path: Path) -> None:
    provider = Provider({1: [_slow(), GOOD], 2: "kein JSON", 21: "kein JSON"})
    done = _writer(tmp_path, provider, 45).run()  # question 21 is none of them, question 1 is still open then
    assert Counter(done.values()) == {zm.ANSWER: 43, zm.FORM: 2}
    provider = Provider({1: [_slow(), _slow()], 2: "kein JSON"})
    with pytest.raises(zm.Refused, match="2 of the first 20 fell out"):
        _writer(tmp_path / "more", provider, 45).run()
    assert provider.asked[-1] == 1  # stopped as soon as the repeat failed


def test_the_sheet_waits_for_every_answer_and_every_cause(tmp_path: Path) -> None:
    one = _writer(tmp_path / "a", Provider({i: [_slow(), GOOD] for i in range(2, 7)}), 8)
    with pytest.raises(zm.Refused, match="5 calls in a row"):
        one.run()
    with pytest.raises(zm.Refused, match="7 answers are not finished"):
        zm.ready_for_the_sheet({zm.CLAUDE: one.ledger.rows}, one.wanted, one.supplied)
    one.run()
    two = _writer(tmp_path / "b", Provider({5: "kein JSON"}), 8, zm.LOCAL)
    _all(two)
    ledgers = {zm.CLAUDE: one.ledger.rows, zm.LOCAL: two.ledger.rows}  # each names its own rows
    with pytest.raises(zm.Refused, match="1 of all 8 fell out: find the cause before"):
        zm.ready_for_the_sheet(ledgers, [*one.wanted, *two.wanted], one.supplied)
    two.ledger.keep({"kind": "cause", "answer": "", "stop": "all 8", "text": "the model"})
    ledgers[zm.LOCAL] = two.ledger.rows
    zm.ready_for_the_sheet(ledgers, [*one.wanted, *two.wanted], one.supplied)


def test_more_than_five_percent_at_the_end_ask_for_the_cause(tmp_path: Path) -> None:
    provider = Provider({21: "kein JSON", 22: "kein JSON"})
    with pytest.raises(zm.Refused, match="2 of all 22 fell out"):
        _writer(tmp_path, provider, 22).run()
    assert len(provider.asked) == 22


# --- outages and interruptions -----------------------------------------------------------------


def test_five_calls_in_a_row_without_a_reply_are_no_try(tmp_path: Path) -> None:
    provider = Provider({i: [_slow(), GOOD] for i in range(2, 7)})
    writer = _writer(tmp_path, provider, 8)
    with pytest.raises(zm.Refused, match="5 calls in a row"):
        writer.run()
    assert provider.asked == [1, 2, 3, 4, 5, 6]
    assert zm.tries(writer.ledger.rows) == Counter()
    assert set(writer.run().values()) == {zm.ANSWER}
    assert provider.asked[6:] == [0, 2, 3, 4, 5, 6, 7, 8]  # a short call of its own, then on


def test_an_outage_nobody_noted_is_seen_at_the_restart(tmp_path: Path, monkeypatch) -> None:
    provider = Provider({i: [_slow(), GOOD] for i in range(1, 6)})
    writer = _writer(tmp_path, provider, 6)
    monkeypatch.setattr(writer, "_outage", lambda: None if len(provider.asked) < 5 else (_ for _ in ()).throw(KeyboardInterrupt()))
    with pytest.raises(KeyboardInterrupt):
        writer.run()
    with pytest.raises(zm.Refused, match="5 calls in a row"):
        _writer(tmp_path, provider, 6).run()
    assert len(provider.asked) == 5
    assert set(_writer(tmp_path, provider, 6).run().values()) == {zm.ANSWER}


def test_the_run_stays_stopped_while_the_short_call_gets_no_reply(tmp_path: Path) -> None:
    provider = Provider({0: [_slow()], **{i: [_slow(), GOOD] for i in range(1, 6)}})
    writer = _writer(tmp_path, provider, 6)
    with pytest.raises(zm.Refused, match="5 calls in a row"):
        writer.run()
    with pytest.raises(zm.Refused, match="still down"):
        writer.run()
    assert provider.asked == [1, 2, 3, 4, 5, 0]
    assert zm.tries(writer.ledger.rows) == Counter()


def test_the_same_questions_failing_after_an_answered_call_are_no_outage(tmp_path: Path) -> None:
    provider = Provider({i: [_slow() for _ in range(9)] for i in range(1, 6)})
    writer = _writer(tmp_path, provider, 8)
    with pytest.raises(zm.Refused, match="5 calls in a row"):
        writer.run()
    with pytest.raises(zm.Refused, match="it is no outage"):
        writer.run()
    assert zm.tries(writer.ledger.rows) == Counter({f"main-q0{i}": 2 for i in range(1, 6)})
    assert Counter(writer.state().values()) == {zm.NO_REPLY: 5}
    with pytest.raises(zm.Refused, match="5 of all 8 fell out"):
        writer.run()
    assert provider.asked[-3:] == [6, 7, 8]  # none of the five is asked a third time


@pytest.mark.parametrize("name", [zm.CLAUDE, zm.LOCAL])
def test_a_run_killed_in_the_middle_asks_no_question_twice(tmp_path: Path, monkeypatch, name) -> None:
    provider = Provider({3: [KeyboardInterrupt(), GOOD]})  # killed while the call is out
    with pytest.raises(KeyboardInterrupt):
        _writer(tmp_path, provider, 5, name).run()
    monkeypatch.setattr(zm, "read", lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
    with pytest.raises(KeyboardInterrupt):  # killed right after the first reply is kept
        zm_writer = _writer(tmp_path, provider, 5, name)
        monkeypatch.setattr(zm, "outcomes", lambda *a: {})
        zm_writer.run()
    monkeypatch.undo()
    done = _writer(tmp_path, provider, 5, name).run()
    assert set(done.values()) == {zm.ANSWER} and len(done) == 5
    assert provider.asked == [1, 2, 3, 3, 4, 5]  # 3 had no reply the first time
    assert zm.tries(_writer(tmp_path, provider, 5, name).ledger.rows) == Counter()


SECOND_WRITER = """
import json, sys, time
from pathlib import Path
sys.path[:0] = [sys.argv[1], str(Path(sys.argv[1]).parent)]
import test_z5_more as t
folder = Path(sys.argv[2])

class Slow(t.Provider):
    def handle_request(self, request):
        (folder / "asks").write_text("")
        while not (folder / "go").exists():
            time.sleep(0.01)
        return super().handle_request(request)

print(sorted(t._writer(folder, Slow(), 3, sys.argv[3]).run().values()))
"""


def _until(there: Path) -> None:
    for _ in range(3_000):
        if there.exists():
            return
        time.sleep(0.01)
    raise AssertionError(f"{there.name} never came")


@pytest.mark.parametrize("name", [zm.CLAUDE, zm.LOCAL])
def test_a_second_process_writes_nothing_while_the_first_is_at_work(tmp_path: Path, name: str) -> None:
    first = subprocess.Popen(
        [sys.executable, "-c", SECOND_WRITER, str(Path(__file__).parent), str(tmp_path), name], stdout=subprocess.PIPE)  # fmt: skip
    try:
        _until(tmp_path / "asks")  # it holds its folder and waits for a reply
        provider = Provider()
        before = (tmp_path / "run/answers-x.jsonl").read_bytes()
        with pytest.raises(zm.Refused, match="another process is at work with answers-x"):
            _writer(tmp_path, provider, 3, name).run()
        assert provider.bodies == [] and (tmp_path / "run/answers-x.jsonl").read_bytes() == before
    finally:
        (tmp_path / "go").write_text("")
        out, _ = first.communicate(timeout=30)
    assert out.decode().strip() == str([zm.ANSWER] * 3) and first.returncode == 0
    writer = _writer(tmp_path, provider, 3, name)
    assert len(writer.run()) == 3 and provider.bodies == []  # free again, and everything is there
    assert Counter(r["answer"] for r in writer.ledger.rows if r["kind"] == "reply") == {
        f"main-q0{i}": 1 for i in (1, 2, 3)}  # fmt: skip


def test_a_stopped_wait_for_the_shared_lock_is_no_call(tmp_path: Path) -> None:
    @contextlib.contextmanager
    def stopped():
        raise KeyboardInterrupt
        yield

    provider = Provider()
    writer = _writer(tmp_path, provider, 2, zm.LOCAL, lock=stopped)
    with pytest.raises(KeyboardInterrupt):
        writer.run()
    assert writer.ledger.rows == [] and provider.bodies == []
    provider = Provider({2: [KeyboardInterrupt(), GOOD]})  # stopped while a call is out: that is one
    with pytest.raises(KeyboardInterrupt):
        _writer(tmp_path, provider, 2, zm.LOCAL).run()
    writer = _writer(tmp_path, provider, 2, zm.LOCAL)
    writer.run()
    assert zm.booked(writer.folder) == {"calls": 3, "cut_off_by_a_stop": 1}


def test_a_slice_ends_by_itself_and_the_next_one_goes_on(tmp_path: Path) -> None:
    provider = Provider()
    assert _writer(tmp_path, provider, minutes=0).run() == {}
    assert provider.asked == []
    assert len(_writer(tmp_path, provider, minutes=5).run()) == 3


def test_the_books_hold_every_call(tmp_path: Path) -> None:
    writer = _writer(tmp_path, Provider({1: [_slow(), GOOD]}))
    writer.run()
    events = zm.zb.read(writer.books.path)
    assert Counter(e["event"] for e in events) == {"pin": 1, "reserve": 4, "settle": 4}
    assert {e.get("basis") for e in events if e["event"] == "settle"} == {"usage", "reservation"}


# --- the turn at the local model ---------------------------------------------------------------


def test_the_local_model_is_free_after_six_quiet_minutes() -> None:
    seen, slept = [[], ["python 7"], *[[]] * 13], []
    zm.wait_until_free(lambda: seen.pop(0), slept.append, lambda *a, **k: None)
    assert seen == [] and slept == [30] * 14  # quiet, somebody, then thirteen looks over six minutes


def test_every_ten_questions_somebody_else_goes_first(tmp_path: Path) -> None:
    there, waited = [], []
    turn = zm.Turn(tmp_path, look=lambda: there, wait=lambda: waited.append(turn._asked))
    for n in range(21):
        if n == 15:
            there.append("python 7")
        turn.ready()
        turn.used()
    assert waited == [0, 20]
    zm.Turn(tmp_path, look=lambda: [], wait=lambda: waited.append("again")).ready()
    assert waited == [0, 20]  # a next slice of the same turn does not wait anew


class _Shared:
    """An invented shared lock and an invented clock: who took it when, and for how long."""

    def __init__(self) -> None:
        self.now, self.log = 0.0, []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.log.append(("wait", seconds))
        self.now += seconds

    @contextlib.contextmanager
    def take(self):
        """The lock."""
        self.log.append(("taken", self.now))
        yield
        self.log.append(("free", self.now))


def _blocks(seconds: list[float]) -> list[tuple[str, float]]:
    shared = _Shared()
    blocks = zm.Blocks(shared.take, shared.clock, shared.sleep)
    for s in seconds:
        with blocks():
            assert shared.log[-1][0] == "taken"  # held during every answer
            shared.now += s
    blocks.release()
    return shared.log


def test_the_shared_lock_is_taken_for_ten_answers_and_then_free_for_twenty_seconds() -> None:
    assert _blocks([20.0] * 23) == [
        ("taken", 0.0), ("free", 200.0), ("wait", 20.0), ("taken", 220.0), ("free", 420.0), ("wait", 20.0),
        ("taken", 440.0), ("free", 500.0)]  # fmt: skip


def test_no_answer_begins_after_ten_minutes_and_one_that_has_begun_runs_to_its_end() -> None:
    assert _blocks([150.0] * 5) == [
        ("taken", 0.0), ("free", 600.0), ("wait", 20.0), ("taken", 620.0), ("free", 770.0)]  # fmt: skip
    assert _blocks([590.0, 300.0, 10.0])[1] == ("free", 890.0)
    assert _blocks([900.0, 10.0])[1] == ("free", 900.0)


def test_nobody_waits_for_ollama_while_holding_the_shared_lock(tmp_path: Path) -> None:
    shared, seen = _Shared(), []
    blocks = zm.Blocks(shared.take, shared.clock, shared.sleep)

    def look() -> list[str]:
        seen.append(blocks._held is None)
        return ["python 7"]

    turn = zm.Turn(tmp_path, look=look, wait=lambda: seen.append(blocks._held is None), release=blocks.release)
    for _ in range(11):
        turn.ready()
        with blocks():
            shared.now += 90.0  # seven answers fill ten minutes: the look falls inside the second block
        turn.used()
    assert seen == [True, True, True] and blocks._held is not None
    assert [k for k, _ in shared.log] == ["taken", "free", "wait", "taken", "free", "wait", "taken"]


OTHER_SESSION = """
import fcntl, sys, time
from pathlib import Path
lock, folder = Path(sys.argv[1]), Path(sys.argv[2])
with lock.open("w") as held:
    (folder / "waits").write_text("")
    fcntl.flock(held, fcntl.LOCK_EX)
    (folder / "had-it").write_text("")
    time.sleep(0.2)
"""


@contextlib.contextmanager
def another_session(tmp_path: Path, monkeypatch):
    """A real shared lock in a temporary file, blocks of three with a pause of one second, and another
    process that waits for the lock from the first question on: ``seen`` says at each question
    whether it had it already."""

    lock, seen, started = tmp_path / "shared.lock", [], []
    monkeypatch.setattr(zm, "SHARED_LOCK", lock)
    monkeypatch.setattr(zm, "BLOCK_ANSWERS", 3)
    monkeypatch.setattr(zm, "BLOCK_PAUSE_S", 1.0)

    def at_a_question() -> None:
        if not started:
            started.append(subprocess.Popen([sys.executable, "-c", OTHER_SESSION, str(lock), str(tmp_path)]))
            while not (tmp_path / "waits").exists():
                time.sleep(0.01)
            time.sleep(0.1)  # it stands at the lock now
        seen.append((tmp_path / "had-it").exists())

    yield at_a_question, seen
    assert started[0].wait(10) == 0


def test_a_block_runs_through_and_another_process_gets_the_lock_in_the_pause(tmp_path: Path, monkeypatch) -> None:
    with another_session(tmp_path, monkeypatch) as (at_a_question, seen):

        class Slow(Provider):
            """The local model, with the other process at the lock."""

            def handle_request(self, request):
                """One reply."""
                if json.loads(request.content)["options"]["num_predict"] != 1:
                    at_a_question()
                return super().handle_request(request)

        writer = _writer(tmp_path, Slow(), 5, zm.LOCAL, lock=zm.Blocks())
        writer.ledger.keep({"kind": "outage", "answer": "", "rows": []})  # so that the short call runs too
        done = writer.run()
    assert set(done.values()) == {zm.ANSWER} and len(done) == 5
    # the short call and two answers are the first block; then the other process, then the rest
    assert seen == [False, False, False, True, True, True]
    with zm.heavy():  # and the lock is free at the end
        pass


def test_a_run_in_blocks_writes_every_answer_once_and_frees_the_lock_after_an_error(tmp_path: Path) -> None:
    shared = _Shared()
    blocks = zm.Blocks(shared.take, shared.clock, shared.sleep)
    provider = Provider({14: 400})
    with pytest.raises(zm.Refused, match="HTTP 400"):
        _writer(tmp_path, provider, 23, zm.LOCAL, lock=blocks).run()
    blocks.release()
    assert [k for k, _ in shared.log] == ["taken", "free", "wait", "taken", "free"]
    again = Provider()
    ledger = tmp_path / "run/answers-x.jsonl"  # the refused call is an error of ours: taken out for this test
    rows = [r for r in ledger.read_text().splitlines() if '"failure"' not in r]
    ledger.write_text("\n".join(rows) + "\n")
    done = _writer(tmp_path, again, 23, zm.LOCAL, lock=zm.Blocks(shared.take, shared.clock, shared.sleep)).run()
    assert len(done) == 23 and provider.asked[:13] + again.asked == list(range(1, 24))


def test_the_questions_and_the_reserve_are_161_answers() -> None:
    case = {"question": "?", "edition": EDITION, "reserve": None}
    rows = [{**case, "id": "a", "route": "claude", "reserve": {"route": "local", "step": 2}},
            {**case, "id": "b", "route": "local", "reserve": {"route": "claude", "step": 1}},
            {**case, "id": "c", "route": "local"}]  # fmt: skip
    assert [(w.question_id, w.generator) for w in zm.asked({"cases": rows})] == [
        ("main-a", "claude"), ("main-b", "local"), ("main-c", "local"),
        ("reserve-b", "claude"), ("reserve-a", "local")]  # fmt: skip


# --- the sheet and his verdicts, on an invented one --------------------------------------------

PASSAGE = "2026-07-01/p3/s2.1/3"
IN_TIME, LATE = "2027-01-02T20:59:59.000Z", "2027-01-02T21:00:00.000Z"


def _case(name: str, group: str, section: str, reserve: int | None = None, route: str = "claude") -> dict:
    return {
        "id": name, "group": group, "edition": "2026-07-01", "section": section, "position": "1234.00",
        "designation": "Erfunden", "question": f"Frage {name}?", "open_points": [], "marked": [],
        "statements": [] if group == "not-answered" else ["Erste Pflichtaussage."],
        "not_stated": "eine Zahl" if group == "not-answered" else None, "route": route,
        "reserve": {"route": "local", "step": reserve} if reserve else None,
    }  # fmt: skip


def _answer(name: str, kind: str, case: str | None, claims: int = 1) -> dict:
    return {
        "id": name, "set": kind, "case": case, "question": "?", "editions": ["2026-07-01"],
        "positions": ["1234.00"], "section": None, "status": "answered", "missing_evidence": [],
        "claims": [{"text": f"Aussage {n}.", "citations": [PASSAGE]} for n in range(claims)],
    }  # fmt: skip


class Sheet:
    """An invented sheet: main answers, two numbers of the other check, a reserve in steps."""

    def __init__(self, cases: list[dict]) -> None:
        self.held = {"cases": cases}
        later = sorted((c for c in cases if c["reserve"]), key=lambda c: c["reserve"]["step"])
        rows = [_answer(f"main-{c['id']}", "main", c["id"]) for c in cases]
        rows += [_answer("p01", "product", None, 2), _answer("k01", "control", None)]
        rows += [_answer(f"reserve-{c['id']}", "reserve", c["id"]) for c in later]
        self.answers = {"answers": rows}
        self.key = {"sheet": "abc", "items": [
            {"id": f"n{n:03d}", "answer": r["id"]} for n, r in enumerate(rows, 1)]}  # fmt: skip

    def export(self, part: int, said: dict, *, first: dict | None = None, steps: int = 0, **changed) -> dict:
        """His export: ``said`` gives a verdict, or a whole row, by the answer's id; `ja` otherwise."""
        ident = {i["id"]: i["answer"] for i in self.key["items"]}
        steps_of = zm._steps(self.key, self.held, self.answers)
        rows = []
        for n, (number, name) in enumerate(ident.items(), 1):
            if (steps_of[number] == 0) != (part == 1) or steps_of[number] > steps:
                continue
            answer = next(a for a in self.answers["answers"] if a["id"] == name)
            judged = answer["set"] in ("main", "reserve")
            more = said.get(name, {})
            more = {"urteil": more} if isinstance(more, str) else more
            row = {
                "nummer": n, "id": number, "frage": "passt" if judged else None, "pflichtaussagen": None,
                "aussagen": [{"beleg": "belegt", "bezug": "ja", "kommentar": False} for _ in answer["claims"]],
                "urteil": "ja" if judged else None, "bemerkung": "", "erst": IN_TIME, "zuletzt": IN_TIME, **more,
            }  # fmt: skip
            if row["urteil"] in ("teilweise", "nein") and "bemerkung" not in more:
                row["bemerkung"] = "Grund"
            rows.append(row)
        count = Counter(r["urteil"] for r in rows)
        out = {
            "schema": "more-answers-ratings/1", "bogen": "abc", "teil": part, "erstellt": f"2027-01-0{part}",
            "teil1": first["erstellt"] if first else None, "teil2": part == 2 or steps > 0, "stufe": steps,
            "antworten": rows,
        }  # fmt: skip
        done = [r for r in rows if not zm.open_points(r, self.key, self.held, self.answers)]
        out["kontrolle"] = {
            "nummern": len(rows), "fertig": len(done), **{v: count[v] for v in zm.VERDICTS},
            "gestrichen": sum(r["frage"] == zm.STRUCK for r in rows),
            "aussagen": sum(len(r["aussagen"]) for r in rows),
            "zeichen": sum(len(r["bemerkung"]) for r in rows),
        }  # fmt: skip
        return {**out, **changed}

    def rated(self, first: dict, second: dict | None = None) -> list[zm.Rated]:
        """What the judges read."""
        return zm.rated(first, second, self.key, self.held, self.answers)

    def problems(self, export: dict, part: int) -> list[str]:
        """What does not fit."""
        return zm.problems_of(export, part, self.key, self.held, self.answers)


def _sheet() -> Sheet:
    return Sheet([
        _case("a", "set-a", "2.1", 2), _case("b", "set-a", "2.2", 2, "claude"), _case("c", "set-b", "2.3"),
        _case("u", "not-answered", "2.4", 1),
    ])  # fmt: skip


STRUCK = {"frage": zm.STRUCK, "aussagen": [], "urteil": None}


def test_a_complete_export_fits_and_an_open_number_is_named() -> None:
    sheet = _sheet()
    assert sheet.problems(sheet.export(1, {"main-a": "nein"}), 1) == []
    open_one = sheet.export(1, {"main-b": {"aussagen": [{"beleg": "belegt", "bezug": None}]}})
    assert sheet.problems(open_one, 1) == ["number 2 is not complete"]
    no_reason = sheet.export(1, {"main-c": {"urteil": "teilweise", "bemerkung": ""}})
    assert sheet.problems(no_reason, 1) == ["number 3 is not complete"]
    assert sheet.problems(sheet.export(1, {"main-a": STRUCK}), 1) == []


@pytest.mark.parametrize(
    ("changed", "says"),
    [
        ({"bogen": "xyz"}, "not an export of this sheet"),
        ({"teil": 2}, "this is part 2"),
        ({"antworten": []}, "the numbers are not those"),
        ({"kontrolle": {}}, "its own count"),
    ],
)
def test_an_export_that_was_cut_or_mixed_up_does_not_fit(changed: dict, says: str) -> None:
    sheet = _sheet()
    assert says in sheet.problems(sheet.export(1, {}, **changed), 1)[0]


def test_only_finished_steps_count_and_a_struck_question_counts_nowhere() -> None:
    sheet = _sheet()
    first = sheet.export(1, {"main-c": STRUCK}, steps=2)
    whole = sheet.export(2, {}, first=first, steps=2)
    assert [r.number for r in sheet.rated(first, whole)] == ["n001", "n002", "n004", "n007", "n008", "n009"]
    late = sheet.export(2, {"reserve-b": {"zuletzt": LATE}}, first=first, steps=2)
    assert [r.step for r in sheet.rated(first, late)] == [0, 0, 0, 1]  # one late number: no step 2
    unfinished = sheet.export(2, {"reserve-b": {"urteil": None}}, first=first, steps=2)
    assert [r.step for r in sheet.rated(first, unfinished)] == [0, 0, 0, 1]
    struck = sheet.export(1, {"main-u": STRUCK}, steps=2)
    second = sheet.export(2, {}, first=struck, steps=2)
    second["antworten"] = [r for r in second["antworten"] if r["id"] != "n007"]  # it does not come back
    assert [r.number for r in sheet.rated(struck, second)] == ["n001", "n002", "n003", "n008", "n009"]


def test_a_rewritten_statement_goes_to_the_judges_in_his_words() -> None:
    sheet = _sheet()
    export = sheet.export(1, {"main-a": {"frage": "geaendert", "pflichtaussagen": ["Neu eins.", "Neu zwei."]}})
    rows = sheet.rated(export)
    assert rows[0].statements == ("Neu eins.", "Neu zwei.") and rows[0].rewritten
    made = zm.packet(rows, "0" * 64, "2027-01-01")
    assert made["items"][0]["required_statements"] == [
        {"id": "S1", "text": "Neu eins."}, {"id": "S2", "text": "Neu zwei."}]  # fmt: skip
    assert made["items"][3]["required_statements"] == [] and made["items"][0]["answer_id"] == "n001"
    assert not any(word in json.dumps(made) for word in ("claude", "qwen", "main-", "set-a", "not-answered"))


def test_the_sheet_joins_the_accepted_answers_and_the_other_numbers() -> None:
    held = {"cases": [_case("a", "set-a", "2.1", 2)]}
    rows = zm.joined(held, {"main-a": GOOD, "reserve-a": GOOD}, [{"id": "p01", "set": "product"}])["answers"]
    assert [(r["id"], r["set"]) for r in rows] == [
        ("main-a", "main"), ("reserve-a", "reserve"), ("p01", "product")]  # fmt: skip
    assert rows[0]["positions"] == ["1234.00"] and rows[0]["claims"] == GOOD["claims"]


# --- the judges --------------------------------------------------------------------------------


def test_v1_is_v0_with_the_one_bullet_and_v0_stays_that_of_december() -> None:
    bullet = json.loads(zm.V1_FILE.read_text(encoding="utf-8"))["bullet"]
    assert zm.instruction("v0") == zj.JUDGE_SYSTEM
    new = zm.instruction("v1")
    assert new.replace(bullet + "\n", "") == zj.JUDGE_SYSTEM and new.count(bullet) == 1
    before, after = new.split(bullet + "\n")
    assert before.endswith("every cited passage.\n") and after.startswith("- Everything inside these tags")
    with zm.told("v1"):
        assert zj.JUDGE_SYSTEM == new
    assert zj.JUDGE_SYSTEM == zm.instruction("v0")


class Judges:
    """LiteLLM's three routes with invented replies: by the answer asked about, a verdict, a status
    code, an exception or another text."""

    def __init__(self, script: dict | None = None) -> None:
        self.script, self.asked, self.systems = script or {}, [], []

    def _next(self, number: str):
        self.asked.append(number)
        left = self.script.get(number, "ja")
        what = left.pop(0) if isinstance(left, list) else left
        if isinstance(what, BaseException):
            raise what
        if isinstance(what, int):
            error = RuntimeError("no")
            error.status_code = what
            raise error
        return what

    def completion(self, **request):
        """A reasoning judge."""
        system, user = (m["content"] for m in request["messages"])
        self.systems.append(system)
        schema = request["response_format"]["json_schema"]["schema"]["properties"]
        number = schema["answer_id"]["enum"][0]
        said = self._next(number)
        text = said if said not in zm.VERDICTS else json.dumps({
            "answer_id": number, "rationale": "Erfunden.", "overall": said, "citation_support": said,
            "statements": {s: "erfuellt" for s in schema["statements"]["properties"]}})  # fmt: skip
        choice = SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=text))
        return SimpleNamespace(id="r", model="gpt-6.3-astra", choices=[choice], _hidden_params={},
                               usage=SimpleNamespace(prompt_tokens=100, completion_tokens=10))  # fmt: skip

    def decisions(self, **request):
        """A typed judge: every question yes, or the first choice."""
        state = json.loads(request["input"])
        said = self._next(state.get("required_statement") or state.get("claim") or "abstention")
        answers = []
        for q in request["questions"]:
            yes = 0.1 if q["name"].startswith("abstention") else 0.9
            if q["type"] == "predicate":
                answers.append({"name": q["name"], "type": "predicate", "probability": yes if said == "ja" else 0.1})
            else:
                values = [c["value"] for c in q["choices"]]
                top = "2026-07-01" if "2026-07-01" in values else values[0]
                answers.append({"name": q["name"], "type": "choice", "probabilities": [
                    {"value": v, "probability": 1.0 if v == top else 0.0} for v in values]})  # fmt: skip
        return SimpleNamespace(model="gpt-6-luna", answers=answers, usage={"input_tokens": 50},
                               _hidden_params={"response_cost": 0.00001})  # fmt: skip


def _bench(folder: Path, judges: Judges, name: str = "astra-6.3", told: str = "v0") -> zm.Bench:
    return zm.Bench(name, told, judges, zm.rj.zrun.LITELLM.partition("==")[2],
                    say=lambda *a, **k: None, root=folder)  # fmt: skip


def _packet_file(folder: Path, sheet: Sheet | None = None) -> Path:
    sheet = sheet or _sheet()
    path = folder / "packet.json"
    path.write_bytes(zm.rj.zp.render(zm.packet(sheet.rated(sheet.export(1, {})), "0" * 64, "2027-01-01")))
    return path


@pytest.mark.parametrize("told", ["v0", "v1"])
def test_the_request_has_the_digest_z5_judge_books(tmp_path: Path, told: str) -> None:
    path, judges = _packet_file(tmp_path), Judges()
    bench = _bench(tmp_path, judges, told=told)
    bench.run(path, 1, "head")
    assert set(judges.systems) == {zm.instruction(told)}
    booked = [e["request_sha256"] for e in zm.zb.read(bench.books.path) if e["event"] == "reserve"]
    items = json.loads(path.read_text(encoding="utf-8"))["items"]
    wanted = [zm.rj._digest(zm.instruction(told), zj.judge_content(i), zj.judge_schema(i)) for i in items]
    assert booked == wanted and len(booked) == 4


def test_a_pass_is_made_once_and_after_the_earlier_ones(tmp_path: Path) -> None:
    path, judges = _packet_file(tmp_path), Judges()
    bench = _bench(tmp_path, judges)
    with pytest.raises(zm.Refused, match="pass 1 is not complete"):
        bench.run(path, 2, "head")
    bench.run(path, 1, "head")
    with pytest.raises(zm.Refused, match="no pass is run twice"):
        bench.run(path, 1, "head")
    assert judges.asked == ["n001", "n002", "n003", "n004"]
    bench.run(path, 2, "head")
    assert len(judges.asked) == 8


def _many(n: int = 41) -> Sheet:
    return Sheet([_case(f"q{i:02d}", "set-a", f"2.{i % 7}") for i in range(n)])


def test_a_technical_failure_is_repeated_once_and_an_unusable_reply_never(tmp_path: Path) -> None:
    judges = Judges({"n002": [529, "nein"], "n003": "kein JSON"})
    path = _packet_file(tmp_path, _many())
    bench = _bench(tmp_path, judges)
    bench.run(path, 1, "head")
    assert judges.asked.count("n002") == 2 and judges.asked[-1] == "n002"
    assert judges.asked.count("n003") == 1
    rows = {r["answer_id"]: r for r in zm.rj._rows(bench.folder, "pass-1")}
    assert rows["n002"]["judgement"]["overall"] == "nein" and rows["n003"]["judgement"] is None


def test_more_than_five_percent_stop_a_pass_and_it_is_made_again_once(tmp_path: Path) -> None:
    judges = Judges({n: ["kein JSON", "ja"] for n in ("n001", "n002", "n003")})
    path = _packet_file(tmp_path, _many())
    bench = _bench(tmp_path, judges)
    with pytest.raises(zm.Refused, match="3 of 41 calls of pass 1 ended without a judgement"):
        bench.run(path, 1, "head")
    assert judges.asked == ["n001", "n002", "n003"]
    with pytest.raises(zm.Refused, match="pass 1 is not complete"):
        bench.run(path, 2, "head")
    bench.note(1, "discarded", "the parser lost a valid reply", 41)
    with pytest.raises(zm.Refused, match="this pass is not stopped"):
        bench.note(1, "went on", "nothing wrong", 41)
    bench.run(path, 1, "head")
    assert len(judges.asked) == 3 + 41
    with pytest.raises(zm.Refused, match="this pass is not stopped"):  # a good pass is never thrown away
        bench.note(1, "discarded", "again", 41)


def test_a_pass_stopped_by_its_last_call_holds_up_the_next_one_and_the_count(tmp_path: Path) -> None:
    judges = Judges({n: ["kein JSON"] * 3 for n in ("n039", "n040", "n041")})
    sheet = _many()
    path = _packet_file(tmp_path, sheet)
    bench = _bench(tmp_path, judges)
    for number in (1, 2):
        with pytest.raises(zm.Refused, match="3 of 41 calls of pass 1 ended without"):
            bench.run(path, number, "head") if number == 2 else bench.run(path, 1, "head")
    rows = sheet.rated(sheet.export(1, {}))
    only = {("astra-6.3", "v0"): 1}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(zm, "PASSES", only)
        with pytest.raises(zm.Refused, match="is stopped: find the cause"):
            zm.judged_passes(rows, path, tmp_path)
        bench.note(1, "discarded", "the time-out was too short", 41)
        with pytest.raises(zm.Refused, match="3 of 41"):  # as bad again
            bench.run(path, 1, "head")
        with pytest.raises(zm.Refused, match="once at most"):
            bench.note(1, "discarded", "again", 41)
        bench.note(1, "went on", "the model declines these three", 41)
        judged, calls = zm.judged_passes(rows, path, tmp_path)
    (entry,) = calls["astra-6.3 v0"]
    assert entry["discarded"]["cause"] == "the time-out was too short" and entry["went on"]
    assert entry["discarded"]["figures"]["kappa_main"]["no_judgement"] == 3  # its figures stand there too
    assert entry["discarded"]["answers_reached"] == 41 and entry["discarded"]["reasons"] == {"invalid": 3}
    assert sum(v["overall"] is None for v in judged["astra-6.3", "v0"][0].values()) == 3


def test_a_second_process_with_the_same_judge_is_refused_and_another_judge_is_not(tmp_path: Path) -> None:
    path, judges = _packet_file(tmp_path), Judges()
    first = _bench(tmp_path, judges)
    with first.alone():
        with pytest.raises(zm.Refused, match="another process is at work with judge-astra-6.3-v0"):
            with _bench(tmp_path, judges).alone():
                pass
        with _bench(tmp_path, judges, told="v1").alone(), _bench(tmp_path, judges, "luna").alone() as _:
            _bench(tmp_path, judges, told="v1").run(path, 1, "head")
    with _bench(tmp_path, judges).alone():  # free again
        first.run(path, 1, "head")
    assert {r["outcome"] for r in zm.rj._rows(first.folder, "pass-1")} == {"judged"}


def test_three_technical_failures_in_a_row_stop_the_run(tmp_path: Path) -> None:
    judges = Judges({n: [429, "ja"] for n in ("n001", "n002", "n003")})
    bench, path = _bench(tmp_path, judges), _packet_file(tmp_path, _many())
    with pytest.raises(zm.Refused, match="3 technical failures in a row"):
        bench.run(path, 1, "head")
    bench.run(path, 1, "head")
    assert judges.asked[-3:] == ["n001", "n002", "n003"]


@pytest.mark.parametrize("name", ["astra-6.3", "luna"])
def test_a_pass_killed_after_a_reply_does_not_ask_again(tmp_path: Path, monkeypatch, name: str) -> None:
    path, judges = _packet_file(tmp_path), Judges()
    keep = zm.rj._keep

    def killed(folder, file, row):
        if file == "pass-1":
            raise KeyboardInterrupt
        keep(folder, file, row)

    monkeypatch.setattr(zm.rj, "_keep", killed)
    with pytest.raises(KeyboardInterrupt):
        _bench(tmp_path, judges, name).run(path, 1, "head")
    monkeypatch.setattr(zm.rj, "_keep", keep)
    assert len(judges.asked) == 1
    bench = _bench(tmp_path, judges, name)
    bench.run(path, 1, "head")
    rows = zm.rj._rows(bench.folder, "pass-1")
    assert len(judges.asked) == len(rows) == len(bench.units(path))
    assert {r["outcome"] for r in rows} == {"judged"}


def test_a_typed_judge_gets_its_verdict_from_code(tmp_path: Path) -> None:
    sheet = _sheet()
    path = _packet_file(tmp_path, sheet)
    judges = Judges({"Aussage 0.": [529, *["ja"] * 9]})
    bench = _bench(tmp_path, judges, "luna")
    bench.run(path, 1, "head")
    rows = zm.rj._rows(bench.folder, "pass-1")
    assert sum(r["outcome"] == "failed" for r in rows) == 1  # one request of many, repeated alone
    last = {r["answer_id"]: r for r in rows}
    items = json.loads(path.read_text(encoding="utf-8"))["items"]
    said = zm.rj.zrun._typed_verdicts(zm.rj.zrun._score(items, [j for r in last.values() for j in r["judgements"]]))
    assert said == {"n001": "ja", "n002": "ja", "n003": "ja", "n004": "nein"}  # n004 should abstain


def test_a_typed_pass_counts_only_with_every_planned_request(tmp_path: Path, monkeypatch) -> None:
    sheet = _sheet()
    path, rows = _packet_file(tmp_path, sheet), sheet.rated(sheet.export(1, {}))
    bench = _bench(tmp_path, Judges(), "luna")
    bench.run(path, 1, "head")
    monkeypatch.setattr(zm, "PASSES", {("luna", "v0"): 1})
    file = bench.folder / "pass-1.jsonl"
    whole = file.read_text(encoding="utf-8")
    zm.judged_passes(rows, path, tmp_path)
    file.write_text("".join(whole.splitlines(keepends=True)[:-1]), encoding="utf-8")  # one request of the last answer
    with pytest.raises(zm.Refused, match="each planned call once"):
        zm.judged_passes(rows, path, tmp_path)
    file.write_text(whole + whole.splitlines(keepends=True)[0], encoding="utf-8")  # a good reply asked again
    with pytest.raises(zm.Refused, match="each planned call once"):
        zm.judged_passes(rows, path, tmp_path)


def _typed_rows(item: dict, **verdicts: str) -> list[dict]:
    """Invented rows of a typed judge for one answer: a verdict per metric, `ja` where none is named."""
    out = []
    for ask in zm.rj.zt.asks(item, ["2026-07-01"]):
        verdict = verdicts.get(ask.metric, "nein" if ask.metric == "abstention" else "ja")
        out.append({"key": ask.key, "answer_id": ask.answer_id, "verdict": verdict, "probability": None,
                    "choice": "2026-07-01" if ask.metric == "edition" else None})  # fmt: skip
    return out


def test_a_missing_judgement_that_decides_is_no_judgement_and_an_unsure_one_stays_pruefen() -> None:
    sheet = _sheet()
    items = zm.packet(sheet.rated(sheet.export(1, {})), "0" * 64, "2027-01-01")["items"]
    with_statement, without = items[0], items[3]
    none = zm.rj.zt.NONE

    def said(item: dict, **verdicts: str) -> str | None:
        return zm.typed_verdicts([item], _typed_rows(item, **verdicts))[item["answer_id"]]

    assert said(without) == "nein" and said(without, abstention="ja") == "ja"
    assert said(without, abstention=none) is None  # the reviewer's case: it decides, and it is missing
    assert said(without, abstention="pruefen") == "pruefen"
    assert said(without, edition=none) == "nein"  # missing, and it decides nothing here
    assert said(with_statement) == "ja" and said(with_statement, statement=none) is None
    assert said(with_statement, statement="pruefen", recall=none) == "pruefen"


# --- what a pass refuses -----------------------------------------------------------------------


@pytest.fixture
def frozen(tmp_path: Path, monkeypatch):
    """A repository of its own with a frozen rule, its remote, and an invented sheet beside it."""

    repo, remote, sheet = tmp_path / "repo", tmp_path / "remote.git", _sheet()
    folder = repo / "docs/evidence/2031-01-01-judge-more-answers"
    folder.mkdir(parents=True)
    files = repo / ".scratch/64"
    (files / "run").mkdir(parents=True)

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=x", "-c", "user.email=x@example.org",
                               *args], check=True, capture_output=True, text=True).stdout  # fmt: skip

    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    git("init", "-q")
    (repo / ".gitignore").write_text(".scratch/\n")
    for name, body in (("cases.json", sheet.held), ("answers.json", sheet.answers), ("bogen.key.json", sheet.key),
                       ("run/requests.json", {}), ("bogen.html", "")):  # fmt: skip
        (files / name).write_text(json.dumps(body))
    for module in (zm, zm.rj):
        monkeypatch.setattr(module, "REPO", repo)
    monkeypatch.setattr(zm, "FILES", files)
    monkeypatch.setattr(zm, "RUN", files / "run")
    monkeypatch.setattr(zm.rj, "GITHUB", str(remote))
    rule = folder / "rule.md"
    rule.write_text("".join(f"| {k} | `{v}` |\n" for k, v in zm.digests_of().items()))
    judges = Judges()
    monkeypatch.setattr(zm, "_bench", lambda name, told, root=None: _bench(root or files / "run", judges, name, told))

    def land(*paths: Path, push: bool = True) -> None:
        git("add", "-A")
        git("commit", "-qm", "x", "--allow-empty")
        if push:
            git("push", "-q", str(remote), "HEAD:refs/heads/x")

    def judge(*args: str) -> int:
        return zm.main(["judge", *(args or ("--judge", "astra-6.3", "--instruction", "v0", "--pass", "1"))])

    land()
    return SimpleNamespace(sheet=sheet, folder=folder, files=files, rule=rule, judges=judges, land=land, judge=judge)


def _deliver(world, part: int, export: dict) -> None:
    (world.folder / f"ratings-{part}.json").write_text(json.dumps(export))


def _says(world, capsys, text: str, *args: str) -> None:
    asked = len(world.judges.asked)
    assert world.judge(*args) == 2
    assert text in capsys.readouterr().out
    assert len(world.judges.asked) == asked


def test_no_judge_is_called_before_the_last_export_is_on_github(frozen, capsys) -> None:
    _says(frozen, capsys, "export is not committed")
    first = frozen.sheet.export(1, {}, steps=1)
    _deliver(frozen, 1, first)
    frozen.land()
    _says(frozen, capsys, "part 2 is open")
    _deliver(frozen, 2, frozen.sheet.export(2, {}, first=first, steps=2))
    _says(frozen, capsys, "the tree is dirty")
    frozen.land(push=False)
    _says(frozen, capsys, "not on GitHub")
    frozen.land()
    assert frozen.judge() == 0 and len(frozen.judges.asked) == 7
    assert set(json.loads((frozen.files / "run/begun.json").read_text())["sha256"]) == {
        "rule.md", "ratings-1.json", "ratings-2.json"}  # fmt: skip
    _says(frozen, capsys, "no pass is run twice")


def test_a_copy_he_makes_in_between_is_not_his_last_export(frozen, capsys, monkeypatch) -> None:
    first = frozen.sheet.export(1, {}, steps=1)
    _deliver(frozen, 1, first)
    _deliver(frozen, 2, frozen.sheet.export(2, {"reserve-u": {"urteil": None}}, first=first, steps=1))
    frozen.land()
    _says(frozen, capsys, "this is not his last export")
    _deliver(frozen, 2, frozen.sheet.export(2, {}, first=first, steps=1))  # finished, and step 2 is still to open
    frozen.land()
    _says(frozen, capsys, "this is not his last export")
    monkeypatch.setattr(zm, "PART2_ENDS", dt.datetime(2020, 1, 1, tzinfo=dt.UTC))  # its time is over
    assert frozen.judge() == 0
    assert len(frozen.judges.asked) == 4  # the late numbers of the reserve count nowhere


def test_his_ratings_cannot_change_once_a_judge_was_called(frozen, capsys) -> None:
    _deliver(frozen, 1, frozen.sheet.export(1, {}))
    frozen.land()
    assert frozen.judge() == 0
    _deliver(frozen, 1, frozen.sheet.export(1, {"main-a": "nein"}))
    frozen.land()
    _says(frozen, capsys, "not those the first judge call was made under", "--judge", "astra-6.3",
          "--instruction", "v0", "--pass", "2")  # fmt: skip
    assert zm.main(["count", "--out", str(frozen.files / "out")]) == 2
    assert "not those the first judge call" in capsys.readouterr().out


def test_the_judge_probe_takes_invented_answers_only(frozen, capsys) -> None:
    _deliver(frozen, 1, frozen.sheet.export(1, {}))
    frozen.land()
    assert frozen.judge() == 0
    for packet, kind in ((frozen.files / "run/packet.json", "more-answers"), (frozen.files / "x.json", "invented")):
        made = json.loads((frozen.files / "run/packet.json").read_text()) | {"set_id": kind}
        if kind == "invented":
            for item in made["items"]:
                item["question"] = "Eine neue Frage?"  # the answers are still those of the measurement
            packet.write_text(json.dumps(made))
        assert zm.main(["probe", "--judge", "astra-6.3", "--packet", str(packet)]) == 2
        assert "invented answers only" in capsys.readouterr().out


def test_a_refused_pass_binds_nothing_and_a_noted_cause_ends_well(frozen, capsys) -> None:
    _deliver(frozen, 1, frozen.sheet.export(1, {}))
    frozen.land()
    _says(frozen, capsys, "pass 1 is not complete", "--judge", "astra-6.3", "--instruction", "v0", "--pass", "2")
    assert not (frozen.files / "run/begun.json").exists()
    _deliver(frozen, 1, frozen.sheet.export(1, {"main-a": "nein"}))  # no judge was called: he may still correct
    frozen.land()
    frozen.judges.script["n004"] = "kein JSON"  # the last call: 1 of 4 is more than 5 %
    assert frozen.judge() == 2
    assert "find the cause" in capsys.readouterr().out
    first = ("--judge", "astra-6.3", "--instruction", "v0", "--pass", "1")
    assert frozen.judge(*first, "--cause", "the model declines it") == 0
    assert len(frozen.judges.asked) == 4
    assert frozen.judge("--judge", "astra-6.3", "--instruction", "v0", "--pass", "2") == 2  # stopped by its own
    assert len(frozen.judges.asked) == 8


def test_a_changed_rule_or_file_stops_every_pass(frozen, capsys) -> None:
    _deliver(frozen, 1, frozen.sheet.export(1, {}))
    frozen.land()
    text = frozen.rule.read_text()
    frozen.rule.write_text(text + "One word more.\n")
    frozen.land()
    _says(frozen, capsys, "not the one that was frozen")
    frozen.rule.write_text(text)
    (frozen.files / "cases.json").write_text("{}")
    frozen.land()
    _says(frozen, capsys, "does not list «cases.json»")


def test_a_later_version_of_the_command_needs_a_dated_repair_file(frozen, capsys, monkeypatch) -> None:
    _deliver(frozen, 1, frozen.sheet.export(1, {}))
    frozen.land()
    now = zm.digests_of
    monkeypatch.setattr(zm, "digests_of", lambda: {**now(), "z5_more.py": "f" * 64})
    _says(frozen, capsys, "does not list «z5_more.py»")
    (frozen.folder / "repair-2031-01-02.md").write_text(f"| z5_more.py | `{'f' * 64}` |\n| cases.json | `x` |\n")
    frozen.land()
    assert frozen.judge() == 0


@pytest.mark.parametrize(
    ("args", "says"),
    [
        (("--judge", "luna", "--instruction", "v1", "--pass", "1"), "not asked with v1"),
        (("--judge", "jev", "--instruction", "v0", "--pass", "2"), "makes 1 passes"),
        (("--judge", "luna", "--instruction", "v0", "--pass", "0"), "makes 1 passes"),
        (("--judge", "astra-6.3", "--instruction", "v0", "--pass", "4"), "makes 3 passes"),
        (("--judge", "astra-6.3", "--instruction", "v1", "--pass", "2"), "pass 1 is not complete"),
    ],
)
def test_only_the_passes_of_the_rule_are_made(frozen, capsys, args, says) -> None:
    _deliver(frozen, 1, frozen.sheet.export(1, {}))
    frozen.land()
    _says(frozen, capsys, says, *args)


def test_an_export_of_another_sheet_stops_every_pass(frozen, capsys) -> None:
    _deliver(frozen, 1, frozen.sheet.export(1, {}, bogen="xyz"))
    frozen.land()
    _says(frozen, capsys, "does not fit its sheet")


def test_the_command_asks_nothing_while_the_judge_is_at_work(frozen, capsys) -> None:
    _deliver(frozen, 1, frozen.sheet.export(1, {}))
    frozen.land()
    running = zm._bench("astra-6.3", "v0")
    with running.alone():
        _says(frozen, capsys, "another process is at work")
        packet = frozen.files / "run/packet.json"
        before = packet.stat()
        _says(frozen, capsys, "another process is at work")
        assert packet.stat().st_ino == before.st_ino and packet.stat().st_mtime_ns == before.st_mtime_ns  # untouched
        invented = json.loads((frozen.files / "run/packet.json").read_text()) | {"set_id": "invented"}
        for item in invented["items"]:
            item["question"], item["answer"]["claims"], item["cited_sources"] = "Neu?", [], []
        (frozen.files / "x.json").write_text(json.dumps(invented))
        probe = ("probe", "--judge", "astra-6.3", "--packet", str(frozen.files / "x.json"))
        with zm._bench("astra-6.3", "v0", frozen.files / "run/judge-probe").alone():
            assert zm.main(list(probe)) == 2
            assert "another process is at work" in capsys.readouterr().out
    assert frozen.judge() == 0


def test_a_full_book_stops_every_pass(frozen, capsys, monkeypatch) -> None:
    _deliver(frozen, 1, frozen.sheet.export(1, {}))
    frozen.land()
    monkeypatch.setattr(zm, "spent", lambda: zm.ALL_BOOKS_USD)
    _says(frozen, capsys, "no further call")


# --- the count ---------------------------------------------------------------------------------


def _rows(verdicts: str, *, group: str = "set-a", kind: str = "main") -> list[zm.Rated]:
    """Invented rated answers, one letter each: j, t, n; every second one in the same section."""
    words = {"j": "ja", "t": "teilweise", "n": "nein"}
    return [zm.Rated(
        number=f"{kind[0]}{i:03d}", set=kind, step=int(kind == "reserve"), rewritten=False,
        case=_case(f"{kind}{i}", group, f"2.{i // 2}"), generator="claude" if i % 2 else "local",
        answer={}, statements=() if group == "not-answered" else ("x",), verdict=words[v], unsupported=v == "n",
    ) for i, v in enumerate(verdicts)]  # fmt: skip


def _given(rows, letters: str) -> dict:
    words = {"j": "ja", "t": "teilweise", "n": "nein", "p": "pruefen", "-": None}
    return {r.number: words[v] for r, v in zip(rows, letters, strict=True)}


def test_known_verdicts_give_the_known_kappa_and_table() -> None:
    rows = _rows("jjjjttnn")
    given = _given(rows, "jjjtttjn")
    out = zm.figures(rows, given, given)
    # same 6 of 8; by chance (4*4 + 2*3 + 2*1) / 64 = 0.375; kappa (0.75 - 0.375) / 0.625 = 0.6
    assert out["kappa_main"]["kappa"] == 0.6 and out["kappa_main"]["same"] == 6
    assert out["kappa_main"]["table"] == [[3, 1, 0, 0, 0], [0, 2, 0, 0, 0], [1, 0, 1, 0, 0]]
    human, judge = [r.verdict for r in rows], [given[r.number] for r in rows]
    assert out["kappa_main"]["kappa"] == pytest.approx(zm.rj.za.cohen_kappa(judge, human))
    assert out["false_acceptance"]["accepted"] == {
        "count": 1, "of": 2, "share": 0.5, "answers": zm.ON_ALL, "interval": [0.012579, 0.987421]}  # fmt: skip
    assert out["unsupported_claim"]["overall_ja"]["count"] == 1


def test_a_missing_judgement_disagrees_accepts_and_is_no_ja() -> None:
    rows = _rows("jnnn")
    out = zm.figures(rows, _given(rows, "--np"), None)
    assert out["kappa_main"]["same"] == 1 and out["kappa_main"]["no_judgement"] == 2
    reject = out["false_acceptance"]
    assert reject["accepted"]["count"] == 1 and reject["as_ja"]["count"] == 0
    assert reject["no_judgement"] == 1 and reject["pruefen"] == 1
    assert "citation_support_ja" not in out["unsupported_claim"]


def test_the_reserve_counts_for_false_acceptance_and_not_for_the_main_kappa() -> None:
    rows = [*_rows("jjnn"), *_rows("nn", kind="reserve")]
    out = zm.figures(rows, _given(rows, "jjnnjj"), None)
    assert out["kappa_main"]["kappa"] == 1 and out["kappa_main"]["of"] == 4
    assert out["kappa_all"]["of"] == 6 and out["kappa_all"]["same"] == 4
    assert out["false_acceptance"]["accepted"]["count"] == 2 and out["false_acceptance"]["accepted"]["of"] == 4
    assert out["false_acceptance_part_1"]["accepted"]["count"] == 0


def test_december_read_every_information_on_such_a_question_as_nein() -> None:
    rows = [*_rows("jtn", group="not-answered"), *_rows("tj", kind="reserve")]
    assert [r.strict for r in rows] == ["ja", "nein", "nein", "teilweise", "ja"]


@pytest.mark.parametrize(
    ("k", "n", "low", "high"),
    [(5, 5, 0.478, 1.0), (0, 20, 0.0, 0.168), (1, 30, 0.001, 0.172), (0, 16, 0.0, 0.206), (0, 17, 0.0, 0.195)],
)
def test_the_interval_of_a_share_is_that_of_clopper_and_pearson(k, n, low, high) -> None:
    assert zm.shares(k, n) == pytest.approx([low, high], abs=5e-4)
    assert zm.shares(0, 0) is None


def test_the_interval_of_kappa_takes_whole_sections_and_is_the_same_every_time() -> None:
    pairs = [(f"s{i % 9}", v, v if i % 5 else "ja") for i, v in enumerate(["ja", "teilweise", "nein"] * 15)]
    first, without = zm.kappa_interval(pairs)
    assert zm.kappa_interval(pairs) == (first, without) and without < 10
    assert first[0] < zm._kappa(_cells(pairs)) < first[1]
    whole = [("one", a, j) for _, a, j in pairs]  # one section: every sample is the same
    assert zm.kappa_interval(whole)[0] == [zm._kappa(_cells(pairs))] * 2
    assert zm.kappa_interval([("s", "ja", "ja")] * 3) == (None, 10_000)


def _cells(pairs) -> list[int]:
    count = Counter((a, j) for _, a, j in pairs)
    return [count[a, j] for a in zm.VERDICTS for j in zm.COLUMNS]


@pytest.mark.parametrize(
    ("intervals", "at_least", "says"),
    [
        ([[0.6, 0.9]] * 3, True, zm.MET),
        ([[0.6, 0.9], [0.59, 0.9], [0.7, 0.9]], True, zm.OPEN),
        ([[0.1, 0.59]] * 3, True, zm.MISSED),
        ([[0.1, 0.6]] * 3, True, zm.OPEN),
        ([[0.0, 0.2]] * 3, False, zm.MET),
        ([[0.21, 0.6]] * 3, False, zm.MISSED),
        ([[0.2, 0.6]] * 3, False, zm.OPEN),
        ([[0.0, 0.1], None, [0.0, 0.1]], False, zm.OPEN),
    ],
)
def test_the_three_outcome_words(intervals, at_least, says) -> None:
    assert zm.word(intervals, 0.6 if at_least else 0.2, at_least=at_least) == says


def test_the_sign_test_is_exact_and_two_sided() -> None:
    assert zm.sign_test(6, 0) == 0.03125 and zm.sign_test(5, 0) == 0.0625
    assert zm.sign_test(0, 0) == 1.0 and zm.sign_test(3, 3) == 1.0


def _against(new: list[str], old: str = "jjjjjjtj") -> bool:
    rows = _rows("nnnnnn" + "jj")
    more = _rows("j" * 18, kind="reserve")
    rows = [*rows, *more]
    olds = [_given(rows, old + "j" * 18)] * 3
    return zm.v0_against_v1(rows, olds, [_given(rows, n.ljust(26, "j")) for n in new])["v1_is_better_on_this_set"]


def test_the_added_rule_helps_only_when_every_condition_holds() -> None:
    assert _against(["nnnnnn"] * 3)
    assert not _against(["nnnnnj"] * 3)  # 5 against 0: p is 0.0625
    assert not _against(["nnnnnn", "nnnnnn", "jjjjjj"])  # no direction in pass 3
    assert not _against(["nnnnnn--"] * 3, old="nnnnnnjj")  # V0 rejected them too
    assert _against(["nnnnnnnn"] * 3) and not _against(["nnnnnnnnn"] * 3)  # 2 and 3 of 20 `ja` rejected
    assert not _against(["------"] * 3)  # a missing judgement accepted the answer


def test_count_writes_the_same_bytes_twice(frozen, monkeypatch, tmp_path: Path) -> None:
    first = frozen.sheet.export(1, {"main-a": "nein", "main-u": "teilweise"}, steps=2)
    _deliver(frozen, 1, first)
    _deliver(frozen, 2, frozen.sheet.export(
        2, {"reserve-u": "nein", "reserve-a": {"urteil": None}}, first=first, steps=2))  # fmt: skip
    monkeypatch.setattr(zm, "PART2_ENDS", dt.datetime(2027, 1, 2, 21, tzinfo=dt.UTC))
    monkeypatch.setattr(zm, "is_last", lambda *a, **k: True)
    frozen.land()
    monkeypatch.setattr(zm, "PASSES", {("astra-6.3", "v0"): 3, ("astra-6.3", "v1"): 3, ("luna", "v0"): 1})
    monkeypatch.setattr(zm, "written_counts", lambda held: {})
    for (name, told), many in zm.PASSES.items():
        for n in range(1, many + 1):
            assert frozen.judge("--judge", name, "--instruction", told, "--pass", str(n)) == 0
    assert zm.main(["count", "--out", str(tmp_path / "one")]) == 0
    assert zm.main(["count", "--out", str(tmp_path / "two")]) == 0
    body = (tmp_path / "one/results.json").read_bytes()
    assert body == (tmp_path / "two/results.json").read_bytes()
    out = json.loads(body)
    assert out["author"][zm.ON_MAIN] == {"ja": 2, "teilweise": 1, "nein": 1, "of": 4}
    assert out["author"]["december_reading"][zm.ON_ALL] == {"ja": 2, "teilweise": 0, "nein": 3, "of": 5}
    assert out["judges"]["astra-6.3 v0"]["outcome"] == {
        "kappa": zm.MISSED, "false_acceptance": zm.OPEN}  # fmt: skip  (always `ja`: kappa is 0)
    assert "december_reading" not in out["judges"]["astra-6.3 v1"]["passes"][0]
    assert out["judges"]["luna v0"]["passes"][0]["december_reading"]["false_acceptance"]["accepted"]["of"] == 3
    assert out["nein"] == {"count": 2, "wanted": 20, "clearly_met_can_be_reached": False}
    assert out["sheet"]["steps_counted"] == [1] and out["v0_against_v1"]["passes"][0]["of"] == 2
    assert [len(p) for p in out["calls"].values()] == [3, 3, 1]


def test_count_is_refused_while_a_pass_is_missing(frozen, capsys, tmp_path: Path) -> None:
    _deliver(frozen, 1, frozen.sheet.export(1, {}))
    frozen.land()
    assert frozen.judge() == 0
    assert zm.main(["count", "--out", str(tmp_path / "out")]) == 2
    assert "pass-2 of judge-astra-6.3-v0 is not complete" in capsys.readouterr().out


def test_the_end_of_part_2_is_that_of_the_rule() -> None:
    assert zm.PART2_ENDS.astimezone(dt.UTC).isoformat() == "2027-01-02T21:00:00+00:00"
