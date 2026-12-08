"""Offline tests of the reasoning judges (``z5_reasoning``): ``litellm.completion`` is replaced by
a stand-in that returns an object shaped like LiteLLM's response; no model, no network, no paid
call. The packet comes from the mock dry run, the books are real, in a temporary folder.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_trace
import z4_books as zb
import z4_dryrun as dry
import z4_questions as zq
import z5_judge as zj
import z5_packets as zp
import z5_reasoning as zr

SOL, NEON = "openai/gpt-6.2-sol", "gemini/gemini-4-neon"
RATIONALE = "Die Antwort nennt die Pflichtaussage; die zitierte Stelle trägt sie."


@pytest.fixture(scope="module")
def packet_path(tmp_path_factory) -> Path:
    base = tmp_path_factory.mktemp("z5r")
    assert dry.main(["--out", str(base / "run")]) == 0
    frozen = zq.load_frozen(
        base / "run" / "questions.json",
        base / "run" / "questions.freeze.json",
        dry.TOY_FAMILIES,
    )
    packet, key = zp.build_packet(
        frozen,
        zp.read_jsonl(base / "run" / "answers.jsonl"),
        zp.read_jsonl(base / "run" / "records.jsonl"),
        dry.toy_snapshot().passages,
        question_ids=("Q1", "Q2"),
        seed="toy-seed",
        created_at="2026-12-08T12:00:00Z",
        min_answers=6,
    )
    return zp.write_packet(packet, key, base / "paket", base / "key.json")["packet"]


class Completion:
    """Stands in for ``litellm.completion``: a valid all-yes verdict for the answer asked about."""

    def __init__(
        self,
        *,
        model: str = "gpt-6.2-sol",
        cost: float | None = None,
        finish: str = "stop",
        text: str | None = "verdict",
        tokens: tuple[int, int] = (2_000, 500),
    ) -> None:
        self.seen: list[dict] = []
        self._model, self._cost, self._finish = model, cost, finish
        self._text, self._tokens = text, tokens

    def __call__(self, **kwargs):
        """Record the request and answer as LiteLLM's ``ModelResponse`` does."""
        self.seen.append(kwargs)
        schema = kwargs["response_format"]["json_schema"]["schema"]
        (aid,) = schema["properties"]["answer_id"]["enum"]
        verdict = json.dumps(
            {
                "answer_id": aid,
                "rationale": RATIONALE,
                "statements": dict.fromkeys(
                    schema["properties"]["statements"]["required"], "erfuellt"
                ),
                "citation_support": "ja",
                "overall": "ja",
            }
        )
        content = verdict if self._text == "verdict" else self._text
        message = SimpleNamespace(content=content)
        reply = SimpleNamespace(
            model=self._model,
            choices=[SimpleNamespace(message=message, finish_reason=self._finish)],
            usage=SimpleNamespace(
                prompt_tokens=self._tokens[0], completion_tokens=self._tokens[1]
            ),
        )
        reply._hidden_params = {"response_cost": self._cost}
        return reply


def _sol(call, **changes) -> zr.ReasoningJudge:
    given = {
        "model": SOL,
        "family": "openai",
        "input_usd": "2",
        "output_usd": "10",
        "effort": "medium",
        "max_output_tokens": 8_000,
        **changes,
    }
    return zr.ReasoningJudge(call, **given)


def _run(packet_path: Path, judge, tmp_path: Path, limit: str = "5") -> dict:
    return zj.run_judge(
        packet_path,
        judge,
        generator_family="claude",
        books=zb.Books(
            zb.JUDGE_LEDGER, limit_usd=Decimal(limit), folder=tmp_path / "books"
        ),
        run_id="reasoning-test",
        max_input_tokens=20_000,
    )


def test_a_reasoning_judge_is_asked_once_per_answer_for_the_rubric_with_a_rationale(
    packet_path: Path, tmp_path: Path
) -> None:
    call = Completion()

    result = _run(packet_path, _sol(call), tmp_path)

    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    assert len(call.seen) == len(packet["items"]) == 6
    first, item = call.seen[0], packet["items"][0]
    assert first["model"] == SOL
    assert first["messages"] == [
        {"role": "system", "content": zj.JUDGE_SYSTEM},
        {"role": "user", "content": zj.judge_content(item)},
    ]
    assert first["response_format"] == {
        "type": "json_schema",
        "json_schema": {
            "name": "judgement",
            "strict": True,
            "schema": zj.judge_schema(item),
        },
    }
    assert first["reasoning_effort"] == "medium"
    assert first["max_completion_tokens"] == 8_000
    assert first["num_retries"] == 0
    assert first["timeout"] == 600.0
    assert result["judgements"]["X01"]["rationale"] == RATIONALE
    assert result["judgements"]["X01"]["overall"] == "ja"
    assert result["record"]["judge"] == {"family": "openai", "model": SOL}
    assert result["record"]["judged"] == 6


