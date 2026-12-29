"""Offline tests of the measurement run (#184): the statement sets, the raw log, resuming and the
freeze. The provider is simulated; nothing here opens a connection."""

from __future__ import annotations

import json
import sys
from contextlib import nullcontext
from pathlib import Path
from threading import Event, Lock
from time import monotonic, sleep

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import judge_runs as jr
import judge_v2 as jv
from test_judge_v2 import answer, chat, interaction

LIMITS = {"openai": 100.0, "google": 100.0}


class Provider:
    """Both providers at once: a supported verdict with a quote from the first passage it is sent."""

    def __init__(self, broken=lambda body, number: None) -> None:
        self.bodies, self._broken = [], broken
        self.client = httpx.Client(transport=httpx.MockTransport(self._reply))

    def _reply(self, request: httpx.Request) -> httpx.Response:
        sent = json.loads(request.content)
        self.bodies.append(sent)
        if (wrong := self._broken(sent, len(self.bodies))) is not None:
            return wrong
        openai = "messages" in sent
        user = json.loads(sent["messages"][1]["content"] if openai else sent["input"])
        form = "b" if "einschraenkungen" in json.dumps(sent["response_format"]) else "a"
        pid, envelope = next(iter(user["passagen"].items()))
        given = answer(form, belege=((pid, jv.body(envelope)[:40]),))
        return (chat if openai else interaction)(given)


@pytest.fixture()
def bench(tmp_path, monkeypatch):
    """A run in a folder of its own, with keys that are none and a commit that is named."""
    monkeypatch.setattr(jr, "RAW", tmp_path)
    monkeypatch.setattr(jr, "PAUSE", tmp_path / "pause")
    monkeypatch.setattr(jr, "code_commit", lambda: "c0ffee")
    monkeypatch.setattr(jr, "check_freeze", lambda: "f" * 64)
    env = {"OPENAI_API_KEY": "k1", "GEMINI_API_KEY": "k2"}

    def run(provider, **more):
        options = {"names": list(jv.variants()), "passes": (1, 2), "limits": LIMITS} | more
        return jr.run("s1", env=env, client=provider.client, simulated=True, **options)

    return run


def few(monkeypatch, number: int = 3) -> None:
    whole = jr.load_set("s1")
    monkeypatch.setattr(
        jr, "load_set", lambda name: jr.Set(name, whole.cases[:number], whole.envelopes)
    )


def test_the_sets_hold_what_the_bundle_states():
    s1 = jr.load_set("s1")
    written = [c for c in s1.cases if c.call.id.startswith("d")]
    corrected = [c for c in s1.cases if c.call.id.startswith("cp")]

    assert (len(written), len(corrected)) == (101, 6)
    assert len({c.call.text for c in written}) == 99
    assert [c.call.id for c in jr.load_set("smoke").cases] == [f"d{n:03d}" for n in range(1, 11)]
    assert all(c.call.citations and set(c.call.citations) <= set(s1.envelopes) for c in s1.cases)


def test_every_call_is_asked_once_and_logged_once(bench, monkeypatch):
    few(monkeypatch)
    provider = Provider()

    done = bench(provider)

    entries = jr.entries("s1")
    finals = [(e["variant"], e["pass"], e["statement"]) for e in entries if e["final"]]
    assert len(finals) == len(set(finals)) == 4 * 2 * 3 == len(provider.bodies) == done["asked"]
    assert jr.missing("s1", list(jv.variants()), (1, 2)) == []
    assert all(e["simulated"] and e["released"] for e in entries)


def test_resuming_asks_nothing_that_is_stored(bench, monkeypatch):
    few(monkeypatch)
    bench(Provider(), passes=(1,))
    again, next_pass = Provider(), Provider()

    bench(again, passes=(1,))
    bench(next_pass, passes=(1, 2))

    assert again.bodies == []
    assert len(next_pass.bodies) == 4 * 3


