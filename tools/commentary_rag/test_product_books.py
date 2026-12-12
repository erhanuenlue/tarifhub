"""Offline tests for the Change Analyst's own books and local provider (ADR-030).

The product books (``evidence_agent.ProductBooks``) let the bounded agent answer a question for the
console without touching the research books: one ledger outside ``BOOKS``, its own limit, the
prices of the model it accounts. The local provider (``local_provider``) answers the agent's two
Anthropic calls from Ollama's /api/chat; here Ollama is an ``httpx.MockTransport`` with scripted
replies, so nothing leaves the process. The agent's own tests (``test_evidence_agent``) supply the
synthetic corpus, the stand-in clock and the scripted Anthropic provider.
"""

from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence_agent
import generation
import local_provider
from test_evidence_agent import (
    INITIAL,
    JUL,
    Clock,
    Provider,
    final,
    task,
    world,
)

LOCAL = "qwen3:4b-instruct-2507-q4_K_M"
FREE = generation.Pricing(
    input=0,
    output=0,
    cache_write_5m=0,
    cache_write_1h=0,
    cache_read=0,
    source="local inference",
    retrieved="2026-12-02",
)


@pytest.fixture(autouse=True)
def books_folder(tmp_path, monkeypatch) -> Path:
    """The research books in a temporary folder that a product run must leave alone."""
    monkeypatch.setattr(evidence_agent, "BOOKS", tmp_path / "research-books")
    return tmp_path / "research-books"


def product(
    tmp_path: Path, limit: float = 5.0, pricing: generation.Pricing | None = None
):
    books = evidence_agent.ProductBooks(
        ledger=tmp_path / "product" / "analyst-ledger.jsonl",
        limit_usd=limit,
        pricing=pricing or FREE,
    )
    spending = evidence_agent.Spending(
        ledger=books.ledger,
        baseline=None,
        baseline_sha256=None,
        artifacts=tmp_path / "product" / "artifacts",
    )
    books.ledger.parent.mkdir(parents=True, exist_ok=True)
    return books, spending


def ledger(books) -> list[dict]:
    return [json.loads(line) for line in books.ledger.read_text("utf-8").splitlines()]


def run(  # noqa: PLR0913 - keyword-only options of one run
    provider,
    books,
    spending,
    *,
    config=None,
    the_task=None,
    condition="agent",
    client=None,
):
    retriever, passages, _ = world()
    return evidence_agent.run_case(
        the_task or task(),
        client=client or provider.client(),
        retriever=retriever,
        passages=passages,
        clock=provider.clock,
        budget_s=600.0,
        spending=spending,
        config=config,
        condition=condition,
        product=books,
    )


def priced(pricing_model: str) -> generation.Pricing:
    data = json.loads(evidence_agent.PRICES.read_text(encoding="utf-8"))
    assert data["model"] == pricing_model
    return generation.Pricing(
        **{
            k: data[k]
            for k in (
                "input",
                "output",
                "cache_write_5m",
                "cache_write_1h",
                "cache_read",
                "source",
                "retrieved",
            )
        }
    )


def test_a_product_run_books_only_its_own_ledger_and_pins_it(tmp_path, books_folder):
    books, spending = product(tmp_path, pricing=priced(generation.MODEL))
    provider = Provider(Clock(), final(("Die Pauschale gilt.", ["jul/k"])))
    result = run(provider, books, spending)
    assert result.outcome == "answer"
    events = ledger(books)
    assert events[0] == {
        **events[0],
        "event": "books",
        "ledger": "analyst-ledger.jsonl",
        "budget_usd": 5.0,
        "time_budget_s": 600.0,
    }
    assert [e["event"] for e in events[1:]] == ["reserve", "settle"]
    assert events[1]["attempt"] == "T1-agent-call1" and "repetition" not in events[1]
    assert (
        events[2]["cost_usd"] == 0.024
    )  # 1,500 input and 900 output tokens at Opus prices
    assert not books_folder.exists()  # the research books were never opened or written
    assert result.record["spending"]["books"] == "analyst-ledger.jsonl"


