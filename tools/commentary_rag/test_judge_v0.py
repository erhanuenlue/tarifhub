"""Offline tests of the replay of today's source check (#184): every statement stands in the answer
it came from, the batch is the product's, and the gate is read back from the log without a call."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claim_verifier as cv
import facts_runs
import generation
import judge_runs as jr
import judge_v0 as v0
import judge_v2 as jv

ANSWERS = v0.development()


class Judge:
    """A simulated judge: supports every statement, or what ``refuses`` names not."""

    timeout_s = 5.0

    def __init__(self, name: str, refuses=lambda text: False, fails: bool = False) -> None:
        self.name, self.model, self.threshold = name, f"simulated/{name}", 0.9
        self.seen, self._refuses, self._fails = [], refuses, fails

    def judge(self, items, texts) -> cv.JudgeRun:
        """The same probability for every group of a statement."""
        self.seen.append((list(items), dict(texts)))
        if self._fails:
            raise TimeoutError
        readings = {}
        for i in items:
            p = 0.1 if self._refuses(i.text) else 0.99
            spread = {"supports": p, "contradicts": 0.0, "says_nothing": 1 - p}
            readings[i.key] = [cv.Reading(g, spread, None) for g in i.groups]
        return cv.JudgeRun(self.name, self.model, readings, calls=1, cost_usd=0.01)


@pytest.fixture()
def bench(tmp_path, monkeypatch):
    """A run in a folder of its own with a named commit."""
    monkeypatch.setattr(jr, "RAW", tmp_path)
    monkeypatch.setattr(jr, "code_commit", lambda: "c0ffee")
    monkeypatch.setattr(jr, "check_freeze", lambda: "f" * 64)

    def run(answers, judges, **more):
        monkeypatch.setitem(v0.SETS, "s1", lambda: answers)
        options = {"passes": (1, 2, 3), "limit": 10.0, "simulated": True} | more
        return v0.run("s1", judges=judges, **options)

    return run


def test_every_statement_of_the_development_set_stands_in_its_own_answer():
    cases = {c.call.id: c.call for c in jr.load_set("s1").cases}
    judged = [(sid, a, n) for a in ANSWERS for sid, n in a.judged.items()]

    assert len(ANSWERS) == 33 + 36 + 6
    assert sorted(sid for sid, *_ in judged) == sorted(cases)
    for sid, answer, index in judged:
        claim, call = answer.answer["claims"][index], cases[sid]
        assert claim["text"] == call.text, sid
        assert claim["citations"] == [c.partition("#")[0] for c in call.citations]


def test_an_altered_statement_replaces_its_base_and_nothing_else():
    whole = {a.run_id: a for a in ANSWERS if a.id == a.run_id}
    for changed in (a for a in ANSWERS if a.id != a.run_id and a.run_id in whole):
        (index,) = changed.judged.values()
        for n, claim in enumerate(whole[changed.run_id].answer["claims"]):
            assert (changed.answer["claims"][n] == claim) is (n != index)


def test_the_judges_see_the_bundle_s_envelope_under_the_plain_id():
    held = jr.load_set("s1").envelopes
    cases = {c.call.id: c.call for c in jr.load_set("s1").cases}
    for answer in ANSWERS:
        for sid in answer.judged:
            for pid in cases[sid].citations:
                plain = pid.partition("#")[0]
                sent = generation._passage(answer.records[plain])
                assert sent == held[pid].replace(f'id="{pid}"', f'id="{plain}"')


def test_the_batch_is_the_product_s_with_the_judged_statements_always_in_it():
    held = 0
    for answer in ANSWERS:
        luna = Judge("luna")
        v0.judge(answer, [luna, Judge("astra")])
        ((items, texts),) = luna.seen
        withheld = answer.held()
        keys = {(i.where, i.index) for i in items}
        assert {("claims", n) for n in answer.judged.values()} <= keys
        assert not keys & (withheld - {("claims", n) for n in answer.judged.values()})
        assert set(texts) == {pid for i in items for g in i.groups for pid in g}
        held += bool(withheld)
    assert held  # the control: some answer holds a statement the code withheld


def test_the_gate_is_read_back_from_the_log(bench):
    answer = next(a for a in ANSWERS if a.judged.get("d001") is not None)
    text = answer.answer["claims"][answer.judged["d001"]]["text"]
    judges = [Judge("luna"), Judge("astra", refuses=lambda t: t == text)]

    bench([answer], judges)

    (first, *_) = entries = jr.entries("v0-s1")
    assert sorted(e["pass"] for e in entries) == [1, 2, 3]
    direct = answer.gate(judges).protocol["gate"]["statements"]
    assert v0.rows(answer, first["verdicts"]) == direct
    key = f"claims:{answer.judged['d001']}"
    assert not v0.confirmed(first["verdicts"][key])
    assert any(v0.confirmed(v) for v in first["verdicts"].values())
    assert first["judged"] == answer.judged and first["cost_usd"] == pytest.approx(0.02)
    assert "partly" not in json.dumps(first) and text not in json.dumps(first, ensure_ascii=False)


def test_resuming_asks_only_what_is_open(bench):
    judges = [Judge("luna"), Judge("astra")]
    bench(ANSWERS[:2], judges, passes=(1,))
    again = [Judge("luna"), Judge("astra")]

    bench(ANSWERS[:3], again, passes=(1,))

    assert [len(j.seen) for j in again] == [1, 1]


def test_a_failed_judge_confirms_nothing_and_is_not_asked_again(bench):
    bench(ANSWERS[:1], [Judge("luna"), Judge("astra", fails=True)], passes=(1,))
    (entry,) = jr.entries("v0-s1")

    assert entry["final"] and entry["judges"]["astra"]["failed"]
    assert not any(v0.confirmed(v) for v in entry["verdicts"].values())


def test_a_refusal_for_credit_or_rate_stops_the_replay(bench):
    refused = {"status": 429}

    done = bench(
        ANSWERS[:3], [Judge("luna"), Judge("astra")], passes=(1,), refused=refused, workers=1
    )

    assert done["stopped"] == "HTTP 429"
    assert all(not e["final"] for e in jr.entries("v0-s1"))
    assert len(jr.entries("v0-s1")) == 1


def test_the_limit_stops_the_replay(bench):
    done = bench(ANSWERS[:5], [Judge("luna"), Judge("astra")], passes=(1,), limit=0.03, workers=1)

    assert done["stopped"] == "limit" and len(jr.entries("v0-s1")) == 2


def test_the_live_verdicts_are_pass_one_of_the_first_sheet():
    answers = v0.first_sheet()
    recorded = {r["run_id"]: r for r in facts_runs.runs()}

    assert len(answers) == 5
    for answer in answers:
        entry = v0.live(answer)
        assert entry["pass"] == 1 and entry["verdicts"] == recorded[answer.run_id]["verdicts"]
        again = v0.rows(answer, entry["verdicts"])
        assert [r["released"] for r in again] == [
            r["released"] for r in recorded[answer.run_id]["gate"]["statements"]
        ]


def test_the_pairs_are_the_bundle_s():
    pairs = json.loads((jr.BUNDLE / "devset/contrast_pairs.json").read_text())["pairs"]
    assert {f"{p['id']}c": p["original_id"] for p in pairs} == v0.PAIRS


def test_the_agreeing_judges_leave_only_the_code_checks():
    rows = [r for a in ANSWERS[:10] for r in a.gate(v0.agreeing()).protocol["gate"]["statements"]]
    causes = {r["cause"] for r in rows if not r["released"]}
    assert not {jv.group(c) for c in causes} & {"judges_disagree", "technical_error"}