def test_another_text_is_another_call(bench, monkeypatch):
    few(monkeypatch, 1)
    bench(Provider(), names=["V1a"], passes=(1,))
    whole = jr.load_set("s1")
    (case,) = whole.cases
    changed = jr.Case(jv.Call(case.call.id, case.call.text + " Neu.", case.call.citations), None)
    monkeypatch.setattr(jr, "load_set", lambda name: jr.Set(name, [changed], whole.envelopes))
    provider = Provider()

    bench(provider, names=["V1a"], passes=(1,))

    assert len(provider.bodies) == 1


def test_a_provider_without_credit_stops_alone_and_is_asked_again_later(bench, monkeypatch):
    few(monkeypatch)

    def no_credit(sent, number):
        if "messages" in sent:
            return httpx.Response(429, json={"error": {"code": "credit_balance_exhausted"}})

    provider = Provider(no_credit)
    done = bench(provider, passes=(1,), workers=1)

    assert done["stopped"] == {"openai": "no_credit"}
    assert sum("messages" in b for b in provider.bodies) == 1
    assert len([e for e in jr.entries("s1") if e["final"]]) == 2 * 3  # Google's, complete
    assert len(jr.missing("s1", list(jv.variants()), (1,))) == 2 * 3
    later = Provider()
    bench(later, passes=(1,))
    assert len(later.bodies) == 2 * 3 and jr.missing("s1", list(jv.variants()), (1,)) == []


def test_a_provider_at_its_limit_is_asked_no_further(bench, monkeypatch):
    few(monkeypatch)
    provider, dearest = Provider(), jr.dearest(jv.variants()["V1a"])

    done = bench(provider, passes=(1,), workers=1, limits=LIMITS | {"openai": dearest + 0.03})

    assert done["stopped"] == {"openai": "limit"}  # each simulated call costs USD 0.028
    assert sum("messages" in b for b in provider.bodies) == 2


def test_a_pause_lets_the_call_in_flight_finish_and_starts_no_other(bench, monkeypatch):
    few(monkeypatch)

    def pause_during_the_second(sent, number):
        if number == 2:
            jr.PAUSE.touch()

    provider = Provider(pause_during_the_second)
    done = bench(provider, names=["V2a"], passes=(1,), workers=1)

    assert done["stopped"] == {"google": "paused"}
    assert len(provider.bodies) == 2 == len([e for e in jr.entries("s1") if e["final"]])
    jr.PAUSE.unlink()
    later = Provider()
    bench(later, names=["V2a"], passes=(1,))
    assert len(later.bodies) == 1 and jr.missing("s1", ["V2a"], (1,)) == []


def test_calls_in_flight_count_at_the_dearest_a_call_can_be(bench, monkeypatch):
    few(monkeypatch)
    provider, dearest = Provider(), jr.dearest(jv.variants()["V2a"])

    done = bench(provider, passes=(1,), workers=8, limits=LIMITS | {"google": dearest * 0.9})

    assert dearest > 65_536 * 20 / 1e6
    assert done["stopped"] == {"google": "limit"}
    assert not [b for b in provider.bodies if "input" in b]


def test_a_call_whose_cost_never_came_back_counts_at_the_dearest(bench, monkeypatch):
    few(monkeypatch, 1)

    def late(sent, number):
        if "input" in sent:
            raise httpx.ReadTimeout("late")

    bench(Provider(late), names=["V2a"], passes=(1,))

    assert jr.spent()["google"] == 0
    assert jr.spent(at_most=True)["google"] == round(jr.dearest(jv.variants()["V2a"]), 4)


def test_the_check_of_the_streamed_path_asks_google_alone(bench, monkeypatch):
    assert [c.call.id for c in jr.load_set("smoke_stream").cases] == ["d001", "d003"]