def test_a_call_is_booked_at_the_dearer_of_litellm_s_cost_and_the_price_table(
    packet_path: Path, tmp_path: Path
) -> None:
    # 2,000 input tokens at USD 2 and 500 output tokens at USD 10 per million are 9,000
    # micro-dollars; LiteLLM reports USD 0.0095 (9,500) for the same response.
    result = _run(packet_path, _sol(Completion(cost=0.0095)), tmp_path)

    call = result["record"]["calls"][0]
    assert call["cost_micro_usd"] == 9_500
    assert call["usage"]["input_tokens"] == 2_000
    assert call["usage"]["output_tokens"] == 500
    assert call["usage"]["price_table_micro_usd"] == 9_000
    assert call["usage"]["litellm_cost_micro_usd"] == 9_500


def test_without_a_cost_from_litellm_the_recorded_prices_are_booked(
    packet_path: Path, tmp_path: Path
) -> None:
    result = _run(packet_path, _sol(Completion(cost=None)), tmp_path)

    assert {call["cost_micro_usd"] for call in result["record"]["calls"]} == {9_000}


def test_gemini_runs_through_the_same_call_at_its_own_prices(
    packet_path: Path, tmp_path: Path
) -> None:
    call = Completion(model="gemini-4-neon")
    judge = zr.ReasoningJudge(
        call,
        model=NEON,
        family="google",
        input_usd="3",
        output_usd="15",
        effort="medium",
        max_output_tokens=8_000,
    )

    result = _run(packet_path, judge, tmp_path)

    # 2,000 x 3 + 500 x 15 = 13,500 micro-dollars
    assert {c["cost_micro_usd"] for c in result["record"]["calls"]} == {13_500}
    assert call.seen[0]["model"] == NEON
    assert result["record"]["judge"] == {"family": "google", "model": NEON}


def test_the_reservation_counts_every_byte_as_a_token_and_the_whole_output_allowance() -> None:
    judge = _sol(Completion())

    assert judge.count_input("ab", "ü") == 4  # two bytes and a two-byte umlaut
    assert judge.ceiling_micro(4) == 4 * 2 + 8_000 * 10


def test_a_pot_below_one_call_s_worst_case_stops_the_judge_unsent(
    packet_path: Path, tmp_path: Path
) -> None:
    call = Completion()

    # worst case of one call: 20,000 x 2 + 8,000 x 10 = 120,000 micro-dollars (USD 0.12)
    result = _run(packet_path, _sol(call), tmp_path, limit="0.11")

    assert call.seen == []
    assert result["record"]["stopped"] == "admission_budget"


@pytest.mark.parametrize(
    "broken",
    [
        {"finish": "length", "text": '{"answer_id": "X0'},
        {"finish": "content_filter", "text": None},
        {"model": "gpt-6.2-astra"},
    ],
)
def test_a_cut_withheld_or_foreign_reply_is_no_judgement_and_still_paid(
    packet_path: Path, tmp_path: Path, broken: dict
) -> None:
    result = _run(packet_path, _sol(Completion(**broken)), tmp_path)

    assert set(result["judgements"].values()) == {None}
    assert result["record"]["no_judgement"] == 6
    assert {call["cost_micro_usd"] for call in result["record"]["calls"]} == {9_000}


def test_a_dated_snapshot_of_the_pinned_model_judges(
    packet_path: Path, tmp_path: Path
) -> None:
    result = _run(packet_path, _sol(Completion(model="gpt-6.2-sol-2026-11-05")), tmp_path)

    assert result["record"]["judged"] == 6
    assert result["record"]["calls"][0]["usage"]["returned_model"] == "gpt-6.2-sol-2026-11-05"


def test_every_call_is_a_span_with_token_counts_and_neither_text_nor_cost(
    packet_path: Path, tmp_path: Path, monkeypatch
) -> None:
    exported = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exported))
    monkeypatch.setattr(analyst_trace, "_TRACER", provider.get_tracer("test"))
    monkeypatch.setattr(analyst_trace, "_READY", True)

    _run(packet_path, _sol(Completion(cost=0.0095)), tmp_path)

    spans = exported.get_finished_spans()
    assert [span.name for span in spans] == ["judge.reasoning"] * 6
    first = dict(spans[0].attributes)
    assert first["openinference.span.kind"] == "EVALUATOR"
    assert first["tarifhub.judge"] == SOL
    assert first["tarifhub.model"] == "gpt-6.2-sol"
    assert first["tarifhub.tokens.input"] == 2_000
    assert first["tarifhub.tokens.output"] == 500
    assert first["tarifhub.stop_reason"] == "stop"
    text = json.dumps([dict(span.attributes) for span in spans], ensure_ascii=False)
    assert RATIONALE not in text
    assert "cost" not in text


def test_a_price_is_a_decimal_never_a_float() -> None:
    with pytest.raises(ValueError, match="decimal"):
        _sol(Completion(), input_usd=2.0)
