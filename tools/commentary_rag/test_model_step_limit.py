"""One limit per route across the comparison page's run and the product page's model steps.

The comparison page's loop (``evidence_agent.run_case``) books its calls in the route's product
ledger; the product page's model steps (the agent's search, the model's order) book theirs in
ledgers of their own beside it. These tests run the API in-process over the fixture repository of
``test_change_brief`` and replace the loop by a stand-in that sends nothing: they read what the
loop is given and which step reservations fit while it runs and after it. Expected amounts are
worked by hand from ``pricing.json`` (USD 4 per million input tokens, 8 per million for an hour's
cache write, 20 per million output tokens, times 1.1 for US inference).
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import evidence_agent
import generation
from test_analyst_api import api  # noqa: F401 - the shared fixture
from test_change_brief import JAN, JUL
from test_change_brief import env  # noqa: F401 - the shared repository fixture

STEP = 0.25  # what the product page's agent search has committed before the run


@pytest.fixture()
def claude(monkeypatch, tmp_path):
    """The Claude route with a limit of USD 10 and no judge keys; no request may leave."""
    monkeypatch.setenv("TARIFHUB_ANALYST_PROVIDER", "claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-secret")
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "10")
    for name in ("OPENAI_API_KEY", "TYPESAFE_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    books = tmp_path / "runs" / "books"
    books.mkdir(parents=True)
    (books / "analyst-claude-agent-search-ledger.jsonl").write_text(
        json.dumps({"event": "books", "limit_usd": 10.0}) + "\n"
        + json.dumps({"event": "reserve", "run": "as-1", "step": 1, "reserved_usd": 0.7}) + "\n"
        + json.dumps({"event": "settle", "run": "as-1", "step": 1, "cost_usd": STEP, "basis": "usage",
                      "usage": None}) + "\n", encoding="utf-8")
    return books


def test_the_comparison_run_holds_its_worst_case_where_the_model_steps_see_it(api, claude, monkeypatch):  # noqa: F811 - the fixture imported above
    seen: dict = {}

    def loop(task, **kwargs):
        seen["rest"] = kwargs["matrix_rest_usd"]
        order = analyst_api._step_books(kwargs["product"], "claude", "evidence-order")
        # during the run: the step's 0.25 and the run's worst case, three calls at the 80,000
        # token cap (88,000 input tokens at USD 8 and 32,000 output tokens at USD 20 per
        # million, times 1.1: USD 1.4784 each, USD 4.4352 in all), leave less than 5.5
        seen["during"] = order.reserve("eo-during", 1, 5.5)
        raise ValueError("the stand-in sends nothing")

    monkeypatch.setattr(analyst_api.evidence_agent, "run_case", loop)
    refused = api.post("/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL})
    assert refused.status_code == 409
    # the loop's admission holds the model steps' commitments back beside its own worst case
    assert seen == {"rest": STEP, "during": False}
    # after the run its hold is given back: the same reservation fits beside the step's 0.25
    product = analyst_api._provider()[3]
    assert analyst_api._step_books(product, "claude", "evidence-order").reserve("eo-after", 1, 5.5)


def test_without_model_steps_the_comparison_run_is_admitted_as_before(api, claude, monkeypatch):  # noqa: F811 - the fixture imported above
    (claude / "analyst-claude-agent-search-ledger.jsonl").unlink()
    seen: list[float] = []

    def loop(task, **kwargs):
        seen.append(kwargs["matrix_rest_usd"])
        raise ValueError("the stand-in sends nothing")

    monkeypatch.setattr(analyst_api.evidence_agent, "run_case", loop)
    api.post("/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL})
    assert seen == [0.0]
    hold = claude / "analyst-claude-comparison-hold-ledger.jsonl"
    events = [json.loads(line) for line in hold.read_text(encoding="utf-8").splitlines()]
    # the hold is booked and given back: it commits nothing once the run has ended
    assert [e["event"] for e in events] == ["reserve", "settle"]
    assert (events[0]["reserved_usd"], events[1]["cost_usd"]) == (4.4352, 0.0)
    # the route's limit is recorded once, beside its books
    record = json.loads((claude / "analyst-claude-limit.json").read_text(encoding="utf-8"))
    assert (record["event"], record["limit_usd"]) == ("route", 10.0)


ASKED = {"positions": ["4700.00"], "from": JAN, "to": JUL}


def books_of(folder: Path) -> dict[str, bytes]:
    """The route's books as they stand, lock files left out (they hold no amount)."""
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if not p.name.endswith(".lock")}