def test_an_entry_names_everything_the_log_must_keep_and_no_label_or_passage(bench, monkeypatch):
    few(monkeypatch, 1)
    bench(Provider(), passes=(1,))
    whole = jr.load_set("s1")
    (case,) = whole.cases

    for entry in jr.entries("s1"):
        assert set(entry) == {
            "run_id", "at", "set", "pass", "variant", "provider", "requested_model", "model", "api",
            "level", "form", "system_sha256", "schema_sha256", "statement", "text_sha256", "route",
            "passages", "attempt", "final", "halts", "error", "detail", "http_status", "answer",
            "quotes", "released", "cause", "tokens", "cost_usd", "latency_s", "reply_id", "commit",
            "freeze_sha256", "simulated",
        }  # fmt: skip
        assert entry["text_sha256"] == jv.sha256(case.call.text)
        assert list(entry["passages"]) == list(case.call.citations)
        assert entry["system_sha256"] == jv.sha256(jv.system_text(entry["form"]))
        written = json.dumps(entry, ensure_ascii=False)
        assert case.call.text not in written
        assert not any(jv.body(whole.envelopes[p]) in written for p in case.call.citations)
        assert "partly" not in written and "erhan" not in written
        assert "k1" not in json.dumps(entry["detail"]) and '"k2"' not in written


def test_the_state_of_a_set_names_calls_errors_cost_and_latency_alone(bench, monkeypatch):
    few(monkeypatch, 1)
    bench(Provider(), passes=(1,))

    assert set(jr.state("s1")["V2a"]) == {
        "final", "attempts", "technical_errors", "retried", "models", "cost_usd", "cost_per_call",
        "seconds_mean", "seconds_max",
    }  # fmt: skip


def test_building_every_request_opens_no_file_with_a_label(monkeypatch):
    opened = []
    sys.addaudithook(lambda event, args: event == "open" and opened.append(str(args[0])))
    for name in ("smoke", "s1", "s2"):
        chosen = jr.load_set(name)
        for variant in jv.variants().values():
            for case in chosen.cases:
                jv.request(variant, jv.user_message(case.call, chosen.envelopes))

    bundle = [o for o in opened if "2026-12-16-judge-v2" in o]
    assert any(o.endswith("statements.jsonl") for o in bundle)  # the control: the hook sees reads
    assert not [o for o in bundle if "labels" in o or "contrast" in o or o.endswith("key.json")]


def test_a_measured_run_needs_the_committed_freeze(tmp_path, monkeypatch):
    stored = json.loads(jr.FREEZE.read_text(encoding="utf-8"))
    assert stored == jr.frozen()  # what is in force is what was frozen
    changed = tmp_path / "freeze.json"
    changed.write_text(json.dumps(stored | {"user_message": "other"}), encoding="utf-8")
    monkeypatch.setattr(jr, "FREEZE", changed)

    with pytest.raises(SystemExit, match="user_message"):
        jr.check_freeze()


def test_google_pacing_preserves_requests_and_resume(bench, monkeypatch):
    few(monkeypatch, 3)
    clock = [10.0]
    waits = []

    def advance(delay):
        waits.append(delay)
        clock[0] += delay

    monkeypatch.setattr(jr, "monotonic", lambda: clock[0])
    monkeypatch.setattr(jr, "sleep", advance)
    config = dict(names=["V2a", "V2b"], passes=(1,), workers=3, google_start_gap_s=2)
    provider = Provider()
    result = bench(provider, **config)
    assert waits == [2.0] * 5
    assert len(provider.bodies) == result["asked"] == 6
    assert all(x["stream"] and x["model"] == "gemini-4-carbon" for x in provider.bodies)
    assert len(jr.entries("s1")) == sum(e["final"] for e in jr.entries("s1")) == 6
    assert not bench(Provider(), **config)["asked"]


def test_google_pause_during_pacing_starts_no_more_jobs(bench, monkeypatch):
    few(monkeypatch)
    monkeypatch.setattr(jr, "sleep", lambda _: jr.PAUSE.touch())
    result = bench(Provider(), names=["V2a"], passes=(1,), workers=1, google_start_gap_s=2)
    assert result["asked"] == 1
    assert result["stopped"] == {"google": "paused"}


def test_paid_cli_has_an_exclusive_process_lock(bench):
    with jr._exclusive_cli():
        with pytest.raises(SystemExit, match="already"):
            with jr._exclusive_cli():
                pytest.fail("overlapping runs")
    with jr._exclusive_cli():
        pass


