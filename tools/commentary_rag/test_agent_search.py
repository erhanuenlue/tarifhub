"""The agent's search decision for the evidence answer (agent_search.py), offline.

The model is a scripted stand-in behind the ``send`` port, the index a stand-in behind ``rank``:
these tests read what the run returns (ids, ranks, counters, usage, fixed codes) and what it
writes to its ledger, never its internals. Expected costs are worked by hand from the prices of
``PRICING`` (USD 4 per million input tokens, 20 per million output tokens).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import anthropic
import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import agent_search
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


def run(send, tmp_path, *,  # noqa: PLR0913 - the run's settings a test varies
         rank=None, shown=(), route="claude", pricing=PRICING, limit=100.0, budget_s=600.0, clock=None):
    settings = agent_search.Settings(
        route=route, model="claude-opus-5-5", effort="high" if route == "claude" else None,
        max_tokens=32_000, timeout_s=600.0, budget_s=budget_s,
    )
    return agent_search.run(
        run_id="as-0000000000000001", question=QUESTION, editions=(EDITION,), initial=INITIAL,
        records=RECORDS, rank=rank or (lambda query, editions: []), send=send, settings=settings,
        pricing=pricing, books=agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=limit),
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


def test_a_sent_call_that_cannot_be_priced_keeps_its_reservation_and_one_never_answered_frees_it(tmp_path):
    other = message([{"type": "text", "text": "FERTIG"}], "end_turn", model="claude-opus-5")
    facts = run(Script(other), tmp_path / "sent")
    assert (facts.steps[0].cost_usd, facts.steps[0].cost_basis, facts.cost_usd) == (None, "nicht messbar", 0.0)
    assert agent_search.Books(path=tmp_path / "sent" / "ledger.jsonl", limit_usd=100.0).committed() == 1.408
    run(Script(agent_search.Reply(status=None, text=None, failure="timeout")), tmp_path / "lost")
    assert agent_search.Books(path=tmp_path / "lost" / "ledger.jsonl", limit_usd=100.0).committed() == 0.0


def test_a_call_whose_ceiling_does_not_fit_the_limit_is_never_sent(tmp_path):
    books = tmp_path / "ledger.jsonl"
    books.write_text(json.dumps({"event": "settle", "run": "old", "step": 1, "cost_usd": 99.9}) + "\n"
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
