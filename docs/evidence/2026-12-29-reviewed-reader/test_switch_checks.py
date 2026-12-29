"""The programs of «Before switching on» (rule.md), without a model, a store of the author or a BAG original."""

import copy
import dataclasses
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import demo_passages
import load_first_pass
import one_import
import pytest
import reviewed_reader as rr
import same_answers
import section_reader as sr

import gate_replay
import passage_replay

HERE = Path(__file__).resolve().parent
JULY = "2026-07-01"


@pytest.fixture(scope="module")
def today() -> dict[str, dict]:
    """The briefs of 4700.00 and 1368.00 with the reading of 24 December, from the committed copies."""
    reading = json.loads((demo_passages.FIRST / "reading.json").read_text(encoding="utf-8"))
    texts = {(n, s["sid"]): s for n, listed in reading["sentences"].items() for s in listed}
    briefs = {}
    for code in ("4700.00", "1368.00"):
        (group,) = (g for g in reading["groups"].values() if code in g["positions"])
        change = {
            role: [{"section": n, **texts[n, sid], "document_sha256": reading["document_sha256"]} for n, sid in listed]
            for role, listed in group["roles"].items()
        }
        briefs[code] = {"item": gate_replay.inputs()["positions"][code]["item"], "to": JULY, "reason": {"changes": [change]}}
    return briefs


@pytest.fixture(scope="module")
def records() -> dict[str, dict]:
    reading = json.loads((demo_passages.FIRST / "reading.json").read_text(encoding="utf-8"))
    kept = passage_replay.inputs()["after"].items()
    return {pid: {**r, "document_sha256": reading["document_sha256"] if r["edition"] == JULY else "0" * 64} for pid, r in kept}


@pytest.mark.parametrize("asked", demo_passages.QUESTIONS)
def test_the_start_is_the_one_the_agent_has_today(today, records, asked):
    assert demo_passages.starts(today, records, asked) == [pid for pid, _ in passage_replay.start(asked)]


def test_another_reading_starts_from_other_passages(today, records):
    other = copy.deepcopy(today)
    (change,) = other["4700.00"]["reason"]["changes"]
    change["reasons"] = []
    assert demo_passages.starts(other, records, ("4700.00",)) != demo_passages.starts(today, records, ("4700.00",))


def test_a_missing_approved_passage_stops_the_switch_even_if_it_is_context(monkeypatch):
    codes = demo_passages.QUESTIONS[-1]
    row = {"status": "approved", "role": "context", "target": [codes[0]], "segments": [{"passage_id": "P"}]}
    monkeypatch.setattr(demo_passages, "_load", lambda _: {"comparison_key": "k", "rows": [row]})
    monkeypatch.setattr(demo_passages, "read", lambda name, key: ({"reader": name == "new"}, name, {}, {}))
    monkeypatch.setattr(demo_passages, "starts", lambda name, records, asked: ["P"] if name == "old" else [])
    filed = {code: {"shown_reasons": []} for code in codes}
    monkeypatch.setattr(demo_passages, "_first_score", lambda: type("Score", (), {"part_b": lambda *_: filed}))
    result = demo_passages.compare("old", "new")
    assert len(result["stops"]) == 2


def test_two_records_are_compared_answer_by_answer(tmp_path, capsys):
    def record(name: str, answers: dict) -> Path:
        sums = {n: same_answers.hashlib.sha256(same_answers._text(v).encode()).hexdigest() for n, v in answers.items()}
        (tmp_path / name).write_text(json.dumps({"sha256": sums, "answers": answers, "reading": {}, "shown_otherwise": 0}), encoding="utf-8")
        return tmp_path / name

    one = record("one", {"answer 4700.00": {"text": "a", "ranks": [1, 2]}, "questions": []})
    same_answers.compare(one, one)
    assert "SAME: 2 answers" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="1 of 2"):
        same_answers.compare(one, record("two", {"answer 4700.00": {"text": "a", "ranks": [2, 1]}, "questions": []}))
    assert "DIFFERENT answer 4700.00 /ranks/0: 1 | 2" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="1 of 2"):
        same_answers.compare(one, record("three", {"questions": []}))


def test_a_sentence_shown_otherwise_is_the_same_reading():
    quote = {"sid": "S8", "text": "am 27. Oktober 2025 4).", "section_title": "Tarif"}
    stored = {"status": "documented", "changes": [{"gid": "G1", "matched": ["Tarif"], "reasons": [quote]}]}
    served = {**stored, "changes": [{**stored["changes"][0], "reasons": [{**quote, "shown": "am 27. Oktober 2025).", "shown_title": "Tarif"}]}]}
    assert same_answers._stored_reading(stored) == (stored, 0)
    assert same_answers._stored_reading(served) == (stored, 1)