def test_google_cli_is_opt_in_and_validated(monkeypatch, tmp_path):
    monkeypatch.setattr(jr, "RAW", tmp_path)
    calls = []

    monkeypatch.setattr(jr.httpx, "Client", lambda **kwargs: nullcontext(None))
    monkeypatch.setattr(jr, "run", lambda *a, **kw: calls.append(kw))
    base = ["run", "s1", "--limit", "google=600"]
    google = [*base, "--variants", "V2a", "V2b"]
    for invalid in [
        [*base, "--google-workers", "20"],
        [*google, "--google-workers", "0"],
        [*google, "--google-workers", "33"],
        [*google, "--google-start-gap-s", "2"],
        [*google, "--google-workers", "20", "--passes", "1", "1"],
        [*google, "--google-workers", "20", "--passes", "4"],
        [*google, "--google-workers", "20", "--google-start-gap-s", "0"],
        [*google, "--google-workers", "20", "--google-start-gap-s", "nan"],
        [*google, "--stop-after-lost", "1"],
        [*google, "--google-workers", "20", "--stop-after-lost", "0"],
        [*base, "--variants", "V1a", "--passes", "1", "1"],
        [*base, "--variants", "V1a", "V1a"],
        [*base, "--variants", "V1a", "--passes", "4"],
        [*base, "--variants", "V3"],
    ]:
        with pytest.raises(SystemExit):
            jr.main(invalid)
    assert not calls
    jr.main(google)
    jr.main([*google, "--google-workers", "20"])
    jr.main(
        [*google, "--google-workers", "32", "--google-start-gap-s", "3", "--stop-after-lost", "2"]
    )
    assert [(c["workers"], c["google_start_gap_s"], c["stop_after_lost"]) for c in calls] == [
        (None, 0, None),
        (20, 2, 1),
        (32, 3, 2),
    ]


def test_a_call_lost_to_the_transport_stops_the_provider_and_stays_final(bench, monkeypatch):
    few(monkeypatch)
    monkeypatch.setitem(jv.load()["retry"], "wait_s", [0, 0])

    def overloaded(sent, number):
        if number > 1:
            return httpx.Response(503, json={"error": {"code": 503, "status": "UNAVAILABLE"}})

    config = dict(names=["V2a", "V2b"], passes=(1,), workers=1, google_start_gap_s=0.001)
    unguarded = bench(Provider(overloaded), **config)
    assert unguarded["lost"] == {"google": 5} and not unguarded["stopped"]  # as before: all burned
    (jr.RAW / "s1.jsonl").unlink()

    provider = Provider(overloaded)
    done = bench(provider, **config, stop_after_lost=1)

    assert done["stopped"] == {"google": "calls_lost"} and done["lost"] == {"google": 1}
    assert len(provider.bodies) == 1 + 3  # the lost call's three attempts, and none after it
    finals = [e for e in jr.entries("s1") if e["final"]]
    assert [e["error"] for e in finals] == [None, "busy"]  # the frozen retry rule is unchanged
    later = Provider()
    bench(later, **config, stop_after_lost=1)
    assert len(later.bodies) == 4 and jr.missing("s1", ["V2a", "V2b"], (1,)) == []


@pytest.mark.parametrize(
    ("reply", "error"),
    [
        (
            lambda: httpx.Response(403, json={"error": {"status": "PERMISSION_DENIED"}}),
            "call_failed",
        ),
        (lambda: interaction(answer("a"), model="gemini-5-other"), "model_mismatch"),
    ],
)
def test_a_refused_request_or_another_model_stops_the_provider_too(
    bench, monkeypatch, reply, error
):
    few(monkeypatch)
    provider = Provider(lambda sent, number: reply())

    done = bench(provider, names=["V2a"], passes=(1,), workers=1, stop_after_lost=1)

    assert done["stopped"] == {"google": "calls_lost"} and len(provider.bodies) == 1
    assert [e["error"] for e in jr.entries("s1")] == [error]