def test_product_books_inside_the_research_books_are_refused(tmp_path, books_folder):
    inside = evidence_agent.ProductBooks(
        ledger=books_folder / "analyst-ledger.jsonl", limit_usd=1.0, pricing=FREE
    )
    spending = evidence_agent.Spending(
        ledger=inside.ledger,
        baseline=None,
        baseline_sha256=None,
        artifacts=tmp_path / "artifacts",
    )
    with pytest.raises(ValueError, match="outside"):
        run(Provider(Clock()), inside, spending)


def test_the_pinned_limit_holds_and_a_run_over_it_is_never_sent(tmp_path):
    books, spending = product(tmp_path, limit=5.0, pricing=priced(generation.MODEL))
    run(Provider(Clock(), final(("Ja.", ["jul/k"]))), books, spending)
    changed = dataclasses.replace(books, limit_usd=6.0)
    result = run(
        Provider(Clock()),
        changed,
        spending,
        the_task=dataclasses.replace(task(), case_id="T2"),
    )
    assert (result.outcome, result.detail) == ("refused", "budget_changed")
    small, small_spending = product(
        tmp_path / "small", limit=1.0, pricing=priced(generation.MODEL)
    )
    provider = Provider(Clock())
    result = run(provider, small, small_spending)
    assert (result.outcome, result.detail) == ("refused", "admission_budget")
    assert provider.creates == [] and provider.counts == []


def test_only_the_model_may_differ_from_the_phase_2_settings(tmp_path):
    books, spending = product(tmp_path)
    with pytest.raises(ValueError, match="but for the model"):
        run(
            Provider(Clock()),
            books,
            spending,
            config=generation.Config(max_tokens=1000),
        )
    with pytest.raises(ValueError, match="Phase 4 repetition"):
        retriever, passages, _ = world()
        evidence_agent.run_case(
            task(),
            client=Provider(Clock()).client(),
            retriever=retriever,
            passages=passages,
            clock=Clock(),
            budget_s=600.0,
            spending=spending,
            product=books,
            repetition=1,
        )


def test_a_frozen_phase_4_case_is_not_booked_in_the_product_books(tmp_path):
    books, spending = product(tmp_path)
    frozen_id = next(iter(evidence_agent.PHASE4_CASES))
    with pytest.raises(ValueError, match="frozen Phase 4 case"):
        run(
            Provider(Clock()),
            books,
            spending,
            the_task=dataclasses.replace(task(), case_id=frozen_id),
        )


