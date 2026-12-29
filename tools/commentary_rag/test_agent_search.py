"""The agent's search decision for the evidence answer (agent_search.py), offline.

The model is a scripted stand-in behind the ``send`` port, the index a stand-in behind ``rank``:
these tests read what the run returns (ids, ranks, counters, usage, fixed codes) and what it
writes to its ledger, never its internals. Expected costs are worked by hand from the prices of
``PRICING`` (USD 4 per million input tokens, 20 per million output tokens).
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import resource
import sys
import threading
import time
from pathlib import Path

import anthropic
import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import agent_search
import evidence_agent
import generation

PRICING = generation.Pricing(
    input=4.0, output=20.0, cache_write_5m=5.0, cache_write_1h=8.0, cache_read=0.2,
    source="test prices", retrieved="2026-12-20",
)
FREE = generation.Pricing(
    input=0, output=0, cache_write_5m=0, cache_write_1h=0, cache_read=0, source="local", retrieved="2026-12-20",
)
FALSE = "Die Position 1368.00 kostet ab sofort 99.9 TP und gilt rückwirkend ab 1. Januar 2020."
EDITION = "2026-07-01"
QUESTION = "Was hat sich zum 1. Juli 2026 bei der Position 1368.00 geändert?"


def record(pid: str) -> dict:
    return {
        "passage_id": pid, "edition": EDITION, "page": 4, "page_label": "4", "section": "2.5",
        "section_title": "Titel", "document_title": "Kommentar", "text": f"Text der Passage {pid}.",
        "context": None, "text_sha256": "0" * 64, "document_sha256": "1" * 64,
    }


RECORDS = {pid: record(pid) for pid in (f"p{n}" for n in range(1, 30))}
INITIAL = ("p1", "p2", "p3")


def message(content: list[dict], stop: str, *, model: str = "claude-opus-5-5", usage: dict | None = None) -> str:
    return json.dumps({
        "id": "msg_test", "type": "message", "role": "assistant", "model": model, "content": content,
        "stop_reason": stop,
        "usage": usage or {"input_tokens": 1000, "output_tokens": 200, "cache_creation_input_tokens": 0,
                           "cache_read_input_tokens": 0},
    })


def tool_use(query: object, call: str = "toolu_1", **more) -> list[dict]:
    return [
        {"type": "thinking", "thinking": "", "signature": "sig"},
        {"type": "tool_use", "id": call, "name": "search_commentary", "input": {"query": query, **more}},
    ]


class Script:
    """The model's replies in order; every request body sent is kept."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.bodies: list[dict] = []

    def __call__(self, body: dict, timeout: float) -> agent_search.Reply:
        """The next scripted reply; the body is kept."""
        self.bodies.append(json.loads(json.dumps(body)))
        reply = self.replies.pop(0)
        return reply if isinstance(reply, agent_search.Reply) else agent_search.Reply(status=200, text=reply)


def ticking():
    now = [0.0]

    def clock() -> float:
        now[0] += 0.25
        return now[0]

    return clock


def counted(tokens: int | None = 1000):
    """The count port: the provider counts ``tokens`` input tokens (None: it cannot count)."""
    asked: list[dict] = []

    def count(body: dict, timeout: float) -> int | None:
        asked.append(json.loads(json.dumps(body)))
        return tokens

    count.asked = asked
    return count


def run(send, tmp_path, *,  # noqa: PLR0913 - the run's settings a test varies
        rank=None, shown=(), route="claude", pricing=PRICING, limit=100.0, budget_s=600.0, clock=None,
        count=None, books=None):
    settings = agent_search.Settings(
        route=route, model="claude-opus-5-5", effort="high" if route == "claude" else None,
        max_tokens=32_000, timeout_s=600.0, budget_s=budget_s,
    )
    return agent_search.run(
        run_id="as-0000000000000001", question=QUESTION, editions=(EDITION,), initial=INITIAL,
        records=RECORDS, rank=rank or (lambda query, editions: []), send=send, count=count or counted(),
        settings=settings, pricing=pricing,
        books=books or agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=limit),
        clock=clock or ticking(), shown=list(shown),
    )