def test_a_stream_that_broke_inside_an_event_stops_the_provider_too(bench, monkeypatch):
    few(monkeypatch)

    def half_an_event(sent, number):
        return httpx.Response(200, text='event: step.start\ndata: {"event_type": "step.st')

    provider = Provider(half_an_event)
    config = dict(names=["V2a", "V2b"], passes=(1,), workers=1, google_start_gap_s=0.001)

    done = bench(provider, **config, stop_after_lost=1)

    assert done["stopped"] == {"google": "calls_lost"} and done["lost"] == {"google": 1}
    assert len(provider.bodies) == 1  # as frozen: an answer that came back is not asked again
    (kept,) = jr.entries("s1")
    assert (kept["error"], kept["final"], kept["tokens"]) == ("invalid_output", True, {})


@pytest.mark.parametrize(
    ("reply", "error"),
    [
        (lambda: interaction(answer("a"), status="incomplete"), "truncated"),
        (lambda: interaction("kein JSON"), "invalid_output"),
        (lambda: interaction(""), "no_answer"),
    ],
)
def test_an_answer_that_came_back_never_counts_as_lost(bench, monkeypatch, reply, error):
    few(monkeypatch, 1)

    done = bench(
        Provider(lambda sent, number: reply()), names=["V2a"], passes=(1,), stop_after_lost=1
    )

    assert not done["lost"] and not done["stopped"]
    (kept,) = jr.entries("s1")
    assert kept["error"] == error and kept["tokens"]["output"] == 500  # counted, so it came back


def test_a_run_records_its_settings_beside_the_log(bench, monkeypatch):
    few(monkeypatch, 1)
    config = dict(names=["V2a"], passes=(1,), workers=7, google_start_gap_s=2, stop_after_lost=1)

    done = bench(Provider(), **config)

    (kept,) = json.loads((jr.RAW / "runs.json").read_text(encoding="utf-8")).items()
    assert kept[0] == done["run_id"] == jr.entries("s1")[0]["run_id"]
    assert kept[1]["workers"] == {"google": 7} and kept[1]["google_start_gap_s"] == 2
    assert kept[1]["commit"] == "c0ffee" and kept[1]["asked"] == {"google": 1}
    assert kept[1]["from"] <= kept[1]["to"] and kept[1]["stopped"] == {}
    assert jr.spent()["google"] > 0  # the record is no log: the cost is read from the log alone


class Clock:
    """The runner's clock, which moves only while the runner sleeps: no test hangs on how fast the machine
    is. A held job looks twice a second (``LOOK_S``); ``looks_move`` says whether that lets time pass, so a
    test can keep it still until what has to come first has come."""

    def __init__(self, monkeypatch, looks_move=lambda: True) -> None:
        self.waits: list[float] = []
        self.looks_move, self._time, self._turn = looks_move, 0.0, Lock()
        self._gives_up = monotonic() + 60  # of the wall: a hold that nothing ends fails, it does not hang
        monkeypatch.setattr(jr, "monotonic", self.now)
        monkeypatch.setattr(jr, "sleep", self.sleep)

    def now(self) -> float:
        """The moment, in the runner's seconds."""
        return self._time

    def sleep(self, seconds: float) -> None:
        """Let the time pass, and keep what was asked for."""
        began = self._time
        if seconds > jr.LOOK_S or self.looks_move():
            with self._turn:
                self._time = max(self._time, began + seconds)
        self.waits.append(seconds)
        assert monotonic() < self._gives_up, "nothing ended the hold"
        sleep(0.001)  # the other threads get their turn


def until(true, within_s: float = 30.0) -> None:
    """Wait for what has to come first, however slow the machine is."""
    end = monotonic() + within_s
    while not true():
        assert monotonic() < end, "it never came"
        sleep(0.001)


def overloaded() -> httpx.Response:
    return httpx.Response(503, json={"error": {"code": 503, "status": "UNAVAILABLE"}})


