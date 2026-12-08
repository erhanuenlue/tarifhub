"""Offline tests of the typed per-claim judges (``z5_typed``): the two LiteLLM calls are replaced by
stand-ins that return objects shaped like LiteLLM's responses; no model, no network, no paid call.
The books are real, in a temporary folder. Every sentence and position code here is invented.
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
import z5_judge
import z5_typed as zt

EDITIONS = ("2024-01-01", "2024-07-01", "2025-01-01")
JAN = "Die Position 9101.00 wird mit 12,5 Taxpunkten bewertet."
JUL = "Die Position 9101.00 wird ab 1. Juli 2024 mit 14,0 Taxpunkten bewertet."
CLAIM_1 = "Ab 1. Juli 2024 beträgt die Bewertung der Position 9101.00 14,0 Taxpunkte."
CLAIM_2 = "Zuvor waren es 12,5 Taxpunkte."
STATEMENT = "Die Position 9101.00 wird ab 1. Juli 2024 mit 14,0 Taxpunkten bewertet."
LUNA, JEV = "openai/gpt-6-luna", "typesafe/jev-1.14.0"


def _item(**answer) -> dict:
    """One packet item: a question, one required statement, an answer and its cited passages."""
    given = {
        "status": "answered",
        "claims": [
            {"text": CLAIM_1, "citations": ["jul/p03"]},
            {"text": CLAIM_2, "citations": ["jan/p03", "jul/p03"]},
        ],
        "missing_evidence": [],
        **answer,
    }
    cited = sorted({key for claim in given["claims"] for key in claim["citations"]})
    texts = {"jan/p03": ("2024-01-01", JAN), "jul/p03": ("2024-07-01", JUL)}
    return {
        "answer_id": "X01",
        "question": "Wie wird die Position 9101.00 ab Juli 2024 bewertet?",
        "editions": ["2024-01-01", "2024-07-01"],
        "required_statements": [{"id": "S1", "text": STATEMENT}],
        "allowed_open_points": [],
        "answer": given,
        "cited_sources": [
            {
                "passage_key": key,
                "edition": texts[key][0],
                "page": 3,
                "section": None,
                "text": texts[key][1],
            }
            for key in cited
        ],
    }


class Decisions:
    """Stands in for ``litellm.decisions``: answers every question from ``answer``."""

    def __init__(self, answer=None, *, model="gpt-6-luna", cost=None, tokens=1000) -> None:
        self.seen: list[dict] = []
        self._answer = answer or (lambda question, state: None)
        self._model, self._cost, self._tokens = model, cost, tokens

    def __call__(self, **kwargs):
        """Record the request and return one answer per question, as LiteLLM does."""
        self.seen.append(kwargs)
        state = json.loads(kwargs["input"])
        answers = []
        for question in kwargs["questions"]:
            given = self._answer(question, state)
            if given is None and question["type"] == "predicate":
                given = {"probability": 0.9}
            if given is None:
                values = [choice["value"] for choice in question["choices"]]
                shares = [0.9] + [0.1 / (len(values) - 1)] * (len(values) - 1)
                given = {
                    "choice": values[0],
                    "confidence": 0.8,
                    "probabilities": [
                        {"value": v, "probability": p}
                        for v, p in zip(values, shares, strict=True)
                    ],
                }
            answers.append({"type": question["type"], "name": question["name"], **given})
        usage = {"input_tokens": self._tokens, "output_tokens": 0}
        reply = SimpleNamespace(model=self._model, answers=answers, usage=usage)
        reply._hidden_params = {"response_cost": self._cost}
        return reply


class SystemOne:
    """Stands in for ``litellm.systemone``: a Noul of 0.9, the first option of a choice."""

    def __init__(self) -> None:
        self.seen: list[dict] = []

    def __call__(self, **kwargs):
        """Record the request and return the answers by question name, as LiteLLM does."""
        self.seen.append(kwargs)
        answers = {}
        for name, question in kwargs["questions"].items():
            if question["type"] == "noul":
                answers[name] = {"type": "noul", "noul": 0.9}
            else:
                labels = list(question["criteria"])
                spread = {label: 0.05 for label in labels} | {labels[0]: 0.9}
                answers[name] = {
                    "type": "choice",
                    "choice": labels[0],
                    "confidence": 0.8,
                    "probabilities": spread,
                }
        usage = {"input_tokens": 500, "output_tokens": 0, "cached_tokens": 0}
        reply = SimpleNamespace(model="jev-1.14.0", answers=answers, usage=usage)
        reply._hidden_params = {"response_cost": None}
        return reply


def _books(tmp_path: Path, limit: str = "1") -> zb.Books:
    return zb.Books(zb.JUDGE_LEDGER, limit_usd=Decimal(limit), folder=tmp_path / "books")


def _luna(call) -> zt.DecisionsJudge:
    return zt.DecisionsJudge(call, model=LUNA, input_usd="0.10")


def _run(judge, tmp_path: Path, item=None, **options) -> dict:
    given = {
        "editions": EDITIONS,
        "generator_family": "claude",
        "books": _books(tmp_path),
        "run_id": "typed-test",
        **options,
    }
    return zt.run_typed([item or _item()], judge, **given)


def _by_key(result: dict) -> dict[str, dict]:
    return {row["key"]: row for row in result["judgements"]}


def _settled(tmp_path: Path) -> list[dict]:
    events = zb.read(tmp_path / "books" / zb.JUDGE_LEDGER)
    return [event for event in events if event["event"] == "settle"]


def test_one_answer_is_asked_per_statement_claim_and_cited_passage(tmp_path: Path) -> None:
    result = _run(_luna(Decisions()), tmp_path)

    # 1 statement, 1 recall, 3 citations, 2 claims (edition and edition named), 1 abstention
    assert sorted(_by_key(result)) == [
        "X01|abstention",
        "X01|edition_named|1",
        "X01|edition_named|2",
        "X01|edition|1",
        "X01|edition|2",
        "X01|precision|1|jul/p03",
        "X01|precision|2|jan/p03",
        "X01|precision|2|jul/p03",
        "X01|recall|S1",
        "X01|statement|S1",
    ]
    assert result["record"]["questions"] == 10
    assert result["record"]["no_judgement"] == 0


def test_the_decisions_api_gets_the_german_state_as_text_and_typed_questions(
    tmp_path: Path,
) -> None:
    call = Decisions()

    _run(_luna(call), tmp_path)

    assert {request["model"] for request in call.seen} == {LUNA}
    cited = next(r for r in call.seen if json.loads(r["input"]).get("passage") == JAN)
    assert json.loads(cited["input"]) == {"claim": CLAIM_2, "passage": JAN}
    (question,) = cited["questions"]
    assert question["type"] == "choice"
    assert [choice["value"] for choice in question["choices"]] == [
        "supports",
        "contradicts",
        "says_nothing",
    ]
    assert all(choice["description"] for choice in question["choices"])
    stated = next(r for r in call.seen if "answer" in json.loads(r["input"]))
    assert json.loads(stated["input"]) == {
        "answer": f"{CLAIM_1}\n{CLAIM_2}",
        "required_statement": STATEMENT,
    }
    assert [q["type"] for q in stated["questions"]] == ["predicate"]


def test_a_claim_is_asked_for_its_edition_among_the_corpus_editions(tmp_path: Path) -> None:
    call = Decisions()

    _run(_luna(call), tmp_path)

    claim = next(r for r in call.seen if json.loads(r["input"]) == {"claim": CLAIM_1})
    by_type = {question["type"]: question for question in claim["questions"]}
    assert [choice["value"] for choice in by_type["choice"]["choices"]] == list(EDITIONS)
    assert "1. Juli 2024" in by_type["choice"]["choices"][1]["description"]
    assert set(by_type) == {"choice", "predicate"}  # which edition, and whether one is named


def test_jev_gets_the_state_as_an_object_and_nouls_with_both_criteria(
    tmp_path: Path,
) -> None:
    call = SystemOne()
    judge = zt.SystemOneJudge(call, model=JEV, input_usd="0.042")

    result = _run(judge, tmp_path)

    assert {request["model"] for request in call.seen} == {JEV}
    cited = next(r for r in call.seen if r["state"].get("passage") == JAN)
    assert cited["state"] == {"claim": CLAIM_2, "passage": JAN}
    (question,) = cited["questions"].values()
    assert question["type"] == "choice"
    assert list(question["criteria"]) == ["supports", "contradicts", "says_nothing"]
    stated = next(r for r in call.seen if "answer" in r["state"])
    (noul,) = stated["questions"].values()
    assert noul["type"] == "noul"
    assert set(noul["criteria"]) == {"true", "false"}
    rows = _by_key(result)
    assert rows["X01|statement|S1"]["probability"] == 0.9
    assert rows["X01|statement|S1"]["verdict"] == "ja"
    assert rows["X01|precision|2|jan/p03"]["choice"] == "supports"
    assert rows["X01|precision|2|jan/p03"]["probabilities"] == {
        "supports": 0.9,
        "contradicts": 0.05,
        "says_nothing": 0.05,
    }
    assert result["record"]["judge"] == {"family": "typesafe", "model": JEV}


@pytest.mark.parametrize(
    ("probability", "verdict"),
    [(0.7, "ja"), (0.69, "pruefen"), (0.5, "pruefen"), (0.31, "pruefen"), (0.3, "nein")],
)
def test_a_raw_probability_is_kept_and_banded_at_the_default_thresholds(
    tmp_path: Path, probability: float, verdict: str
) -> None:
    def answer(question, state):
        if "required_statement" in state and "answer" in state:
            return {"probability": probability}
        return None

    rows = _by_key(_run(_luna(Decisions(answer)), tmp_path))

    assert rows["X01|statement|S1"]["probability"] == probability
    assert rows["X01|statement|S1"]["verdict"] == verdict


def test_a_citation_s_probability_is_that_the_passage_supports_the_claim(
    tmp_path: Path,
) -> None:
    def answer(question, state):
        if state.get("passage") != JAN:
            return None
        spread = {"supports": 0.2, "contradicts": 0.1, "says_nothing": 0.7}
        return {
            "choice": "says_nothing",
            "confidence": 0.5,
            "probabilities": [
                {"value": v, "probability": p} for v, p in spread.items()
            ],
        }

    rows = _by_key(_run(_luna(Decisions(answer)), tmp_path))

    row = rows["X01|precision|2|jan/p03"]
    assert row["choice"] == "says_nothing"
    assert row["probability"] == 0.2
    assert row["verdict"] == "nein"
    assert rows["X01|precision|1|jul/p03"]["verdict"] == "ja"  # 0.9 that it supports


def test_an_edition_split_between_two_options_is_left_for_review(tmp_path: Path) -> None:
    def answer(question, state):
        if state != {"claim": CLAIM_2} or question["type"] != "choice":
            return None
        spread = {"2024-01-01": 0.55, "2024-07-01": 0.4, "2025-01-01": 0.05}
        return {
            "choice": "2024-01-01",
            "confidence": 0.3,
            "probabilities": [
                {"value": v, "probability": p} for v, p in spread.items()
            ],
        }

    rows = _by_key(_run(_luna(Decisions(answer)), tmp_path))

    assert rows["X01|edition|2"]["choice"] == "2024-01-01"
    assert rows["X01|edition|2"]["probability"] == 0.55
    assert rows["X01|edition|2"]["verdict"] == "pruefen"
    assert rows["X01|edition|1"]["verdict"] == "ja"  # 0.9 on one edition


def test_a_refused_question_is_no_judgement_and_never_a_no(tmp_path: Path) -> None:
    def answer(question, state):
        if "answer_statements" in state:
            return {"type": "refusal"}
        return None

    result = _run(_luna(Decisions(answer)), tmp_path)

    row = _by_key(result)["X01|abstention"]
    assert (row["verdict"], row["reason"], row["probability"]) == (
        "kein_urteil",
        "refusal",
        None,
    )
    assert result["record"]["no_judgement"] == 1


def test_a_failed_call_is_no_judgement_and_stays_booked_at_its_reservation(
    tmp_path: Path,
) -> None:
    def broken(**kwargs):
        raise TimeoutError("no response")

    result = _run(_luna(broken), tmp_path)

    assert {row["verdict"] for row in result["judgements"]} == {"kein_urteil"}
    assert {row["reason"] for row in result["judgements"]} == {"call_failed"}
    settled = _settled(tmp_path)
    assert len(settled) == 8  # one request per state: 1 + 1 + 3 + 2 + 1
    assert {event["basis"] for event in settled} == {"reservation"}
    assert result["record"]["cost_micro_usd"] == sum(e["cost_micro_usd"] for e in settled)
    assert result["record"]["cost_micro_usd"] > 0


def test_a_request_is_booked_at_the_dearer_of_litellm_s_cost_and_the_price_table(
    tmp_path: Path,
) -> None:
    # 1,000 input tokens at USD 0.10 per million are 100 micro-dollars; LiteLLM reports USD
    # 0.00015 (150 micro-dollars) for the same response.
    result = _run(_luna(Decisions(cost=0.00015)), tmp_path)

    call = result["record"]["calls"][0]
    assert call["price_table_micro_usd"] == 100
    assert call["litellm_cost_micro_usd"] == 150
    assert call["cost_micro_usd"] == 150
    assert result["record"]["cost_micro_usd"] == 8 * 150
    assert [event["cost_micro_usd"] for event in _settled(tmp_path)] == [150] * 8


def test_without_a_cost_from_litellm_the_recorded_price_is_booked(tmp_path: Path) -> None:
    result = _run(_luna(Decisions(cost=None, tokens=2_500)), tmp_path)

    assert result["record"]["calls"][0]["cost_micro_usd"] == 250  # 2,500 tokens at 0.10
    assert result["record"]["calls"][0]["basis"] == "usage"


def test_a_pot_that_cannot_hold_the_next_request_stops_the_judge_unsent(
    tmp_path: Path,
) -> None:
    call = Decisions()

    # USD 0.0001 are 100 micro-dollars; the smallest request reserves more than 200.
    result = _run(_luna(call), tmp_path, books=_books(tmp_path, limit="0.0001"))

    assert call.seen == []
    assert result["record"]["stopped"] == "admission_budget"
    assert {row["verdict"] for row in result["judgements"]} == {"kein_urteil"}
    assert len(result["judgements"]) == 10


def test_a_judge_of_the_generator_s_family_is_refused(tmp_path: Path) -> None:
    call = Decisions()

    with pytest.raises(z5_judge.JudgeRefused):
        _run(_luna(call), tmp_path, generator_family="OpenAI")

    assert call.seen == []


def test_a_response_from_another_model_is_no_judgement(tmp_path: Path) -> None:
    result = _run(_luna(Decisions(model="gpt-6-luna-mini")), tmp_path)

    assert {row["reason"] for row in result["judgements"]} == {"model_mismatch"}
    assert {row["verdict"] for row in result["judgements"]} == {"kein_urteil"}


def test_a_dated_snapshot_of_the_pinned_model_is_the_pinned_model(tmp_path: Path) -> None:
    result = _run(_luna(Decisions(model="gpt-6-luna-2026-10-14")), tmp_path)

    assert result["record"]["no_judgement"] == 0
    assert result["record"]["calls"][0]["returned_model"] == "gpt-6-luna-2026-10-14"


def test_the_pinned_model_may_come_back_under_its_provider_prefix(tmp_path: Path) -> None:
    result = _run(_luna(Decisions(model="openai/gpt-6-luna")), tmp_path)

    assert result["record"]["no_judgement"] == 0
    assert not zt.pinned("azure/gpt-6-luna", "openai/gpt-6-luna")
    assert not zt.pinned("openai/gpt-6-luna-mini", "openai/gpt-6-luna")


def test_a_state_over_the_size_limit_is_not_cut_and_not_sent(tmp_path: Path) -> None:
    call = Decisions()
    long = "Die Position 9101.00 bleibt unverändert. " * 2_000  # about 82,000 bytes
    item = _item()
    item["cited_sources"][0]["text"] = long

    rows = _by_key(_run(_luna(call), tmp_path, item=item))

    assert rows["X01|precision|2|jan/p03"]["reason"] == "too_long"
    assert rows["X01|recall|S1"]["reason"] == "too_long"
    assert rows["X01|precision|1|jul/p03"]["verdict"] == "ja"
    assert all(len(request["input"]) < 60_000 for request in call.seen)


def test_an_answer_without_a_claim_is_only_asked_whether_it_abstains(
    tmp_path: Path,
) -> None:
    call = Decisions()
    item = _item(
        status="insufficient_evidence",
        claims=[],
        missing_evidence=["Die Ausgaben nennen keine Bewertung der Position 9199.00."],
    )

    result = _run(_luna(call), tmp_path, item=item)

    assert [row["key"] for row in result["judgements"]] == ["X01|abstention"]
    (request,) = call.seen
    assert json.loads(request["input"]) == {
        "question": item["question"],
        "answer_statements": [],
        "answer_missing_evidence": item["answer"]["missing_evidence"],
    }


def test_a_repetition_is_booked_as_its_own_cells_and_a_repeated_run_is_not_paid_twice(
    tmp_path: Path,
) -> None:
    call = Decisions()

    first = _run(_luna(call), tmp_path)
    again = _run(_luna(call), tmp_path)
    second = _run(_luna(call), tmp_path, repeat=2)

    assert first["record"]["requests"] == 8
    assert again["record"]["requests"] == 0
    assert {row["reason"] for row in again["judgements"]} == {"already_booked"}
    assert second["record"]["requests"] == 8
    assert second["record"]["no_judgement"] == 0
    assert len(call.seen) == 16


def test_questions_over_one_state_are_split_at_litellm_s_limit_of_128() -> None:
    state = {"claim": CLAIM_1}
    many = [
        zt.Ask(f"X01|edition_named|{n}", "X01", "edition_named", (str(n),), "yes_no", state, "?")
        for n in range(130)
    ]

    parts = zt.batches(many)

    assert [len(named) for _, named in parts] == [128, 2]
    assert all(len(set(named)) == len(named) for _, named in parts)
    assert [ask.key for _, named in parts for ask in named.values()] == [a.key for a in many]


def test_every_request_is_a_span_with_token_counts_and_neither_text_nor_cost(
    tmp_path: Path, monkeypatch
) -> None:
    exported = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exported))
    monkeypatch.setattr(analyst_trace, "_TRACER", provider.get_tracer("test"))
    monkeypatch.setattr(analyst_trace, "_READY", True)

    _run(_luna(Decisions(cost=0.00015)), tmp_path)

    spans = exported.get_finished_spans()
    assert len(spans) == 8
    first = dict(spans[0].attributes)
    assert spans[0].name == "judge.typed"
    assert first["openinference.span.kind"] == "EVALUATOR"
    assert first["tarifhub.judge"] == LUNA
    assert first["tarifhub.model"] == "gpt-6-luna"
    assert first["tarifhub.tokens.input"] == 1000
    assert first["tarifhub.call_id"].startswith("typed-test/X01/")
    text = json.dumps([dict(span.attributes) for span in spans], ensure_ascii=False)
    assert "Taxpunkte" not in text
    assert "cost" not in text


def test_an_older_litellm_without_the_decision_routes_is_refused() -> None:
    assert zt.litellm_version("1.112.2") == (1, 112, 2)
    assert zt.litellm_version("1.104.2") == (1, 104, 2)
    with pytest.raises(RuntimeError, match=r"1\.104\.2"):
        zt.litellm_version("1.104.1")