def test_only_the_reading_and_the_names_of_a_request_are_left_out():
    answer = {"answer_id": "ea-1", "cards": [{"approval": "Z01"}], "search": {"state": "ermittelt"}}
    assert same_answers._without(answer, same_answers.LEFT_OUT["answer"]) == {"cards": [{"approval": "Z01"}], "search": {"state": "ermittelt"}}
    listed = {"job_id": "x", "summary": {"reading": {}, "index": {"revision": 1}}}
    assert same_answers._without(listed, same_answers.LEFT_OUT["comparison"]) == {"summary": {"index": {"revision": 1}}}
    for away in ("http://example.org", "https://127.0.0.1.example.org"):
        with pytest.raises(SystemExit, match="only an API on this machine"):
            same_answers._open(away)


def test_the_first_pass_is_loaded_once_and_only_into_a_store_that_is_there(tmp_path, monkeypatch):
    reading = sr.Reading(f"{JULY}/s2.4", "k", rr.MODEL_ID, rr.PROMPT_VERSION, "read", offered=("G1",), review={"struck": [], "calls": 1, "cost_usd": 0.01})
    kept = {"identity": rr.identity(), "readings": [reading.to_json(), dataclasses.replace(reading, cache_key="u", status="failed", offered=("G2",)).to_json()]}
    file, store = tmp_path / "first.json", tmp_path / "store.db"
    file.write_text(json.dumps(kept), encoding="utf-8")
    monkeypatch.setattr(load_first_pass, "FIRST_PASS", file)
    with pytest.raises(SystemExit, match="no store"):
        load_first_pass.load(store)
    assert not store.exists()
    sqlite3.connect(store).close()
    with pytest.raises(SystemExit, match="unread"):
        load_first_pass.load(store)
    kept["readings"] = [reading.to_json()]
    file.write_text(json.dumps(kept), encoding="utf-8")
    assert load_first_pass.load(store) == (1, 0)
    assert load_first_pass.load(store) == (0, 1)
    file.write_text(json.dumps(kept | {"identity": {"model": "another"}}), encoding="utf-8")
    with pytest.raises(SystemExit, match="another model"):
        load_first_pass.load(store)


def test_first_pass_refuses_a_trial_answer_under_the_same_key(tmp_path, monkeypatch):
    reading = sr.Reading(f"{JULY}/s2.4", "k", rr.MODEL_ID, rr.PROMPT_VERSION, "read", offered=("G1",), review={"struck": [], "calls": 1, "cost_usd": 0.01})
    file, store = tmp_path / "first.json", tmp_path / "store.db"
    sqlite3.connect(store).close()
    monkeypatch.setattr(load_first_pass, "FIRST_PASS", file)
    file.write_text(json.dumps({"identity": rr.identity(), "readings": [reading.to_json()]}))
    load_first_pass.load(store)
    other = dataclasses.replace(reading, links=(sr.Link("G1", (), ("S1",)),))
    file.write_text(json.dumps({"identity": rr.identity(), "readings": [other.to_json()]}))
    with pytest.raises(SystemExit, match="different reading"):
        load_first_pass.load(store)


def test_each_program_says_how_it_is_called():
    for name in ("same_answers", "load_first_pass", "demo_passages"):
        done = subprocess.run([sys.executable, HERE / f"{name}.py"], capture_output=True, text=True, env=os.environ, check=False)
        assert done.returncode == 1 and f"python {name}.py" in done.stderr


def test_one_import_tells_what_it_was():
    steps = [{"step": "reading", "status": "done", "seconds": 31.0, "counts": {"pairs": 2}, "detail": None}]
    job = {"job_id": "j", "edition": "2026-07-01", "status": "done", "steps": steps, "report": {"model_calls": 3, "reader_cost_usd": 0.02}}
    rows = [
        {"section": "2.1", "status": "read", "prompt_tokens": 10, "output_tokens": 4},
        {"section": "2.4", "status": "failed", "prompt_tokens": 20, "output_tokens": 5},
    ]
    view = {"comparison": {"comparison_key": "k", "job_id": "j", "summary": {"reading": {"model": "m", "readings": rows}}}, "reading_judged": False}
    found = one_import.facts(job, view, 60.04)
    assert (found["seconds"], found["model_calls"], found["reader_cost_usd"], found["from_this_import"]) == (60.0, 3, 0.02, True)
    assert (found["readings"], found["unread"], found["tokens_in"], found["tokens_out"]) == (2, ["2.4"], 30, 9)
    failed = one_import.facts({**job, "job_id": "other", "status": "failed", "report": None}, view, 1.0)
    assert (failed["status"], failed["model_calls"], failed["from_this_import"]) == ("failed", None, False)