def test_a_model_that_stops_at_once_searches_no_more_and_its_step_is_measured(tmp_path):
    send = Script(message([{"type": "text", "text": "FERTIG"}], "end_turn"))
    facts = run(send, tmp_path, shown=[("block1:Z03", frozenset({"p2"})), ("block1:Z09", frozenset({"p7"}))])
    assert (facts.searched_again, facts.model_searches, facts.allowed_searches) == (False, 0, 2)
    assert (facts.outcome, facts.outcome_text, facts.technical) == ("finished", "Modell hat die Suche beendet", False)
    (start,) = facts.searches
    assert (start.number, start.by, start.status, start.status_text) == (0, "Einfache Suche", "ranked", "ausgeführt")
    assert [(r.rank, r.passage_id) for r in start.ranks] == [(1, "p1"), (2, "p2"), (3, "p3")]
    assert [(a.approval, a.found) for a in start.added] == [("block1:Z03", "alle Teile"), ("block1:Z09", "kein Teil")]
    (step,) = facts.steps
    assert (step.number, step.model, step.input_tokens, step.output_tokens, step.stop) == (1, "claude-opus-5-5", 1000, 200, "end_turn")
    assert (step.cost_usd, step.cost_basis) == (0.008, "usage")  # 1000 x 4 / 1e6 + 200 x 20 / 1e6
    assert facts.cost_usd == 0.008 and step.latency_ms >= 0
    (body,) = send.bodies  # the request shape of the existing Claude route
    assert body["model"] == "claude-opus-5-5" and body["max_tokens"] == 32_000
    assert body["thinking"] == {"type": "adaptive"} and body["output_config"] == {"effort": "high"}
    assert body["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True}
    (tool,) = body["tools"]
    assert tool["name"] == "search_commentary" and tool["strict"] is True
    assert tool["input_schema"]["required"] == ["query"] and tool["input_schema"]["additionalProperties"] is False
    assert QUESTION in body["messages"][0]["content"] and "p3" in body["messages"][0]["content"]


def test_each_search_of_the_model_is_run_by_code_and_reports_its_ranks_and_what_it_added(tmp_path):
    ranked = {"Auftragstaxe 4700.00": ["p5", "p2", "p9"], "Neugeborenen-Screening Tarif": ["p7", "p5", "p11"]}
    send = Script(
        message(tool_use("Auftragstaxe 4700.00"), "tool_use"),
        message(tool_use("Neugeborenen-Screening Tarif", "toolu_2"), "tool_use"),
    )
    shown = [("block1:Z03", frozenset({"p5"})), ("block1:Z09", frozenset({"p7", "p8"})), ("block1:Z11", frozenset({"p1"}))]
    facts = run(send, tmp_path, rank=lambda query, editions: ranked[query], shown=shown)
    assert (facts.searched_again, facts.model_searches, facts.outcome) == (True, 2, "searches_used")
    assert len(send.bodies) == 2  # the decision is complete after the last allowed search: no third call
    assert [(s.number, s.by, s.status) for s in facts.searches] == [(0, "Einfache Suche", "ranked"), (1, "Modell", "ranked"), (2, "Modell", "ranked")]
    assert [r.passage_id for r in facts.searches[1].ranks] == ["p5", "p2", "p9"]
    assert [[a.found for a in s.added] for s in facts.searches] == [
        ["kein Teil", "kein Teil", "alle Teile"],  # the simple search ranked p1 to p3
        ["alle Teile", "kein Teil", "kein Teil"],  # p5 is new; p2 was ranked before
        ["kein Teil", "einzelne Teile", "kein Teil"],  # p7 is new, p8 found by none; p5 was ranked before
    ]
    assert [(a.approval, a.found) for a in facts.after] == [("block1:Z03", "alle Teile"), ("block1:Z09", "einzelne Teile"), ("block1:Z11", "alle Teile")]
    second = send.bodies[1]["messages"]
    assert second[1] == {"role": "assistant", "content": tool_use("Auftragstaxe 4700.00")}  # exactly as returned
    (result,) = second[2]["content"]
    assert (result["type"], result["tool_use_id"], result["is_error"]) == ("tool_result", "toolu_1", False)
    assert "p5" in result["content"] and "p9" in result["content"]
    assert facts.cost_usd == 0.016 and [s.number for s in facts.steps] == [1, 2]


def test_false_tariff_sentences_the_model_writes_appear_in_no_fact_and_no_ledger_line(tmp_path):
    send = Script(
        message(tool_use(FALSE), "tool_use"),
        message(tool_use("1368.00", "toolu_2", seeking=FALSE), "tool_use"),
    )
    facts = run(send, tmp_path, rank=lambda query, editions: ["p4", "p5"], shown=[("block1:Z03", frozenset({"p4"}))])
    dumped = facts.model_dump_json() + (tmp_path / "ledger.jsonl").read_text(encoding="utf-8")
    for fragment in (FALSE, "99.9", "rückwirkend"):
        assert fragment not in dumped
    assert [(s.status, s.status_text) for s in facts.searches[1:]] == [
        ("ranked", "ausgeführt"), ("refused_arguments", "abgelehnt: Suchauftrag ungültig"),
    ]
    stop = Script(message([{"type": "text", "text": FALSE}], "end_turn"))
    ended = run(stop, tmp_path / "b")
    assert ended.outcome == "finished" and FALSE not in ended.model_dump_json()


def test_a_refused_search_uses_its_round_and_shows_only_its_fixed_status(tmp_path):
    send = Script(
        message(tool_use("1368.00", editions=["2020-01-01"]), "tool_use"),
        message(tool_use(" 1368.00 ", "toolu_2"), "tool_use"),
        message(tool_use("1368.00", "toolu_3"), "tool_use"),
    )
    facts = run(send, tmp_path, rank=lambda query, editions: ["p4"])
    assert [(s.status, s.status_text, s.ranks) for s in facts.searches[1:]] == [
        ("refused_editions", "abgelehnt: Fassung nicht gewählt", []),
        ("ranked", "ausgeführt", [agent_search.Rank(rank=1, passage_id="p4")]),
    ]
    assert facts.outcome == "searches_used" and len(send.bodies) == 2
    # two requests used both rounds; one of them ran
    assert (facts.searched_again, facts.model_searches, facts.model_requests) == (True, 1, 2)
    again = Script(message(tool_use("1368.00"), "tool_use"), message(tool_use("1368.00", "toolu_2"), "tool_use"))
    repeated = run(again, tmp_path / "b", rank=lambda query, editions: ["p4"])
    assert [s.status for s in repeated.searches[1:]] == ["ranked", "refused_repeat"]
    assert [[a.found for a in s.added] for s in repeated.searches] == [[], [], []]


def test_a_search_that_fails_is_a_status_and_its_contribution_is_not_determined(tmp_path):
    def broken(query, editions):
        raise RuntimeError(FALSE)

    send = Script(message(tool_use("1368.00"), "tool_use"), message([{"type": "text", "text": "FERTIG"}], "end_turn"))
    facts = run(send, tmp_path, rank=broken, shown=[("block1:Z03", frozenset({"p9"}))])
    assert (facts.searches[1].status, facts.searches[1].status_text) == ("tool_error", "Fehler: Suche nicht ausgeführt")
    assert [a.found for a in facts.searches[1].added] == ["nicht ermittelt"]
    assert facts.outcome == "finished" and FALSE not in facts.model_dump_json()


def test_a_search_that_failed_may_be_asked_for_again_and_used_up_a_request(tmp_path):
    """Audit of 22 December 2026, B8: a failed search ranked nothing, so the same words again are no
    repeat; a search that ran is still refused when it is asked for again."""
    asked: list[str] = []

    def failing(times: int):
        def rank(query, editions):
            asked.append(query)
            if len(asked) <= times:
                raise RuntimeError("the index is busy")
            return ["p4"]

        return rank

    def twice(folder: str, times: int):
        asked.clear()
        send = Script(message(tool_use("1368.00"), "tool_use"), message(tool_use("1368.00", "toolu_2"), "tool_use"))
        facts = run(send, tmp_path / folder, rank=failing(times))
        assert (facts.outcome, facts.model_requests, len(send.bodies)) == ("searches_used", 2, 2)
        return [s.status for s in facts.searches[1:]], list(asked)

    assert twice("once", 1) == (["tool_error", "ranked"], ["1368.00", "1368.00"])
    assert twice("both", 2) == (["tool_error", "tool_error"], ["1368.00", "1368.00"])
    assert twice("none", 0) == (["ranked", "refused_repeat"], ["1368.00"])


@pytest.mark.parametrize(
    ("reply", "outcome", "technical"),
    [
        (agent_search.Reply(status=None, text=None, failure="timeout"), "timeout", True),
        (agent_search.Reply(status=529, text=None, failure="http"), "provider_error", True),
        (agent_search.Reply(status=None, text=None, failure="connection"), "provider_error", True),
        (message([{"type": "text", "text": FALSE}], "max_tokens"), "incomplete", False),
        (message([{"type": "text", "text": FALSE}], "refusal"), "refused_by_model", False),
        (message([{"type": "text", "text": FALSE}], "end_turn", model="claude-opus-5"), "model_mismatch", True),
        ("not json " + FALSE, "protocol_error", False),
        (message([{"type": "tool_use", "id": "t", "name": "other_tool", "input": {"query": FALSE}}], "tool_use"), "protocol_error", False),
    ],
)
def test_each_failure_ends_the_run_with_its_fixed_outcome_and_no_provider_text(tmp_path, reply, outcome, technical):
    facts = run(Script(reply), tmp_path)
    assert (facts.outcome, facts.outcome_text, facts.technical) == (outcome, agent_search.OUTCOMES[outcome], technical)
    assert FALSE not in facts.model_dump_json() and facts.model_searches == 0
    (step,) = facts.steps
    if isinstance(reply, agent_search.Reply):  # nothing came back: no tokens, no cost
        assert (step.input_tokens, step.cost_usd, step.cost_basis, step.stop) == (None, None, "nicht messbar", "none")


@pytest.mark.parametrize("reply", [
    message([{"type": "text", "text": "FERTIG"}], "end_turn", model="claude-opus-5"),
    agent_search.Reply(status=None, text=None, failure="timeout"),
    agent_search.Reply(status=None, text=None, failure="connection"),
    agent_search.Reply(status=529, text=None, failure="http"),
])
def test_a_sent_call_whose_cost_is_unknown_keeps_its_reservation(tmp_path, reply):
    facts = run(Script(reply), tmp_path)
    assert (facts.steps[0].cost_usd, facts.steps[0].cost_basis) == (None, "nicht messbar")
    assert (facts.cost_usd, facts.cost_complete) == (0.0, False)
    # reserved at its count: 1,000 counted input tokens plus the 10 % margin (1,100) at USD 8 per
    # million and 32,000 output tokens at USD 20 per million, times 1.1: USD 0.71368
    assert agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=100.0).committed() == 0.71368