def test_after_a_restart_with_a_raised_limit_no_step_reserves_beside_books_kept_under_the_old_one(api, claude, monkeypatch):  # noqa: F811 - the fixture imported above
    """Recheck point 1: the route's books were opened under USD 10 (the agent search's ledger
    says so); a restart under USD 11 must not let the ordering, whose ledger is new, reserve
    beside them."""
    before = books_of(claude)
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "11")
    raised = analyst_api._provider()[3]
    assert not analyst_api._step_books(raised, "claude", "evidence-order").reserve("eo-raised", 1, 1.0)
    assert books_of(claude) == before  # refused, and nothing written
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "10")
    kept = analyst_api._provider()[3]
    assert analyst_api._step_books(kept, "claude", "evidence-order").reserve("eo-kept", 1, 1.0)


def test_a_comparison_refused_under_a_wrong_limit_leaves_the_route_open_under_the_right_one(api, claude, monkeypatch):  # noqa: F811 - the fixture imported above
    """Recheck point 2: the route's product ledger is pinned at USD 10. A comparison started
    under a wrong limit (USD 50) is refused before its loop and writes nothing; started again
    under USD 10 it runs, holding the agent search's 0.25 back."""
    ledger = claude / "analyst-claude-ledger.jsonl"
    ledger.write_text(json.dumps({"event": "books", "ledger": ledger.name, "budget_usd": 10.0,
                                  "time_budget_s": 600}) + "\n", encoding="utf-8")
    seen: list[tuple[float, float]] = []

    def loop(task, **kwargs):
        seen.append((kwargs["product"].limit_usd, kwargs["matrix_rest_usd"]))
        raise ValueError("the stand-in sends nothing")

    monkeypatch.setattr(analyst_api.evidence_agent, "run_case", loop)
    before = books_of(claude)
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "50")
    wrong = api.post("/api/v1/agent-runs", json=ASKED)
    after_wrong = books_of(claude)
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "10")
    right = api.post("/api/v1/agent-runs", json=ASKED)
    assert (right.status_code, right.json()["detail"]) == (409, "the stand-in sends nothing")
    assert seen == [(10.0, STEP)]  # only the run under the right limit reached its loop
    assert (wrong.status_code, wrong.json()["title"]) == (409, "Lauf verweigert")
    assert wrong.json()["detail"] == "Kostengrenze geändert, die Kostenbücher gelten noch für die alte: kein weiterer Modellaufruf."
    assert after_wrong == before


def test_on_the_free_route_the_comparison_reads_the_step_ledgers_only_once_a_step_has_written(tmp_path, monkeypatch):
    """Recheck point 3: on the local route a step opens its new ledger and has not yet written
    its line when a comparison starts; the comparison must wait for the step, not read the
    empty ledger and refuse."""
    free = generation.Pricing(input=0, output=0, cache_write_5m=0, cache_write_1h=0, cache_read=0,
                              source="local inference, no charge", retrieved="2026-12-20")
    books = evidence_agent.ProductBooks(ledger=tmp_path / "analyst-local-ledger.jsonl", limit_usd=0.0, pricing=free)
    config = generation.Config(model="qwen3:4b-instruct-2507-q4_K_M")
    ledger = tmp_path / "analyst-local-agent-search-ledger.jsonl"
    opened = threading.Event()
    real_open = Path.open

    def slow_open(self, mode="r", *args, **kwargs):  # the ledger exists before its line is written
        handle = real_open(self, mode, *args, **kwargs)
        if self == ledger and "a" in mode:
            opened.set()
            time.sleep(0.3)
        return handle

    monkeypatch.setattr(Path, "open", slow_open)
    step = threading.Thread(target=lambda: analyst_api._step_books(books, "local", "agent-search").reserve("as-1", 1, 0.0))
    step.start()
    assert opened.wait(5)
    seen: dict = {}
    try:
        with analyst_api._comparison_hold(books, "local", "c1", config) as steps:
            seen["steps"] = steps
    except ValueError as exc:
        seen["refused"] = str(exc)
    step.join(5)
    assert seen == {"steps": 0.0}


@pytest.mark.parametrize("cause", ["lock", "ledger", "folder"])
def test_a_comparison_whose_books_cannot_be_written_is_refused_before_anything_is_sent(
    api, claude, monkeypatch, caplog, cause,  # noqa: F811 - the fixture imported above
):
    """The reader gets the sentence of the product page, the server's log the cause."""
    asked: list[str] = []
    monkeypatch.setattr(analyst_api.evidence_agent, "run_case", lambda task, **_: asked.append(task.case_id))
    before = books_of(claude)
    if cause == "lock":
        (claude / "analyst-claude-model-steps.lock").mkdir()
    elif cause == "ledger":
        def full(path, event):
            raise OSError(28, "No space left on device")
        monkeypatch.setattr(analyst_api.agent_search, "_append", full)
    else:  # the folder the books are configured in is a file
        (claude.parent / "a-file").write_text("")
        monkeypatch.setenv("TARIFHUB_ANALYST_BOOKS", str(claude.parent / "a-file"))
    with caplog.at_level("WARNING", logger="uvicorn.error"):
        refused = api.post("/api/v1/agent-runs", json=ASKED)
    assert (refused.status_code, refused.json()["title"]) == (409, "Lauf verweigert")
    assert refused.json()["detail"] == "Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf."
    assert "books_unwritable: the route's books cannot be written" in caplog.text
    assert asked == []
    assert {k: v for k, v in books_of(claude).items() if k in before} == before