def test_no_new_job_starts_between_a_failed_attempt_and_the_end_of_the_hold(bench, monkeypatch):
    few(monkeypatch, 4)
    seen: list = []
    clock = Clock(monkeypatch, looks_move=lambda: len(seen) > 1)  # the others look on once the retry is out

    def fails_once(sent, number):
        seen.append((sent["input"], clock.now()))
        return overloaded() if number == 1 else None

    config = dict(names=["V2a"], passes=(1,), workers=3, google_start_gap_s=40)
    done = bench(Provider(fails_once), **config, hold_after_failed_attempt_s=90)

    (failing, failed_at), (retried, retried_at), *others = seen
    assert retried == failing and retried_at - failed_at == 5  # the frozen wait, not the hold
    assert len(others) == 3 and failing not in [job for job, _ in others]
    assert min(at for _, at in others) >= failed_at + 5 + 90
    assert done["asked"] == 4 and not done["stopped"] and done["holds"] == {"google": 1}
    finals = [e["statement"] for e in jr.entries("s1") if e["final"]]
    assert len(finals) == len(set(finals)) == 4 and jr.missing("s1", ["V2a"], (1,)) == []


def test_a_provider_that_refuses_new_requests_costs_one_call_under_the_hold(bench, monkeypatch):
    few(monkeypatch, 12)
    refused: list = []
    clock = Clock(monkeypatch, looks_move=lambda: not refused)  # after a refusal only the retries take time
    config = dict(names=["V2a"], passes=(1,), workers=4, google_start_gap_s=1, stop_after_lost=1)

    def refuses_from_the_fourth_on(*, others_begin: bool):
        refused.clear()
        clock.waits.clear()

        def reply(sent, number):
            if number <= 3:  # in flight when the refusals begin, and comes back whole
                return until(lambda: 5 in clock.waits)
            refused.append(sent["input"])
            if others_begin and refused.count(refused[0]) == 3:  # the last one before the stop
                until(lambda: len(set(refused)) > 1)
            return overloaded()

        return Provider(reply)

    provider = refuses_from_the_fourth_on(others_begin=False)
    held = bench(provider, **config, hold_after_failed_attempt_s=90)

    assert held["lost"] == {"google": 1} and held["stopped"] == {"google": "calls_lost"}
    after = [sent["input"] for sent in provider.bodies[3:]]
    assert len(after) == 3 and len(set(after)) == 1  # the lost call's attempts and nothing else
    assert held["asked"] == 4 and held["holds"] == {"google": 2}
    assert clock.now() < 5 + 20 + 90  # the stop ended the hold: its end never came

    (jr.RAW / "s1.jsonl").unlink()
    unheld = bench(refuses_from_the_fourth_on(others_begin=True), **config)
    assert unheld["lost"]["google"] > 1 and unheld["holds"] == {}


@pytest.mark.parametrize("hold", [0, 90])
def test_the_hold_leaves_the_frozen_waits_and_the_three_attempts(bench, monkeypatch, hold):
    few(monkeypatch, 1)
    clock, provider = Clock(monkeypatch), Provider(lambda sent, number: overloaded())

    bench(provider, names=["V2a"], passes=(1,), workers=1, hold_after_failed_attempt_s=hold)

    assert clock.waits == [5, 20] and len(provider.bodies) == 3
    assert [(e["attempt"], e["final"]) for e in jr.entries("s1")] == [
        (1, False),
        (2, False),
        (3, True),
    ]


def test_a_pause_during_a_hold_ends_it_and_starts_nothing(bench, monkeypatch):
    few(monkeypatch)
    clock = Clock(monkeypatch, looks_move=lambda: False)

    def pauses_on_the_retry(sent, number):
        if number == 1:
            return overloaded()
        jr.PAUSE.touch()

    provider = Provider(pauses_on_the_retry)
    config = dict(names=["V2a"], passes=(1,), workers=2, google_start_gap_s=40)
    done = bench(provider, **config, hold_after_failed_attempt_s=90)

    assert done["stopped"] == {"google": "paused"} and done["asked"] == 1
    assert len({sent["input"] for sent in provider.bodies}) == 1 and len(provider.bodies) == 2
    assert clock.now() == 5  # the retry's wait: the pause ended the hold, not its end
    assert [wait for wait in clock.waits if wait > 0.5] == [5]  # a held job looks twice a second
    assert len(jr.missing("s1", ["V2a"], (1,))) == 2