def test_a_call_not_sent_after_its_count_frees_its_reservation(tmp_path):
    def late(body: dict, timeout: float) -> int:  # the count takes the rest of the run's time
        clock[0] += 1000.0
        return 1000

    clock = [0.0]

    def tick() -> float:
        clock[0] += 0.25
        return clock[0]

    send = Script()
    facts = run(send, tmp_path, count=late, clock=tick)
    assert (facts.outcome, send.bodies) == ("timeout", [])
    assert agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=100.0).committed() == 0.0


def test_the_total_cost_is_complete_only_when_every_sent_step_was_measured(tmp_path):
    send = Script(message(tool_use("Auftragstaxe"), "tool_use"), agent_search.Reply(status=None, text=None, failure="timeout"))
    facts = run(send, tmp_path, rank=lambda query, editions: ["p4"])
    # the first step: 1,000 input tokens at USD 4 and 200 output tokens at USD 20 per million
    assert [s.cost_usd for s in facts.steps] == [0.008, None]
    assert (facts.cost_usd, facts.cost_complete) == (0.008, False)
    done = run(Script(message([{"type": "text", "text": "FERTIG"}], "end_turn")), tmp_path / "b")
    assert (done.cost_usd, done.cost_complete) == (0.008, True)


def test_a_local_call_costs_nothing_whether_or_not_it_is_answered(tmp_path):
    lost = agent_search.Reply(status=None, text=None, failure="timeout")
    facts = run(Script(lost), tmp_path, route="local", pricing=FREE)
    assert (facts.steps[0].cost_usd, facts.steps[0].cost_basis) == (0.0, "lokal, keine Kosten")
    assert (facts.cost_usd, facts.cost_complete) == (0.0, True)


