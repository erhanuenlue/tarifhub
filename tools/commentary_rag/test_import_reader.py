"""Offline test of the reviewed reader in the edition import (import_reader.py, edition_import.py).

The same real steps as test_edition_import.py, whose installation it takes; Claude is a stand-in
that answers in the asked form. No request leaves the test.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import edition_import
import import_reader
import product_index
import reviewed_reader as rr
from analyst_store import Store
from import_reader import LOCAL, REVIEWED, Chosen
from test_change_brief import JUL
from test_edition_import import installation, payloads, reader  # noqa: F401 - the fixture

ENV = {"TARIFHUB_ANALYST_LIMIT_USD": "25", "ANTHROPIC_API_KEY": "a stand-in, no key"}


class StandIn:
    """Claude's place: the reader calls S1 a reason of every change it is asked about and the
    critic keeps it for ``kept`` alone. ``broken`` answers no request from the given one on."""

    def __init__(self, kept: str = "1368.00", broken: int | None = None, unreadable: str = "") -> None:
        self.kept, self.broken, self.unreadable = kept, broken, unreadable
        self.asked: list[str] = []
        self.spent_usd = 0.0
        self.lock = threading.Lock()

    def ask(self, role: str, text: str, schema: dict, sid: str, attempt: int) -> rr.Answer:
        """One answer in the asked form, as reviewed_reader.Claude.ask brings it."""
        with self.lock:
            self.asked.append(role)
            if self.broken is not None and len(self.asked) > self.broken:
                raise rr.Unavailable("APITimeoutError", "words of the provider")
            self.spent_usd += 0.01
        change = re.search(r"^BETRIFFT: .*$", text, re.M)[0]
        if self.unreadable and self.unreadable in change:
            return rr.Answer("{", "max_tokens", 100, 10, 0.1)
        if role == "reader":
            body = {
                s: {"gilt_fuer": "x", "grund": s == "S1", "aenderung": s == "S1"}
                for s in schema["required"]
            }
        else:
            verdict = "bleibt" if self.kept in change else "weg"
            body = {"gilt_fuer": "x", "trifft_zu": "ja", "erklaert_warum": "ja", "urteil": verdict}
        return rr.Answer(json.dumps(body), "end_turn", 1000, 100, 0.1)


@pytest.fixture()
def place(installation):  # noqa: F811 - the fixture imported above
    env = installation
    store = Store(f"sqlite:///{env['tmp'] / 'store.db'}")
    index = product_index.open_index(f"sqlite:///{env['tmp'] / 'index.db'}", env["e5"])

    def run(chosen: Chosen = Chosen()) -> tuple[dict, dict]:
        job = store.start_job(JUL)
        report = edition_import.run(
            job,
            date.fromisoformat(JUL),
            manifest=env["manifest"],
            db_url=env["db_url"],
            store=store,
            index=index,
            reader=reader,
            model=import_reader.KEY_MODEL,
            payloads=payloads,
            chosen=chosen,
        )
        return report, store.job(job)

    run.store = store
    yield run
    index.close()
    store.close()


def content(store: Store, key: str) -> str:
    """A stored comparison without the job and the time that wrote it."""
    row = {k: v for k, v in store.comparison(key).items() if k not in ("job_id", "created_at")}
    return json.dumps(
        [row, store.positions(key), store.briefs(key)], sort_keys=True, ensure_ascii=False
    )


def test_the_decision_lands_switched_off():
    assert json.loads(import_reader.SETTINGS.read_text("utf-8"))["decision"] == LOCAL
    assert import_reader.chosen(ENV, claude_ready=True) == Chosen(LOCAL)


@pytest.mark.parametrize("ready", [True, False])
def test_claude_reads_only_where_the_answers_come_from_claude(ready):
    got = import_reader.chosen({**ENV, import_reader.SWITCH: REVIEWED}, claude_ready=ready, client=object())
    assert got.decision == REVIEWED and (got.claude is not None) is ready
    assert not ready or got.claude.limit_usd == 25.0


def test_an_unknown_reader_is_refused():
    with pytest.raises(ValueError, match="unknown reader bigger"):
        import_reader.chosen({import_reader.SWITCH: "bigger"}, claude_ready=False)


def test_the_key_model_is_the_import_s_default_reader(monkeypatch):
    monkeypatch.delenv("TARIFHUB_ANALYST_LOCAL_MODEL", raising=False)
    assert import_reader.KEY_MODEL == analyst_api._reader().model_id


def test_the_reviewed_reading_takes_the_place_of_the_local_one_under_the_same_key(place):
    store = place.store
    before, _ = place()
    key = before["comparison_key"]
    local, briefs = content(store, key), store.briefs(key)
    claude = StandIn()
    report, job = place(Chosen(REVIEWED, claude))
    assert report["comparison_key"] == key and job["status"] == "done"
    summary = store.comparison(key)["summary"]
    assert summary["reading"]["reader"] == rr.identity()
    assert summary["reading"]["model"] == summary["derivation"]["model"] == rr.MODEL_ID
    rows = {r["code"]: r["reason_status"] for r in store.positions(key)}
    assert rows["1368.00"] == "documented" and rows["4700.00"] != "documented"
    assert store.brief(key, "1368.00")["reason"]["reader"] == REVIEWED
    # what the approvals judged, the position's own brief, is the same: only its reading is new
    assert list(store.briefs(key)) == list(briefs)
    for code, old in briefs.items():
        new = store.brief(key, code)
        assert {k: v for k, v in new.items() if k != "reason"} == {
            k: v for k, v in old.items() if k != "reason"
        }
    # every call is booked with its price, one row per section and change
    booked = store.calls(job["job_id"])
    assert len(booked) == len({c["call_id"] for c in booked}) == len(
        [r for r in claude.asked if r == "reader"]
    )
    assert round(sum(c["cost_usd"] for c in booked), 6) > 0
    # what the import shows of itself counts every request, the critic's too, and names the price
    shown = edition_import.public_job(job)["report"]
    assert shown["model_calls"] == len(claude.asked) > len(booked)
    assert shown["reader_cost_usd"] == round(claude.spent_usd, 6)
    # the same import again asks nothing and writes nothing
    after = content(store, key)
    again = StandIn()
    _, job = place(Chosen(REVIEWED, again))
    assert again.asked == [] and job["status"] == "done" and content(store, key) == after
    # and back: the local reading is built from its stored answers, as it was
    place()
    assert content(store, key) == local


def test_the_local_route_keeps_what_claude_has_read_and_reads_nothing(place, monkeypatch):
    report, _ = place(Chosen(REVIEWED, StandIn()))
    was = content(place.store, report["comparison_key"])
    monkeypatch.setattr(edition_import.section_reader, "read_section", None)  # a call would fail
    _, job = place(Chosen(REVIEWED))
    assert job["status"] == "done" and content(place.store, report["comparison_key"]) == was


def test_without_claude_the_local_model_reads_and_the_comparison_says_so(place):
    report, _ = place(Chosen(REVIEWED))
    reading = place.store.comparison(report["comparison_key"])["summary"]["reading"]
    assert "reader" not in reading and reading["model"] == import_reader.KEY_MODEL


def test_no_answer_fails_the_job_by_a_code_and_touches_no_stored_comparison(place):
    before, _ = place()
    key = before["comparison_key"]
    was = content(place.store, key)
    broken = StandIn(broken=5)
    with pytest.raises(edition_import.ImportFailed):
        place(Chosen(REVIEWED, broken))
    job = place.store.job()
    assert job["status"] == "failed" and job["report"]["error"] == {
        "code": "reader_unavailable",
        "step": "reading",
    }
    assert "words of the provider" not in json.dumps(job)
    assert content(place.store, key) == was
    # the next import goes on with what has come
    kept = len(place.store.calls(job["job_id"]))
    whole = StandIn()
    _, job = place(Chosen(REVIEWED, whole))
    assert job["status"] == "done"
    fresh = StandIn()
    place()
    place(Chosen(REVIEWED, fresh))
    assert fresh.asked == [] and kept >= 1


def test_a_gap_never_replaces_a_whole_comparison(place):
    before, _ = place()
    key = before["comparison_key"]
    was = content(place.store, key)
    _, job = place(Chosen(REVIEWED, StandIn(unreadable="1368.00")))
    assert job["status"] == "partial" and content(place.store, key) == was
    _, job = place(Chosen(REVIEWED, StandIn()))
    assert job["status"] == "done"
    assert place.store.comparison(key)["summary"]["reading"]["reader"] == rr.identity()


def test_the_public_job_shows_the_pairs(place):
    _, job = place(Chosen(REVIEWED, StandIn()))
    step = next(s for s in edition_import.public_job(job)["steps"] if s["step"] == "reading")
    assert step["counts"]["pairs"] >= 2 and step["counts"]["failed"] == []


def test_an_unexpected_error_asks_nothing_more(place, monkeypatch):
    asked = []

    def read_pair(section, change, ask):
        asked.append(change)
        if change != "G0":
            time.sleep(0.02)  # the others take as long as an answer takes, so that the end reaches them
        raise RuntimeError("a program error")

    monkeypatch.setattr(rr, "cache_key", lambda section, change: f"{section}/{change}")
    monkeypatch.setattr(rr, "read_pair", read_pair)
    pairs = [("s", f"G{n}") for n in range(500)]
    with pytest.raises(RuntimeError):
        edition_import._read_reviewed(pairs, StandIn(), place.store, "job", lambda *_: None)
    assert len(asked) < len(pairs)
