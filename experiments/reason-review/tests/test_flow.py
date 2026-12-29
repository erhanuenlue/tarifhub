"""Every branch of the flow with scripted models, the halt, and a second process after a SIGKILL."""

import json
import os
import signal
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from scripted import Script, answer, reading, verdict

from reason_review import cases, flow, request, view

SIDS = cases.sids("A07")


def run(script, change="A07", **switches):
    app = flow.build(script, InMemorySaver())
    flow.advance(app, "r", change, switches)
    return app, app.get_state(flow.config_of("r")).values


def steps(state):
    return [p["step"] for p in state["path"]]


def test_the_critic_keeps_strikes_and_leaves_open():
    script = Script([reading(SIDS, ["S3", "S6", "S9"])], {"S3": verdict("weg"), "S6": verdict("bleibt"), "S9": verdict("unklar")})
    app, state = run(script)
    assert steps(state) == ["reader", "code", "critic", "critic", "critic"]
    waits = flow.halt(app, "r")
    assert waits["shown"] == ["S6"] and [v["sid"] for v in waits["struck"]] == ["S3"] and [v["sid"] for v in waits["open"]] == ["S9"]
    assert "decision" not in state  # nothing is approved by itself
    assert flow.decide(app, "r", {"urteil": "bestätigt"})
    assert app.get_state(flow.config_of("r")).values["decision"] == {"urteil": "bestätigt"}
    assert not flow.decide(app, "r", {"urteil": "abgelehnt"})  # there is no open halt any more


def test_without_the_critic_every_marked_sentence_is_shown():
    script = Script([reading(SIDS, ["S3", "S6"])])
    app, state = run(script, critic=None)
    assert steps(state) == ["reader", "code"] and flow.halt(app, "r")["shown"] == ["S3", "S6"] and script.count("critic") == 0


def test_no_marked_sentence_needs_no_critic():
    script = Script([reading(SIDS, [])])
    app, _ = run(script)
    assert flow.halt(app, "r") == {"change": "A07", "readable": True, "shown": [], "struck": [], "open": []}
    assert script.count("critic") == 0


def test_a_second_reading_happens_once_and_only_when_nothing_is_left():
    script = Script([reading(SIDS, ["S3"]), reading(SIDS, ["S9"])], {"S3": verdict("weg"), "S9": verdict("weg")})
    app, state = run(script, reread=True)
    assert steps(state) == ["reader", "code", "critic", "reader", "code", "critic"]
    first, second = (call["text"] for call in script.asked if call["role"] == "reader")
    assert second.startswith(first + "\n") and "gestrichen: S3. Lies" in second[len(first) :]
    assert [v["sid"] for v in flow.halt(app, "r")["struck"]] == ["S3", "S9"]
    kept = Script([reading(SIDS, ["S3", "S6"])], {"S3": verdict("weg"), "S6": verdict("bleibt")})
    assert run(kept, reread=True)[1]["round"] == 1 and kept.count("reader") == 1
    off = Script([reading(SIDS, ["S3"])], {"S3": verdict("weg")})
    run(off)
    assert off.count("reader") == 1


@pytest.mark.parametrize(
    ("bad", "problem"),
    [
        (reading([*SIDS, "S99"], ["S99"]), "die es nicht gibt"),
        (reading(SIDS[:-1], []), "lässt Sätze aus: S16"),
        (reading([*SIDS, "S2"], []), "doppelt: S2"),
        ("{", "kein lesbares JSON"),
        ({"saetze": [{"s": "S1"}]}, "Format"),
        (answer(reading(SIDS, ["S6"]), stop="length"), "nicht fertig"),
        (answer("", stop="refusal"), "nicht fertig"),
        (answer("{", stop="schema_enforcement_failed"), "nicht fertig"),
    ],
)
def test_an_unreadable_answer_is_asked_for_once_more_and_never_passed_on(bad, problem):
    script = Script([bad, reading(SIDS, ["S6"])], {"S6": verdict("bleibt")})
    app, state = run(script)
    assert steps(state) == ["reader", "code", "reader", "code", "critic"] and problem in state["path"][1]["problem"]
    assert [call["seed"] for call in script.asked if call["role"] == "reader"] == [1, 101]
    assert flow.halt(app, "r")["shown"] == ["S6"] and "S99" not in json.dumps(flow.halt(app, "r"))
    pictures = [view.view(s) for s in app.get_state_history(flow.config_of("r")) if s.values]
    assert "S99" not in json.dumps(pictures) and all("S99" not in call["text"] for call in script.asked)

    twice = Script([bad, bad])
    app, state = run(twice)
    assert steps(state) == ["reader", "code", "reader", "code"] and not flow.halt(app, "r")["readable"]
    assert flow.halt(app, "r")["shown"] == [] and twice.count("critic") == 0