def test_a_ledger_keeps_the_limit_it_was_pinned_with(tmp_path):
    first = agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=10.0)
    assert first.reserve("as-1", 1, 1.0)
    raised = agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=11.0)
    assert not raised.reserve("as-2", 1, 1.0)
    assert agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=10.0).reserve("as-3", 1, 1.0)
    first_line = json.loads((tmp_path / "ledger.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert (first_line["event"], first_line["limit_usd"]) == ("books", 10.0)
    unpinned = tmp_path / "unpinned.jsonl"  # books that do not open with their limit admit no call
    unpinned.write_text(json.dumps({"event": "reserve", "run": "x", "step": 1, "reserved_usd": 0.1}) + "\n")
    assert not agent_search.Books(path=unpinned, limit_usd=10.0).reserve("as-4", 1, 1.0)
    emptied = tmp_path / "emptied.jsonl"  # emptied books: what they committed is lost, not zero
    emptied.write_text("")
    assert not agent_search.Books(path=emptied, limit_usd=10.0).reserve("as-5", 1, 1.0)


def test_a_call_whose_ceiling_does_not_fit_the_limit_is_never_sent(tmp_path):
    books = tmp_path / "ledger.jsonl"
    books.write_text(json.dumps({"event": "books", "limit_usd": 100.0}) + "\n"
                     + json.dumps({"event": "settle", "run": "old", "step": 1, "cost_usd": 99.9}) + "\n"
                     + json.dumps({"event": "reserve", "run": "old", "step": 1, "reserved_usd": 99.9}) + "\n")
    send = Script()
    facts = run(send, tmp_path)
    assert (facts.outcome, facts.steps, send.bodies) == ("budget", [], [])
    # one call at Opus prices: 80,000 input tokens at USD 8 per million and 32,000 output tokens at
    # USD 20 per million, times 1.1: USD 1.408
    assert agent_search.ceiling(PRICING, agent_search.Settings("claude", "m", "high", 32_000, 1.0, 1.0)) == 1.408


def test_the_local_route_costs_nothing_and_sends_no_effort(tmp_path):
    send = Script(message([{"type": "text", "text": "FERTIG"}], "end_turn",
                          usage={"input_tokens": 2400, "output_tokens": 60}))
    facts = run(send, tmp_path, route="local", pricing=FREE, limit=0.0)
    (step,) = facts.steps
    assert (step.cost_usd, step.cost_basis, step.input_tokens, step.output_tokens) == (0.0, "lokal, keine Kosten", 2400, 60)
    assert "output_config" not in send.bodies[0] and facts.route == "local"


def test_the_deadline_stops_the_run_before_a_call(tmp_path):
    facts = run(Script(), tmp_path, budget_s=0.1)
    assert (facts.outcome, facts.technical, facts.steps) == ("timeout", True, [])


def test_the_send_port_speaks_the_messages_api_through_the_sdk():
    seen: list[dict] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append({"path": request.url.path, "body": json.loads(request.content)})
        if len(seen) == 1:
            return httpx.Response(200, text=message([{"type": "text", "text": "FERTIG"}], "end_turn"))
        return httpx.Response(529, json={"type": "error", "error": {"type": "overloaded_error", "message": FALSE}})

    client = anthropic.Anthropic(api_key="test-key", base_url="http://provider.test", max_retries=0,
                                 http_client=httpx.Client(transport=httpx.MockTransport(answer)))
    send = agent_search.sender(client)
    body = {"model": "claude-opus-5-5", "max_tokens": 10, "messages": [{"role": "user", "content": "x"}],
            "tools": [agent_search.tool([EDITION], agent_search.Settings("claude", "m", "high", 10, 1.0, 1.0))],
            "tool_choice": {"type": "auto", "disable_parallel_tool_use": True}, "thinking": {"type": "adaptive"},
            "output_config": {"effort": "high"}}
    ok = send(body, 5.0)
    assert (ok.status, ok.failure) == (200, None) and json.loads(ok.text)["stop_reason"] == "end_turn"
    assert seen[0]["path"] == "/v1/messages" and seen[0]["body"]["tool_choice"] == body["tool_choice"]
    assert seen[0]["body"]["tools"][0]["strict"] is True and seen[0]["body"]["output_config"] == {"effort": "high"}
    failed = send(body, 5.0)
    assert (failed.status, failed.text, failed.failure) == (529, None, "http")  # no provider text kept


# --------------------------------------------------------------------------- #
# The spending limit: each paid call is counted first, reserved at its count, and fits one limit
# beside every ledger of its route, under one lock.
# --------------------------------------------------------------------------- #


def test_each_paid_call_is_counted_first_and_reserved_at_its_count(tmp_path):
    count = counted(1000)
    send = Script(message(tool_use("Auftragstaxe"), "tool_use"), message([{"type": "text", "text": "FERTIG"}], "end_turn"))
    run(send, tmp_path, count=count, rank=lambda query, editions: ["p4"])
    assert len(count.asked) == len(send.bodies) == 2
    assert [b["messages"] for b in count.asked] == [b["messages"] for b in send.bodies]
    events = [json.loads(line) for line in (tmp_path / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e["reserved_usd"] for e in events if e["event"] == "reserve"] == [0.71368, 0.71368]


@pytest.mark.parametrize(("tokens", "outcome", "technical"), [(80_001, "input_too_long", False), (None, "provider_error", True)])
def test_a_request_over_the_input_cap_or_not_countable_is_never_sent(tmp_path, tokens, outcome, technical):
    send = Script()
    facts = run(send, tmp_path, count=counted(tokens))
    assert (facts.outcome, facts.technical, facts.steps, send.bodies) == (outcome, technical, [], [])
    assert not (tmp_path / "ledger.jsonl").exists()


def test_the_local_route_counts_nothing(tmp_path):
    count = counted(1000)
    run(Script(message([{"type": "text", "text": "FERTIG"}], "end_turn")), tmp_path, route="local", pricing=FREE,
        limit=0.0, count=count)
    assert count.asked == []


def test_a_reservation_fits_one_limit_beside_what_the_routes_other_ledgers_commit(tmp_path):
    send = Script()
    near = agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=100.0, elsewhere=lambda: 99.5)
    assert (run(send, tmp_path, books=near).outcome, send.bodies) == ("budget", [])

    def unreadable() -> float:
        raise ValueError("damaged")

    damaged = agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=100.0, elsewhere=unreadable)
    assert (run(send, tmp_path, books=damaged).outcome, send.bodies) == ("books_unreadable", [])


@contextlib.contextmanager
def full_disk(file: Path, room: int = 0):
    """No file of this process may grow past ``file`` as it stands plus ``room`` bytes: a line that
    does not fit fails as it does on a full disk, what fits of it written."""
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, ((file.stat().st_size if file.exists() else 0) + room, hard))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, (soft, hard))