@pytest.mark.parametrize("damage", [
    '{"event": "reserve", "run": "as-1", "st', '{"event": "settle", "run": "as-1", "step": 1}', '{"event": "other"}', "",
], ids=["cut", "no amount", "unknown", "emptied"])
def test_a_comparison_whose_books_are_damaged_is_refused_in_the_words_of_the_product_page(
    api, claude, monkeypatch, damage,  # noqa: F811 - the fixture imported above
):
    monkeypatch.setattr(analyst_api.evidence_agent, "run_case", lambda *_, **__: pytest.fail("nothing may be sent"))
    (claude / "analyst-claude-agent-search-ledger.jsonl").write_text(damage + "\n")
    refused = api.post("/api/v1/agent-runs", json=ASKED)
    assert (refused.status_code, refused.json()["detail"]) == (409, "Kostenbücher nicht lesbar: kein weiterer Modellaufruf.")


def test_a_comparison_that_has_its_answer_keeps_it_when_its_hold_cannot_be_given_back(api, claude, monkeypatch, caplog):  # noqa: F811 - the fixture imported above
    """The hold stays booked, the higher amount, and the server's log says so."""
    product = analyst_api._provider()[3]
    write = analyst_api.agent_search._append

    def full(path, event):
        if event["event"] == "settle":
            raise OSError(28, "No space left on device")
        write(path, event)

    monkeypatch.setattr(analyst_api.agent_search, "_append", full)
    config = generation.Config(model="claude-opus-5-5")
    with caplog.at_level("WARNING", logger="uvicorn.error"):
        with analyst_api._comparison_hold(product, "claude", "c1", config):
            answer = "paid"
    assert answer == "paid"
    assert analyst_api._route(product, "claude").committed(["comparison-hold"]) == 4.4352
    assert "c1" in caplog.text and "4.4352" in caplog.text
    # once the books can be written the hold is given back: else it would narrow the limit for good
    monkeypatch.setattr(analyst_api.agent_search, "_append", write)
    assert analyst_api._route(product, "claude").committed(["comparison-hold"]) == 0.0
    assert [e["event"] for e in map(json.loads, (claude / "analyst-claude-comparison-hold-ledger.jsonl").read_text().splitlines())] == ["reserve", "settle"]


def _older(ledger, hours, **more):
    """The one line of the hold as if it had been booked so many hours ago."""
    (line,) = map(json.loads, ledger.read_text().splitlines())
    line = {**line, "at": (datetime.fromisoformat(line["at"]) - timedelta(hours=hours)).isoformat(), **more}
    ledger.write_text(json.dumps({k: v for k, v in line.items() if v is not None}) + "\n")


@pytest.mark.parametrize(("hours", "whose", "held"), [
    (0, "ended", 4.4352), (1, "ended", 0.0), (1, "unknown", 0.0), (1, "own", 0.0), (1, "running", 4.4352),
    (25, "running", 0.0),
])
def test_a_hold_whose_service_ended_is_given_back_once_no_attempt_can_still_run(  # noqa: PLR0913 - one row per process
    api, claude, monkeypatch, hours, whose, held,  # noqa: F811 - the fixture imported above
):
    """A new process knows nothing of it. One that another process still runs stays, for a day: by then its number may be another program's;
    a line of before 29 December names no process; and a restarted service may get the number of the ended one."""
    product = analyst_api._provider()[3]
    monkeypatch.setattr(analyst_api, "_NOT_GIVEN_BACK", set())
    config = generation.Config(model="claude-opus-5-5")
    entered = analyst_api._comparison_hold(product, "claude", "c1", config)
    entered.__enter__()  # and the process ends here
    monkeypatch.setattr(analyst_api, "_RUNNING_HOLDS", set(), raising=False)
    over = subprocess.Popen([sys.executable, "-c", ""])
    over.wait()
    process = {"ended": over.pid, "unknown": None, "own": os.getpid(), "running": os.getppid()}[whose]
    _older(claude / "analyst-claude-comparison-hold-ledger.jsonl", hours, pid=process)
    assert analyst_api._route(product, "claude").committed(["comparison-hold"]) == held