def test_an_unreadable_verdict_is_asked_for_once_more_and_then_stays_open():
    script = Script([reading(SIDS, ["S6"])], {"S6": ["{", verdict("bleibt")]})
    assert flow.halt(run(script)[0], "r")["shown"] == ["S6"]
    script = Script([reading(SIDS, ["S6"])], {"S6": ["{", answer("", stop="refusal")]})
    app, _ = run(script)
    waits = flow.halt(app, "r")
    assert not waits["readable"] and waits["shown"] == [] and [v["sid"] for v in waits["open"]] == ["S6"] and script.count("critic") == 2


def test_only_the_latest_word_on_a_sentence_reaches_the_person():
    script = Script([reading(SIDS, ["S6"]), reading(SIDS, ["S6"])], {"S6": [verdict("unklar"), verdict("bleibt")]})
    app, state = run(script, reread=True)
    waits = flow.halt(app, "r")
    assert waits["shown"] == ["S6"] and waits["struck"] == waits["open"] == []
    assert [v["urteil"] for v in state["verdicts"]] == ["unklar", "bleibt"]  # the history keeps both


@pytest.mark.parametrize("switches", [{"reader": "writer"}, {"critic": "writer"}, {"x": 1}])
def test_no_other_model_can_be_switched_in(switches):
    with pytest.raises(SystemExit, match="unknown switch"):
        run(Script([]), **switches)


def test_the_critic_cannot_add_a_sentence():
    plain = Script([reading(SIDS, ["S6"])], {"S6": verdict("bleibt")})
    chatty = Script([reading(SIDS, ["S6"])], {"S6": verdict("bleibt", s="S9", grund=["S9", "S10"], saetze=["S9"])})
    expected, got = run(plain), run(chatty)
    assert flow.halt(expected[0], "r") == flow.halt(got[0], "r")
    assert request.read_critic(answer(verdict("weg", s="S9")))[0] == verdict("weg")


CHILD = textwrap.dedent("""
    import json, os, signal, sys
    from langgraph.checkpoint.sqlite import SqliteSaver
    from reason_review import cases, flow
    from scripted import Script, reading, verdict

    folder, kill_after = sys.argv[1], sys.argv[2]
    script = Script([reading(cases.sids("A07"), ["S3", "S6"])], {"S3": verdict("weg"), "S6": verdict("bleibt")})

    def ask(role, *rest):
        with open(f"{folder}/asked", "a") as file:
            file.write(role + " " + rest[-1].get("sid", "-") + "\\n")
        return script(role, *rest)

    with SqliteSaver.from_conn_string(f"{folder}/state.sqlite") as saver:
        app = flow.build(ask, saver)
        if kill_after != "never":
            for event in app.stream({"change": "A07", "switches": flow.SWITCHES, "round": 1}, flow.config_of("r"), durability="sync"):
                if kill_after in event:
                    os.kill(os.getpid(), signal.SIGKILL)
        flow.advance(app, "r", "A07", {})
        print(json.dumps(flow.halt(app, "r")))
""")


@pytest.mark.parametrize("step", ["reader", "code", "critic"])
def test_a_killed_run_goes_on_in_a_second_process_without_asking_twice(tmp_path, step):
    env = os.environ | {"PYTHONPATH": os.pathsep.join([str(Path(__file__).parents[1]), str(Path(__file__).parent)])}

    def process(kill_after):
        command = [sys.executable, "-c", CHILD, str(tmp_path), kill_after]
        return subprocess.run(command, check=False, env=env, capture_output=True, text=True, timeout=60)

    killed = process(step)
    assert killed.returncode == -signal.SIGKILL and killed.stdout == ""
    second, third = process("never"), process("never")
    assert second.returncode == 0, second.stderr[-2000:]
    script = Script([reading(SIDS, ["S3", "S6"])], {"S3": verdict("weg"), "S6": verdict("bleibt")})
    whole = json.loads(json.dumps(flow.halt(run(script)[0], "r")))
    assert json.loads(second.stdout) == json.loads(third.stdout) == whole
    assert (tmp_path / "asked").read_text().split("\n")[:-1] == ["reader -", "critic S3", "critic S6"]