def opened(tmp_path: Path, limit: float = 100.0) -> agent_search.Books:
    """Books an earlier run opened and settled at USD 0.25."""
    books = agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=limit)
    assert books.reserve("as-earlier", 1, 0.5)
    assert books.settle("as-earlier", 1, 0.25, "usage", None)
    return books


@pytest.mark.parametrize("cause", ["lock", "full", "full after a part of the line"])
def test_books_that_cannot_be_written_admit_no_call_and_stay_as_they_are(tmp_path, cause):
    books = opened(tmp_path)
    before = books.path.read_bytes()
    if cause == "lock":  # nobody can open it, whatever the user's rights
        books = agent_search.Books(path=books.path, limit_usd=100.0, lock=tmp_path / "a-folder")
        (tmp_path / "a-folder").mkdir()
    send = Script()
    room = 20 if cause.startswith("full after") else 0
    with contextlib.nullcontext() if cause == "lock" else full_disk(books.path, room):
        facts = run(send, tmp_path, books=books)
    assert (facts.outcome, facts.outcome_text, facts.technical) == (
        "books_unwritable", "Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf", True)
    assert (facts.steps, facts.cost_usd, send.bodies) == ([], 0.0, [])  # not sent, so nothing to pay
    assert books.path.read_bytes() == before  # no half line: the books stay readable
    assert opened_again(books).reserve("as-later", 1, 1.0)  # and go on once the disk has room


