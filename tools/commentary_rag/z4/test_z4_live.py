"""Offline tests of the live adapters of the Z4 runner (``z4_live``).

The extractor adapter is observed through the runner (``run_matrix`` variant C and its record
check), the Claude adapter at the HTTP transport behind the real ``anthropic`` client. Every
text is invented; no model, no network, no paid call.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import generation
import z4_books as zb
import z4_dryrun as dry
import z4_live as live
import z4_questions as zq
import z4_runner as zr

JUL = dry.EDITIONS[1]
PASSAGE = (
    "Die Position 9101.00 wird von 12,5 auf 14,0 Taxpunkte angehoben. "
    "Die Position 9102.00 wird gestrichen."
)


def _run(tmp_path: Path, generator, extractor, **kwargs) -> dict:
    questions = tmp_path / "questions.json"
    questions.write_text(
        json.dumps(dry.toy_question_set(), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    record = tmp_path / "questions.freeze.json"
    zq.freeze(questions, record, now="2026-12-08T12:00:00Z", families=dry.TOY_FAMILIES)
    return zr.run_matrix(
        questions,
        record,
        families=dry.TOY_FAMILIES,
        generator=generator,
        snapshot=dry.toy_snapshot(),
        extractor=extractor,
        books=zb.Books(limit_usd=Decimal("0"), folder=tmp_path / "books"),
        out=tmp_path / "out",
        run_id="run-test",
        code_commit="0" * 40,
        clock=dry.Clock(),
        **kwargs,
    )


def test_the_passage_extractor_gives_z3_records_with_offsets_into_the_passage() -> None:
    extractor = live.PassageExtractor(live.regex_backend, model="regex-arm")

    data, reason = zr.validate_records(extractor.extract(PASSAGE, JUL), PASSAGE)

    assert reason is None
    raised, deleted = data["aenderungen"]
    assert raised == {
        "position": "9101.00",
        "art": ["tarif"],
        "gueltig_ab": JUL,
        "tp_alt": "12.5",
        "tp_neu": "14.0",
        "beleg": [13, 20],
        "begruendung": None,
    }
    assert deleted["position"] == "9102.00" and deleted["art"] == []
    start, end = deleted["beleg"]
    assert (start, PASSAGE[start:end]) == (78, "9102.00")  # in the second sentence


def test_variant_c_hands_the_adapter_s_records_to_the_generator(tmp_path: Path) -> None:
    generator = dry.ScriptedGenerator(dry.toy_script)
    extractor = live.PassageExtractor(live.regex_backend, model="regex-arm")

    result = _run(
        tmp_path, generator, extractor, question_ids=("Q1",), variants=("C",)
    )

    record = result["records"][0]
    assert record["outcome"] == "answer"
    assert record["extractor"]["errors"] == []
    assert (record["extractor"]["valid"], record["extractor"]["records"]) == (10, 10)
    assert '<records passage="jul/p01">' in generator.requests[0].messages[0]["content"]
    assert (extractor.sentences, extractor.errors) == (10, 0)


def test_a_passage_whose_every_sentence_fails_is_an_extractor_failure() -> None:
    def broken(edition: str, sentence: str) -> str:
        raise RuntimeError("Modell nicht geladen")

    extractor = live.PassageExtractor(broken, model="broken")

    try:
        extractor.extract(PASSAGE, JUL)
    except live.ExtractorFailed as failed:
        assert "2 of 2" in str(failed)
    else:
        raise AssertionError("a passage without one read sentence must not look read")
    assert (extractor.sentences, extractor.errors) == (2, 2)


# --- the Claude generator, at the HTTP transport behind the real anthropic client ---

SEARCH_TOOL = {
    "name": "search_commentary",
    "description": "Sucht im Kommentar.",
    "parameters": {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
        "additionalProperties": False,
    },
    "strict": True,
}
ANSWER = {"status": "answered", "claims": [], "missing_evidence": []}
USAGE = {
    "input_tokens": 1200,
    "output_tokens": 300,
    "cache_creation_input_tokens": 0,
    "cache_read_input_tokens": 0,
    "service_tier": "standard",
    "inference_geo": "global",
}


class Provider:
    """What the Anthropic API would answer; ``seen`` keeps every request body by path."""

    def __init__(self, *replies: dict) -> None:
        self.replies = list(replies)
        self.seen: list[tuple[str, dict]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """Answer a count with 1200 tokens and a message request with the next reply."""
        body = json.loads(request.content)
        self.seen.append((request.url.path, body))
        if request.url.path.endswith("/count_tokens"):
            return httpx.Response(200, json={"input_tokens": 1200})
        return httpx.Response(200, json=self.replies.pop(0))

    def bodies(self, path: str) -> list[dict]:
        """The request bodies sent to ``path``, in order."""
        return [body for seen, body in self.seen if seen == path]


def _reply(*content: dict, stop: str = "end_turn", **changes) -> dict:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": list(content),
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": USAGE,
        **changes,
    }


def _claude(provider: Provider) -> live.ClaudeGenerator:
    client = generation.client(
        "test-key",
        generation.Config(),
        http_client=httpx.Client(transport=httpx.MockTransport(provider)),
    )
    return live.ClaudeGenerator(client, effort="medium")


def _request(*messages: dict, tools=(), choice: str = "none") -> zr.GenRequest:
    return zr.GenRequest(
        system="Antworte nur aus den Passagen.",
        messages=({"role": "user", "content": "Frage und Passagen"}, *messages),
        tools=tools,
        tool_choice=choice,
        answer_schema=generation.ANSWER_SCHEMA,
        decoding=zr.Decoding(temperature=None, max_output_tokens=4000, seed=None),
    )


def test_claude_is_asked_with_adaptive_thinking_the_answer_schema_and_no_sampling() -> None:
    provider = Provider(_reply({"type": "text", "text": json.dumps(ANSWER)}))
    claude = _claude(provider)
    request = _request()

    counted = claude.count_input(request)
    response = claude.generate(request, timeout_s=30.0)

    (count,) = provider.bodies("/v1/messages/count_tokens")
    (sent,) = provider.bodies("/v1/messages")
    assert counted == 1200 and "max_tokens" not in count
    assert sent == {**count, "max_tokens": 4000}
    assert sent == {
        "model": "claude-opus-5-5",
        "max_tokens": 4000,
        "system": "Antworte nur aus den Passagen.",
        "messages": [{"role": "user", "content": "Frage und Passagen"}],
        "thinking": {"type": "adaptive"},
        "output_config": {
            "effort": "medium",
            "format": {"type": "json_schema", "schema": generation.ANSWER_SCHEMA},
        },
    }
    assert (claude.family, claude.model) == ("claude", "claude-opus-5-5")
    assert (response.kind, json.loads(response.text)) == ("answer", ANSWER)
    assert (response.model, response.stop_reason) == ("claude-opus-5-5", "end_turn")


def test_a_search_goes_out_as_a_strict_tool_and_comes_back_with_claude_s_own_turn() -> None:
    thinking = {"type": "thinking", "thinking": "", "signature": "sig-1"}
    use = {
        "type": "tool_use",
        "id": "toolu_1",
        "name": "search_commentary",
        "input": {"query": "Laborpauschale"},
    }
    provider = Provider(
        _reply(thinking, use, stop="tool_use"),
        _reply({"type": "text", "text": json.dumps(ANSWER)}),
    )
    claude = _claude(provider)

    first = claude.generate(
        _request(tools=(SEARCH_TOOL,), choice="auto"), timeout_s=30.0
    )
    claude.generate(
        _request(
            {"role": "assistant", "tool_call": dict(first.tool_call)},
            {
                "role": "tool",
                "tool_call_id": "toolu_1",
                "content": "<passage/>",
                "is_error": False,
            },
            tools=(SEARCH_TOOL,),
        ),
        timeout_s=30.0,
    )

    searching, answering = provider.bodies("/v1/messages")
    assert first.kind == "tool_call" and first.tool_call == {
        "id": "toolu_1",
        "name": "search_commentary",
        "arguments": {"query": "Laborpauschale"},
    }
    assert searching["tools"] == [
        {
            "name": "search_commentary",
            "description": "Sucht im Kommentar.",
            "input_schema": SEARCH_TOOL["parameters"],
            "strict": True,
        }
    ]
    assert searching["tool_choice"] == {
        "type": "auto",
        "disable_parallel_tool_use": True,
    }
    assert answering["tool_choice"] == {"type": "none"}
    # Claude's turn goes back as it came, thinking block included, then the tool's result.
    assert answering["messages"][1:] == [
        {"role": "assistant", "content": [thinking, use]},
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": "toolu_1",
                    "content": "<passage/>",
                    "is_error": False,
                }
            ],
        },
    ]


def test_a_call_is_priced_from_the_recorded_prices_and_capped_by_its_allowance() -> None:
    provider = Provider(_reply({"type": "text", "text": json.dumps(ANSWER)}))
    claude = _claude(provider)

    response = claude.generate(_request(), timeout_s=30.0)

    # pricing.json: USD 4 per million input tokens, USD 20 per million output tokens.
    assert claude.cost_micro(response.usage) == 1200 * 4 + 300 * 20
    # The ceiling: 10 % counting margin at the dearest input rate (an hour's cache write,
    # USD 8), the whole output allowance, and the US data-residency multiplier of 1.1.
    assert claude.ceiling_micro(1200, zr.Decoding(max_output_tokens=4000)) == 99_616


def test_usage_the_recorded_prices_do_not_cover_is_not_priced() -> None:
    batch = _reply(
        {"type": "text", "text": json.dumps(ANSWER)},
        usage={**USAGE, "service_tier": "batch"},
    )
    claude = _claude(Provider(batch))

    response = claude.generate(_request(), timeout_s=30.0)

    assert response.usage == {"input_tokens": 1200, "output_tokens": 300}
    assert claude.cost_micro(response.usage) is None


def test_a_declined_or_truncated_response_is_no_answer_text() -> None:
    claude = _claude(Provider(_reply(stop="refusal"), _reply(stop="max_tokens")))

    declined = claude.generate(_request(), timeout_s=30.0)
    cut = claude.generate(_request(), timeout_s=30.0)

    assert (declined.kind, declined.text, declined.stop_reason) == (
        "answer",
        None,
        "refusal",
    )
    assert (cut.text, cut.stop_reason) == (None, "max_tokens")


def test_a_decoding_claude_cannot_honour_is_refused_before_anything_is_sent() -> None:
    provider = Provider()
    claude = _claude(provider)
    seeded = zr.GenRequest(
        system="",
        messages=({"role": "user", "content": "Frage"},),
        tools=(),
        tool_choice="none",
        answer_schema=generation.ANSWER_SCHEMA,
        decoding=zr.Decoding(),  # the runner's default: temperature 0 and a seed
    )

    try:
        claude.count_input(seeded)
    except live.UnsupportedDecoding as refused:
        assert "temperature" in str(refused)
    else:
        raise AssertionError("a record must not claim a seed the model never received")
    assert provider.seen == []