class Ollama:
    """Ollama's /api/chat, scripted: a count for every num_predict 0, else the next reply."""

    def __init__(self, *replies, counted: int = 2000) -> None:
        self.replies, self.counted, self.requests = list(replies), counted, []
        self.streamed: list[list[int]] = []  # per streamed reply: [chunks read, chunks in all]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """Answer one /api/chat request: a count, or the next scripted reply (streamed as
        Ollama streams it, four characters a chunk, when the request asks for a stream)."""
        body = json.loads(request.content)
        self.requests.append(body)
        assert request.url.path == "/api/chat"
        if body["options"]["num_predict"] == 0:
            assert body["stream"] is False
            return httpx.Response(
                200, json={"prompt_eval_count": self.counted, "eval_count": 1}
            )
        reply = {
            **self.replies.pop(0),
            "prompt_eval_count": self.counted,
            "eval_count": 120,
            "done_reason": "stop",
        }
        if not body["stream"]:
            return httpx.Response(200, json=reply)
        message = reply["message"]
        text = message.get("content") or ""
        pieces = [
            {"message": {"role": "assistant", "content": text[i : i + 4]}, "done": False}
            for i in range(0, len(text), 4)
        ]
        if message.get("tool_calls"):
            pieces.append(
                {"message": {"role": "assistant", "content": "",
                             "tool_calls": message["tool_calls"]}, "done": False}
            )
        last = {k: v for k, v in reply.items() if k != "message"}
        pieces.append({**last, "message": {"role": "assistant", "content": ""}, "done": True})
        read = [0, len(pieces)]
        self.streamed.append(read)

        def lines():
            for piece in pieces:
                read[0] += 1
                yield (json.dumps(piece) + "\n").encode()

        return httpx.Response(200, content=lines())


def tool_call(query: str, seeking: str) -> dict:
    return {
        "message": {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "function": {
                        "name": "search_commentary",
                        "arguments": {"query": query, "seeking": seeking},
                    }
                }
            ],
        }
    }


def answer(*claims, status="answered") -> dict:
    body = {
        "status": status,
        "claims": [{"text": t, "citations": c} for t, c in claims],
        "missing_evidence": [],
    }
    return {
        "message": {
            "role": "assistant",
            "content": json.dumps(body, ensure_ascii=False),
        }
    }


def local_client(ollama: Ollama):
    return local_provider.client(
        "http://ollama.test", upstream=httpx.MockTransport(ollama)
    )


def test_the_local_model_searches_answers_and_costs_nothing(tmp_path):
    ollama = Ollama(
        tool_call("Pauschale Juli", "die Begründung"),
        answer(("Die Pauschale gilt.", ["jul/k"])),
    )
    books, spending = product(tmp_path)
    clock = Clock()
    result = run(
        Provider(clock),
        books,
        spending,
        config=generation.Config(model=LOCAL),
        client=local_client(ollama),
    )
    assert (result.outcome, result.status) == ("answer", "answered")
    assert len(result.record["searches"]) == 1
    assert [c["cost_usd"] for c in result.record["calls"]] == [0.0, 0.0]
    assert all(c["returned_model"] == LOCAL for c in result.record["calls"])
    sent = [r for r in ollama.requests if r["options"]["num_predict"] != 0]
    assert (
        "tools" in sent[0] and "format" not in sent[0]
    )  # a tool offered: no constrained answer
    assert "JSON-Objekt nach diesem Schema" in sent[0]["messages"][0]["content"]
    assert (
        sent[1]["messages"][-1]["role"] == "tool"
    )  # the search result went back as a tool turn
    assert all(r["options"]["temperature"] == 0 for r in sent)


def test_the_last_call_without_a_tool_is_constrained_to_the_answer_schema():
    body = {
        "model": LOCAL,
        "max_tokens": 32000,
        "system": "S",
        "tool_choice": {"type": "none"},
        "tools": [{"name": "search_commentary", "input_schema": {"type": "object"}}],
        "output_config": {
            "format": {"type": "json_schema", "schema": generation.ANSWER_SCHEMA}
        },
        "messages": [{"role": "user", "content": "Frage"}],
    }
    request = local_provider.to_ollama(body)
    assert request["format"] == generation.ANSWER_SCHEMA and "tools" not in request
    assert request["options"]["num_predict"] == local_provider.MAX_OUTPUT
    assert request["messages"][0] == {"role": "system", "content": "S"}


def test_a_prompt_beyond_the_context_window_is_refused_not_truncated(tmp_path):
    ollama = Ollama(counted=local_provider.NUM_CTX)
    books, spending = product(tmp_path)
    result = run(
        Provider(Clock()),
        books,
        spending,
        config=generation.Config(model=LOCAL),
        client=local_client(ollama),
    )
    assert (result.outcome, result.detail) == ("provider_error", "http_400")
    assert all(
        r["options"]["num_predict"] == 0 for r in ollama.requests
    )  # nothing generated


def test_a_response_maps_to_one_anthropic_message_with_the_requested_model():
    message = local_provider.from_ollama(
        LOCAL,
        {
            **tool_call("q", "s"),
            "prompt_eval_count": 10,
            "eval_count": 3,
            "done_reason": "stop",
        },
    )
    assert message["model"] == LOCAL and message["stop_reason"] == "tool_use"
    (use,) = message["content"]
    assert use["type"] == "tool_use" and use["input"] == {"query": "q", "seeking": "s"}
    assert use["id"].startswith("toolu_local_")
    assert (
        message["usage"]["input_tokens"] == 10
        and message["usage"]["output_tokens"] == 3
    )
    cut = local_provider.from_ollama(
        LOCAL, {"message": {"content": "{"}, "done_reason": "length"}
    )
    assert cut["stop_reason"] == "max_tokens"


def test_initial_passages_are_the_condition_s_top_five():
    assert len(INITIAL) == evidence_agent.CONDITIONS["agent"].passages and JUL


def test_the_example_style_states_the_answer_s_form_without_the_schema():
    body = {
        "model": LOCAL,
        "max_tokens": 32000,
        "system": "S",
        "tools": [{"name": "search_commentary", "input_schema": {"type": "object"}}],
        "tool_choice": {"type": "auto"},
        "output_config": {
            "format": {"type": "json_schema", "schema": generation.ANSWER_SCHEMA}
        },
        "messages": [{"role": "user", "content": "Frage"}],
    }
    system = local_provider.to_ollama(body, schema_hint="example")["messages"][0][
        "content"
    ]
    # Qwen copied the shape of a schema it was shown (run ca-20261202T155319Z-7e2d6294)
    assert (
        '{"status": "answered | partial | insufficient_evidence", "claims": [{"text": "…", '
        '"citations": ["…"]}], "missing_evidence": ["…"]}' in system
    )
    assert '"properties"' not in system
    assert "In citations stehen nur ids von Passagen, die du erhalten hast." in system
    assert (
        local_provider.to_ollama(body, schema_hint=False)["messages"][0]["content"]
        == "S"
    )


# --------------------------------------------------------------------------- #
# Issue #163: with the search tool offered Qwen3-4B answered in the schema's own shape (the answer
# nested under "properties"); the adapter asks once more with the schema as Ollama's format, so
# decoding is constrained, and the loop checks that answer like any other.
# --------------------------------------------------------------------------- #


def schema_echo() -> dict:
    """The shape of the #163 answer (a synthetic double): the answer inside the schema's keys."""
    body = {
        "type": "object",
        "properties": {
            "status": {"type": "string", "enum": ["answered"]},
            "claims": [{"text": "Synthetisch.", "citations": ["jul/k"]}],
            "missing_evidence": ["synthetisch"],
        },
        "required": ["status", "claims", "missing_evidence"],
        "additionalProperties": False,
    }
    return {"message": {"role": "assistant", "content": json.dumps(body)}}