def opened_again(books: agent_search.Books) -> agent_search.Books:
    return agent_search.Books(path=books.path, limit_usd=books.limit_usd)


def test_books_another_process_does_not_let_go_admit_no_call_and_keep_nobody_waiting(tmp_path, monkeypatch):
    books = opened(tmp_path)
    monkeypatch.setattr(agent_search, "LOCK_WAIT_S", 0.2, raising=False)
    with books._lock().open("a") as other:
        fcntl.flock(other.fileno(), fcntl.LOCK_EX)
        letting_go = threading.Timer(3, lambda: fcntl.flock(other.fileno(), fcntl.LOCK_UN))
        letting_go.start()
        began = time.monotonic()
        refused = books.book("as-later", 1, 1.0)
        took = time.monotonic() - began
        letting_go.cancel()
    assert refused == "books_unwritable" and took < 2
    assert books.book("as-later", 1, 1.0) is None


def test_new_books_that_cannot_be_written_are_not_left_behind_empty(tmp_path):
    """An emptied file would read as damaged books that lost what they committed."""
    send = Script()
    with full_disk(tmp_path / "ledger.jsonl", 20):
        facts = run(send, tmp_path)
    assert (facts.outcome, send.bodies) == ("books_unwritable", [])
    assert not (tmp_path / "ledger.jsonl").exists()
    assert run(Script(message([{"type": "text", "text": "FERTIG"}], "end_turn")), tmp_path).outcome == "finished"