def test_a_hold_of_a_run_that_still_runs_stays_when_the_clock_jumps(api, claude):  # noqa: F811 - the fixture imported above
    """The Mac slept for an hour, or its clock was set: the run's own time stood still meanwhile."""
    product = analyst_api._provider()[3]
    ledger = claude / "analyst-claude-comparison-hold-ledger.jsonl"
    with analyst_api._comparison_hold(product, "claude", "c1", generation.Config(model="claude-opus-5-5")):
        _older(ledger, 1)
        assert analyst_api._route(product, "claude").committed(["comparison-hold"]) == 4.4352
    assert [e["event"] for e in map(json.loads, ledger.read_text().splitlines())] == ["reserve", "settle"]
    assert analyst_api._route(product, "claude").committed(["comparison-hold"]) == 0.0


def _waiting_holds(product, monkeypatch, *cases):
    """Holds of ended runs that could not be given back, and the list of every take of the route's lock."""
    kept = analyst_api._route(product, "claude")
    for case in cases:
        kept.hold("comparison-hold", case, 0, 0.5, [])
    monkeypatch.setattr(analyst_api, "_NOT_GIVEN_BACK", {(kept.ledgers["comparison-hold"], case) for case in cases})
    taken, take = [], analyst_api.agent_search._locked
    monkeypatch.setattr(analyst_api.agent_search, "_locked", lambda lock: taken.append(lock) or take(lock))
    return kept, taken


def test_holds_that_wait_to_be_given_back_cost_a_question_one_wait_for_the_books_in_all(api, claude, monkeypatch):  # noqa: F811 - the fixture imported above
    kept, taken = _waiting_holds(analyst_api._provider()[3], monkeypatch, "c1", "c2", "c3", "c4")
    monkeypatch.setattr(analyst_api.agent_search, "LOCK_WAIT_S", 0.05)
    with kept.lock.open("a") as other:
        fcntl.flock(other.fileno(), fcntl.LOCK_EX)  # another process holds the books
        refused = api.post("/api/v1/agent-runs", json=ASKED)
        assert refused.json()["detail"] == "Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf."
    assert taken == [kept.lock]
    # all four are given back where the next reading takes the lock anyway
    assert analyst_api._route(analyst_api._provider()[3], "claude").committed(["comparison-hold"]) == 0.0
    assert taken == [kept.lock] * 2


def test_two_runs_at_once_give_a_waiting_hold_back_once(api, claude, monkeypatch):  # noqa: F811 - the fixture imported above
    product = analyst_api._provider()[3]
    _waiting_holds(product, monkeypatch, "c1")
    both, take = threading.Barrier(2, timeout=10), analyst_api.agent_search._locked

    def together(lock):  # both have seen the open hold before either takes the lock
        with contextlib.suppress(threading.BrokenBarrierError):
            both.wait()
            both.abort()
        return take(lock)

    monkeypatch.setattr(analyst_api.agent_search, "_locked", together)
    runs = [threading.Thread(target=lambda: analyst_api._route(product, "claude").committed(["comparison-hold"])) for _ in range(2)]
    for run in runs:
        run.start()
    for run in runs:
        run.join()
    ledger = (claude / "analyst-claude-comparison-hold-ledger.jsonl").read_text().splitlines()
    assert [e["event"] for e in map(json.loads, ledger)] == ["reserve", "settle"]


def test_a_run_that_ends_while_another_reads_the_open_holds_does_not_stop_it(api, claude, monkeypatch):  # noqa: F811 - the fixture imported above
    product = analyst_api._provider()[3]
    holds: set = set()

    class Elsewhere:
        """The books of another route: while they are compared, one more run ends without giving its hold back."""

        def __eq__(self, other):
            holds.add((claude, f"later-{len(holds)}"))
            return False

        __hash__ = object.__hash__

    holds |= {(Elsewhere(), "c1"), (Elsewhere(), "c2")}
    monkeypatch.setattr(analyst_api, "_NOT_GIVEN_BACK", holds)
    assert analyst_api._route(product, "claude").committed(["comparison-hold"]) == 0.0


def test_books_that_carry_two_limits_admit_nothing_under_either(api, claude, monkeypatch):  # noqa: F811 - the fixture imported above
    """The route's record says USD 10, the ordering's ledger (opened before the record) says 11:
    neither limit admits a reservation, and the books stay as they are."""
    (claude / "analyst-claude-limit.json").write_text(json.dumps({"event": "route", "limit_usd": 10.0}) + "\n")
    (claude / "analyst-claude-evidence-order-ledger.jsonl").write_text(json.dumps({"event": "books", "limit_usd": 11.0}) + "\n")
    before = books_of(claude)
    for limit in ("10", "11"):
        monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", limit)
        product = analyst_api._provider()[3]
        assert not analyst_api._step_books(product, "claude", "agent-search").reserve(f"as-{limit}", 1, 0.1)
    assert books_of(claude) == before