def generations(ollama: Ollama) -> list[dict]:
    return [r for r in ollama.requests if r["options"]["num_predict"] != 0]


def local_run(tmp_path, ollama: Ollama):
    books, spending = product(tmp_path)
    return run(
        Provider(Clock()),
        books,
        spending,
        config=generation.Config(model=LOCAL),
        client=local_client(ollama),
    )


def test_an_answer_in_the_schema_s_shape_is_asked_again_with_decoding_constrained(
    tmp_path,
):
    ollama = Ollama(schema_echo(), answer(("Die Pauschale gilt.", ["jul/k"])))
    result = local_run(tmp_path, ollama)
    assert (result.outcome, result.status) == ("answer", "answered")
    first, again = generations(ollama)
    assert "format" not in first and "tools" in first and first["stream"] is True
    assert again["format"] == generation.ANSWER_SCHEMA and again["stream"] is False
    # the same prompt (Ollama reuses its evaluated prefix): only the format is added
    same = {"format", "stream"}
    assert {k: v for k, v in again.items() if k not in same} == {
        k: v for k, v in first.items() if k not in same
    }
    # the first pass stopped at the first key outside the schema, not at its end
    (read, total), = ollama.streamed
    assert read < total / 4
    (call,) = result.record["calls"]  # one call of the loop, two passes of the adapter
    assert call["usage"]["output_tokens"] == read + 120  # both passes' output is counted
    message = json.loads(result.local["responses"][0])
    assert [p["shape"] for p in message["local_passes"]] == ["off_schema", "fits"]
    assert [p["format"] for p in message["local_passes"]] == [False, True]
    assert [p["stopped_early"] for p in message["local_passes"]] == [True, False]


def test_text_that_is_not_json_is_asked_again_too(tmp_path):
    prose = {"message": {"role": "assistant", "content": "Die Pauschale sinkt."}}
    ollama = Ollama(prose, answer(("Die Pauschale gilt.", ["jul/k"])))
    result = local_run(tmp_path, ollama)
    assert result.outcome == "answer"
    message = json.loads(result.local["responses"][0])
    assert [p["shape"] for p in message["local_passes"]] == ["not_json", "fits"]
    assert ollama.streamed[0][0] == ollama.streamed[0][1]  # prose is read to its end