def test_a_paid_call_whose_settlement_cannot_be_written_keeps_its_facts_and_its_reservation(tmp_path):
    books = opened(tmp_path)

    class Filling(Script):
        """The disk is full by the time the answer is there."""

        def __call__(self, body, timeout):
            reply = super().__call__(body, timeout)
            context.enter_context(full_disk(books.path))
            return reply

    with contextlib.ExitStack() as context:
        send = Filling(message(tool_use("1368.00 Begründung"), "tool_use"), message([], "end_turn"))
        facts = run(send, tmp_path, books=books)
    assert (facts.outcome, facts.technical, len(send.bodies)) == ("books_unwritable", True, 1)
    (step,) = facts.steps  # what the provider reported is kept
    assert (step.cost_usd, step.cost_basis, facts.cost_usd, facts.cost_complete) == (0.008, "usage", 0.008, True)
    # the books keep the call at its reservation: 1,100 input tokens (the count and its 10 % margin) at
    # USD 8 per million and 32,000 output tokens at USD 20 per million, times 1.1, beside the earlier 0.25
    assert books.committed() == round(0.25 + 0.71368, 6)


def test_the_product_ledger_counts_as_its_own_reader_counts_it(tmp_path):
    ledger = tmp_path / "analyst-claude-ledger.jsonl"
    asked = {"question_sha256": "a" * 64, "editions": ["2026-07-01"]}
    ledger.write_text("".join(json.dumps(e) + "\n" for e in (
        {"event": "books", "ledger": ledger.name, "budget_usd": 20.0, "time_budget_s": 600},
        {"event": "reserve", "attempt": "c1-agent-call1", "case": "c1", "condition": "agent", "call": 1, **asked,
         "reserved_usd": 0.5},
        {"event": "settle", "attempt": "c1-agent-call1", "case": "c1", "condition": "agent", "sent": True,
         "cost_usd": 0.5, "cost_basis": "reservation_retained", "usage": None},
        {"event": "reserve", "attempt": "c2-agent-call1", "case": "c2", "condition": "agent", "call": 1, **asked,
         "reserved_usd": 0.25},
    )), encoding="utf-8")
    def books(path: Path, limit: float = 20.0) -> evidence_agent.ProductBooks:
        return evidence_agent.ProductBooks(ledger=path, limit_usd=limit, pricing=PRICING)

    # its pinned limit and what it commits; the route checks the limit against its other books
    assert agent_search.product_books(books(ledger)) == (20.0, 0.75)
    assert agent_search.product_books(books(tmp_path / "none.jsonl")) == (None, 0.0)
    (tmp_path / "empty.jsonl").write_text("")
    with pytest.raises(ValueError, match="ledger_damaged"):  # damaged books are refused, as the comparison page refuses them
        agent_search.product_books(books(tmp_path / "empty.jsonl"))