def test_a_run_records_its_hold_and_how_often_it_began(bench, monkeypatch):
    few(monkeypatch, 1)
    Clock(monkeypatch)
    provider = Provider(lambda sent, number: overloaded() if number < 3 else None)

    bench(provider, names=["V2a"], passes=(1,), workers=1, hold_after_failed_attempt_s=90)

    (kept,) = json.loads((jr.RAW / "runs.json").read_text(encoding="utf-8")).values()
    assert kept["hold_after_failed_attempt_s"] == 90 and kept["holds"] == {"google": 2}


def test_the_hold_is_set_on_the_command_line_of_a_google_run(monkeypatch, tmp_path):
    monkeypatch.setattr(jr, "RAW", tmp_path)
    monkeypatch.setattr(jr.httpx, "Client", lambda **kwargs: nullcontext(None))
    calls = []
    monkeypatch.setattr(jr, "run", lambda *a, **kw: calls.append(kw))
    google = ["run", "s1", "--limit", "google=534", "--variants", "V2a", "V2b"]
    parallel, hold = [*google, "--google-workers", "20"], "--hold-after-failed-attempt-s"

    for invalid in [[*google, hold, "90"], *([*parallel, hold, v] for v in ("-1", "nan", "inf"))]:
        with pytest.raises(SystemExit):
            jr.main(invalid)
    assert not calls
    for given in [google, parallel, [*parallel, hold, "0"], [*parallel, hold, "30.5"]]:
        jr.main(given)
    assert [c["hold_after_failed_attempt_s"] for c in calls] == [0, 90, 0, 30.5]


def test_the_hold_is_no_part_of_the_freeze():
    frozen = "90d92e1d574a56fd3113f84b8fbb3cfcc8d8f312a6d849873a023690fbaae8a9"
    assert jr.check_freeze() == frozen  # what the first 96 stored answers of Google carry


def test_a_failure_that_comes_back_while_a_job_is_being_admitted_holds_that_job(bench, monkeypatch):
    few(monkeypatch, 2)
    now, seen = [10.0], []  # a clock that only the held job's own waits move
    sent, gap_over, looked, retrying = Event(), Event(), Event(), Event()

    def waits(seconds):
        if seconds == 5:
            retrying.set()  # the failed attempt has said so, and waits for its retry
        else:
            sent.wait(10)
            now[0] += seconds
            gap_over.set()

    class Pause:
        """No pause; but the first attempt fails just while the next job takes its last look."""

        def exists(self) -> bool:
            if gap_over.is_set() and not looked.is_set():
                looked.set()
                retrying.wait(1)
            return False

    def fails_during_that_look(body, number):
        seen.append((body["input"], now[0]))
        if number == 1:
            sent.set()
            looked.wait(10)
            return overloaded()

    monkeypatch.setattr(jr, "monotonic", lambda: now[0])
    monkeypatch.setattr(jr, "sleep", waits)
    monkeypatch.setattr(jr, "PAUSE", Pause())
    config = dict(names=["V2a"], passes=(1,), workers=2, google_start_gap_s=0.5)
    done = bench(Provider(fails_during_that_look), **config, hold_after_failed_attempt_s=90)

    (held,) = [at for job, at in seen if job != seen[0][0]]
    assert held >= 10.5 + 5 + 90  # the failure came back at 10.5
    assert done["asked"] == 2 and len(seen) == 3 and done["holds"] == {"google": 1}


def test_without_the_hold_a_run_names_the_same_reason_for_its_stop_as_before(bench, monkeypatch):
    few(monkeypatch, 2)
    monkeypatch.setattr(jr, "sleep", lambda _: jr.PAUSE.touch())
    limits = {"google": jr.dearest(jv.variants()["V2a"])}  # enough for one call

    config = dict(names=["V2a"], passes=(1,), workers=1, google_start_gap_s=2)
    done = bench(Provider(), **config, limits=limits)

    assert done["asked"] == 1 and done["stopped"] == {"google": "limit"}
