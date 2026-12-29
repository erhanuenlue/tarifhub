"""The 100 further answers (z5_more.py) on invented questions, answers and verdicts: no network, no
model, no data of the measurement."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import generation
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
    assert "tools" not in sent and provider.timeouts[1]["read"] == 900.0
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
    with pytest.raises(zm.Refused, match="1 of 3 fell out"):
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
    with pytest.raises(zm.Refused, match="2 of the first 20"):
        writer.run()
    assert len(provider.asked) == 20
    with pytest.raises(zm.Refused, match="2 of the first 20"):
        writer.run()
    writer.ledger.keep({"kind": "cause", "answer": "", "at_stop": 20, "text": "the model"})
    done = writer.run()  # 2 of 45 are no more than 5 %
    assert Counter(done.values()) == {zm.ANSWER: 43, zm.FORM: 1, zm.CUT: 1}


def test_more_than_five_percent_at_the_end_ask_for_the_cause(tmp_path: Path) -> None:
    provider = Provider({21: "kein JSON", 22: "kein JSON"})
    with pytest.raises(zm.Refused, match="2 of 22 fell out"):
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
    with pytest.raises(zm.Refused, match="5 of 8 fell out"):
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


def test_the_questions_and_the_reserve_are_161_answers() -> None:
    case = {"question": "?", "edition": EDITION, "reserve": None}
    rows = [{**case, "id": "a", "route": "claude", "reserve": {"route": "local", "step": 2}},
            {**case, "id": "b", "route": "local", "reserve": {"route": "claude", "step": 1}},
            {**case, "id": "c", "route": "local"}]  # fmt: skip
    assert [(w.question_id, w.generator) for w in zm.asked({"cases": rows})] == [
        ("main-a", "claude"), ("main-b", "local"), ("main-c", "local"),
        ("reserve-b", "claude"), ("reserve-a", "local")]  # fmt: skip
