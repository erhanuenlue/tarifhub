"""Offline tests of what the calls took (#184): a small log computed by hand, the sealed sets, the
stages of concurrency. Every log entry here is made up."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_replay
import judge_effort as jf
import judge_eval as je
import judge_runs as jr
import judge_tables
import judge_v0 as v0


def call(variant: str, statement: str, number: int, reasoning: int, seconds: float, **more) -> dict:
    """One final entry; the answer text takes 100 tokens unless the limit cut it off."""
    cut = more.get("error") == "truncated"
    return {
        "run_id": "r1",
        "at": "2026-12-16T12:00:00+00:00",
        "variant": variant,
        "provider": "google" if variant.startswith("V2") else "openai",
        "pass": number,
        "statement": statement,
        "attempt": 1,
        "final": True,
        "error": None,
        "tokens": {"reasoning": reasoning, "output": reasoning + (0 if cut else 100)},
        "latency_s": seconds,
        "answer": None if cut else {"urteil": "belegt"},
        "released": not cut,
    } | more


MADE_UP = [
    call("V2a", "d1", 1, 1000, 10.0),
    call("V2a", "d1", 2, 3000, 30.0),
    call("V2a", "d2", 1, 2000, 20.0),
    call("V2a", "d2", 2, 40_000, 400.0),
    call("V2b", "d1", 1, 4000, 40.0),
    call("V2b", "d1", 2, 6000, 60.0),
    call("V2b", "d2", 1, 1500, 15.0),
    call("V2b", "d2", 2, 65_536, 600.0, error="truncated"),
]


@pytest.fixture()
def log(tmp_path, monkeypatch):
    """A folder of logs, and what writes one."""
    monkeypatch.setattr(jr, "RAW", tmp_path)
    monkeypatch.setattr(je, "label_file", lambda name: tmp_path / f"labels-{name}.json")

    def write(name: str, entries: list[dict], runs: dict | None = None) -> None:
        lines = "".join(json.dumps(e) + "\n" for e in entries)
        (tmp_path / f"{name}.jsonl").write_text(lines, encoding="utf-8")
        (tmp_path / "runs.json").write_text(json.dumps(runs or {}), encoding="utf-8")

    return write


def test_the_spread_names_values_that_occur():
    assert jf.spread(list(range(1, 101))) == {
        "n": 100, "median": 50.5, "p90": 90, "p95": 95, "max": 100,
    }  # fmt: skip
    assert jf.spread([7]) == {"n": 1, "median": 7, "p90": 7, "p95": 7, "max": 7}


def test_tokens_seconds_and_cut_off_answers_by_hand(log):
    log("s1", MADE_UP)

    made = jf.effort("s1")

    a, b = made["variants"]["V2a"], made["variants"]["V2b"]
    assert a["reasoning"] == {"n": 4, "median": 2500, "p90": 40_000, "p95": 40_000, "max": 40_000}
    assert a["output"]["median"] == 2600 and b["seconds"]["median"] == 50.0
    assert b["cut_off"] == {"1": [0, 2], "2": [1, 2]} and a["cut_off"] == {"1": [0, 2], "2": [0, 2]}
    assert a["above_half"] == 1 and b["above_half"] == 1  # more than 32,768 of 65,536
    assert "V1a" not in made["variants"]  # no call, no row


def test_both_forms_are_compared_on_the_same_statement_and_pass(log):
    log("s1", [*MADE_UP, call("V2b", "d3", 1, 9, 1.0)])  # without a partner: left out

    (pair,) = jf.effort("s1")["pairs"]

    # reasoning b minus a: 3000, 3000, -500, 25536; b over a: 4, 2, 0.75, 1.6384
    assert pair["pair"] == ["V2a", "V2b"] and pair["n"] == 4 and pair["b_more"] == 3
    assert pair["median_difference"] == 3000 and pair["median_ratio"] == 1.82
    assert pair["cut_off"] == {"both": 0, "only_a": 0, "only_b": 1}


def test_a_cut_off_statement_is_shown_in_every_pass_of_both_forms(log, monkeypatch):
    monkeypatch.setattr(jf, "SHOWN", ())
    log("s1", MADE_UP)

    traced = jf.effort("s1")["traces"]

    assert set(traced) == {"d2"} and set(traced["d2"]) == {"V2a", "V2b"}
    assert [t["reasoning"] for t in traced["d2"]["V2b"]] == [1500, 65_536]
    assert [t["result"] for t in traced["d2"]["V2b"]] == ["belegt", "truncated"]


@pytest.mark.parametrize("name", ["s2", "s3"])
def test_a_sealed_set_has_no_figure_and_is_named(log, name):
    log(name, MADE_UP)
    log("s1", MADE_UP)

    with pytest.raises(SystemExit, match="sealed"):
        jf.effort(name)
    text = jf.effort_text()
    assert f"{name.upper()} is sealed" in text and f"| {name.upper()} |" not in text

    rows = [r["nr"] for r in json.loads(v0.KEYS[name].read_text(encoding="utf-8"))["rows"]]
    for part in ([], rows[:-1]):  # made-up labels of no row, and of every row but one
        held = {"labels": {f"r{n:03d}": "supported" for n in part}}
        je.label_file(name).write_text(json.dumps(held), encoding="utf-8")
        assert f"{name.upper()} is sealed" in jf.effort_text()
        with pytest.raises(SystemExit, match="sealed"):
            je.units(name)

    je.import_labels(name, {"belegt": rows}, "made up")
    assert f"| {name.upper()} | V2b |" in jf.effort_text()


def test_the_corrected_statements_of_s1_stand_outside(log):
    log("s1", [*MADE_UP, call("V2a", "cp1c", 1, 9, 1.0), call("V2b", "cp1c", 1, 9, 1.0)])

    made = jf.effort("s1")

    assert made["variants"]["V2a"]["output"]["n"] == 4 and made["pairs"][0]["n"] == 4
    assert jf.stages()["latency"]["5"]["V2a"]["seconds"]["n"] == 5  # a run's latency has them


RUNS = {
    "r1": {
        "set": "s1", "variants": ["V2a", "V2b"], "passes": [1], "workers": {"google": 10},
        "google_start_gap_s": 2.0, "stop_after_lost": 1, "hold_after_failed_attempt_s": 90.0,
        "from": "2026-12-16T12:00:00+00:00", "to": "2026-12-16T12:02:00+00:00",
        "asked": {"google": 3}, "lost": {"google": 1}, "holds": {"google": 2},
        "stopped": {"google": "calls_lost"},
    },
}  # fmt: skip


def test_the_stages_of_concurrency_by_hand(log):
    lost = call("V2a", "d4", 1, 0, 1.0, error="busy", tokens={}, answer=None)
    first = call("V2a", "d9", 1, 900, 5.0, run_id="before the record")
    log("s1", [MADE_UP[0], MADE_UP[1], lost, first, call("V1a", "d1", 1, 1, 1.0)], RUNS)

    made = jf.stages()

    of_ten, of_five = made["latency"]["10"]["V2a"], made["latency"]["5"]["V2a"]
    assert of_ten["seconds"]["n"] == 2 and of_ten["seconds"]["median"] == 20.0
    assert of_ten["tokens_per_second"] == pytest.approx((110 + 3100 / 30) / 2, abs=0.05)
    assert of_five["seconds"]["n"] == 1 and "V1a" not in made["latency"]["10"]
    assert made["lost"] == {"r1": ["busy"]}
    text = jf.stages_text()
    assert "| r1 | S1 | 1 | 10 | 2 | 90 |" in text and "| calls_lost |" in text
    assert "| r1 | busy |" in text


def test_a_run_that_asked_google_nothing_is_no_row(log):
    nothing = {"workers": {}, "asked": {}}
    openai = {"workers": {"openai": 4}, "asked": {"openai": 9}}
    log("s1", MADE_UP, RUNS | {"r2": nothing, "r3": openai, "r4": {"workers": {"google": 10}}})

    assert list(jf.stages()["runs"]) == ["r1"] and "| r2 |" not in jf.stages_text()


def test_a_paused_call_has_tokens_but_no_seconds(log, tmp_path):
    log("s1", MADE_UP[:2])
    pause = {
        "provider": "google",
        "from": "2026-12-16T11:59:45+00:00",
        "to": "2026-12-16T11:59:49+00:00",
    }
    (tmp_path / "pauses.json").write_text(json.dumps([pause]), encoding="utf-8")

    made = jf.effort("s1")["variants"]["V2a"]

    assert made["reasoning"]["n"] == 2 and made["seconds"]["n"] == 1  # the one of 30 s began before
    assert jf.stages()["latency"]["5"]["V2a"]["seconds"]["n"] == 1


def test_the_stages_read_no_verdict_of_a_sealed_set(log):
    marked = call("V2a", "r001", 1, 10, 1.0, quotes=["q"], cause="c", run_id="r1")
    log("s2", [marked], RUNS)

    (kept,) = jf.calls("s2")

    assert not {"answer", "released", "quotes", "cause", "text_sha256"} & set(kept)


def test_the_committed_blocks_hold_what_the_logs_say():
    stored = gate_replay.MEASURED / jr.EVIDENCE.name / "effort.md"
    assert jf.text() == stored.read_text(encoding="utf-8")

    page = je.PAGE.read_text(encoding="utf-8")  # the page of before holds the same two blocks
    for name, text in (("concurrency", jf.stages_text()), ("effort", jf.effort_text())):
        assert judge_tables.placed(page, name, text) == page