def test_an_answer_that_starts_with_a_key_of_the_schema_is_read_to_its_end(tmp_path):
    ollama = Ollama(answer(("Die Pauschale gilt.", ["jul/k"])))
    result = local_run(tmp_path, ollama)
    assert result.outcome == "answer"
    assert ollama.streamed == [[ollama.streamed[0][1]] * 2] and len(generations(ollama)) == 1


def test_only_a_first_key_outside_a_closed_schema_stops_a_pass_early():
    schema = generation.ANSWER_SCHEMA
    assert local_provider.off_from_start('{"type": "object"', schema)
    assert local_provider.off_from_start(' {\n  "properties":', schema)
    assert not local_provider.off_from_start('{"status": "x"', schema)
    assert not local_provider.off_from_start('{"typ', schema)  # the key is not complete yet
    assert not local_provider.off_from_start("Die Pauschale", schema)  # read to its end
    assert not local_provider.off_from_start('{"type": 1', {"type": "object"})  # an open schema


def test_an_answer_of_the_schema_s_form_or_a_search_is_not_asked_again(tmp_path):
    ollama = Ollama(
        tool_call("Pauschale Juli", "die Begründung"),
        answer(("Die Pauschale gilt.", ["jul/k"])),
    )
    result = local_run(tmp_path, ollama)
    assert result.outcome == "answer" and len(result.record["searches"]) == 1
    assert len(generations(ollama)) == 2  # the search and the answer, nothing asked again


def test_an_answer_asked_again_still_has_its_citations_checked(tmp_path):
    ollama = Ollama(schema_echo(), answer(("Erfunden.", ["jul/erfunden"])))
    result = local_run(tmp_path, ollama)
    assert (result.outcome, result.detail) == (
        "invalid_answer",
        "citations_outside_supplied",
    )


def test_an_answer_off_the_schema_twice_is_refused_by_the_loop(tmp_path):
    ollama = Ollama(schema_echo(), schema_echo())
    result = local_run(tmp_path, ollama)
    assert (result.outcome, result.detail) == ("invalid_answer", "schema_invalid")
    assert len(generations(ollama)) == 2  # asked again once, never more


def test_the_last_call_without_a_tool_is_not_asked_again():
    calls = []

    def ollama(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content))
        return httpx.Response(
            200, json={**schema_echo(), "prompt_eval_count": 10, "eval_count": 5}
        )

    transport = local_provider.OllamaTransport(
        "http://ollama.test", upstream=httpx.MockTransport(ollama)
    )
    body = {
        "model": LOCAL,
        "max_tokens": 100,
        "system": "S",
        "tools": [{"name": "search_commentary", "input_schema": {"type": "object"}}],
        "tool_choice": {"type": "none"},
        "output_config": {
            "format": {"type": "json_schema", "schema": generation.ANSWER_SCHEMA}
        },
        "messages": [{"role": "user", "content": "Frage"}],
    }
    response = transport.handle_request(
        httpx.Request("POST", "http://local-provider/v1/messages", json=body)
    )
    assert response.status_code == 200 and len(calls) == 1  # already constrained


def test_the_adapter_s_check_follows_the_schema_it_is_given():
    schema = generation.ANSWER_SCHEMA
    good = {"status": "partial", "claims": [{"text": "x", "citations": ["a"]}],
            "missing_evidence": []}
    assert local_provider.shape(json.dumps(good), schema) == "fits"
    assert local_provider.shape(json.dumps({**good, "status": "sicher"}), schema) == "off_schema"
    assert local_provider.shape(json.dumps({**good, "x": 1}), schema) == "off_schema"
    assert local_provider.shape(json.dumps({"claims": []}), schema) == "off_schema"
    assert local_provider.shape("[]", schema) == "off_schema"
    assert local_provider.shape("Text", schema) == "not_json"
    nested = evidence_agent.COVERAGE_ANSWER_SCHEMA
    assert local_provider.shape(json.dumps({"coverage": {}, "answer": good}), nested) in (
        "fits", "off_schema")  # decided by the schema, never an error