def test_two_books_on_one_ledger_never_reserve_past_the_limit_together(tmp_path):
    def slow() -> float:  # widens the window between reading the books and writing to them
        time.sleep(0.05)
        return 0.0

    results: list[bool] = []

    def reserve(n: int) -> None:
        books = agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=1.0, elsewhere=slow)
        results.append(books.reserve(f"as-{n}", 1, 0.6))

    threads = [threading.Thread(target=reserve, args=(n,)) for n in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [False, False, False, True]
    assert agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=1.0).committed() == 0.6


def test_the_count_port_asks_the_provider_to_count_without_max_tokens_and_keeps_no_error_text():
    seen: list[dict] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append({"path": request.url.path, "body": json.loads(request.content)})
        if len(seen) == 1:
            return httpx.Response(200, json={"input_tokens": 1234})
        return httpx.Response(529, json={"type": "error", "error": {"type": "overloaded_error", "message": FALSE}})

    client = anthropic.Anthropic(api_key="test-key", base_url="http://provider.test", max_retries=0,
                                 http_client=httpx.Client(transport=httpx.MockTransport(answer)))
    count = agent_search.counter(client)
    body = {"model": "claude-opus-5-5", "max_tokens": 10, "messages": [{"role": "user", "content": "x"}],
            "thinking": {"type": "adaptive"}, "output_config": {"effort": "high"}}
    assert count(body, 5.0) == 1234
    assert seen[0]["path"] == "/v1/messages/count_tokens" and "max_tokens" not in seen[0]["body"]
    assert seen[0]["body"]["messages"] == body["messages"]
    assert count(body, 5.0) is None
