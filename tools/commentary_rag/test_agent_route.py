"""The search way "Agent" through the Analyst API (POST /api/v1/evidence-answers/{id}/agent).

The API runs in-process against the temporary repository of test_change_brief, both fixture
editions imported by the real import (test_analyst_import_api's fixture). The provider is an
Anthropic client whose HTTP transport is a scripted stand-in: the model asks for searches whose
words are false tariff sentences and ends with one, so every test can check that none of its words
reaches the response, the run's ledger or a trace attribute. The release gate, the judges and the
comparison arm's loop are refused: the agent way never reaches them.
"""

from __future__ import annotations

import inspect
import json
import sys
from dataclasses import replace
from pathlib import Path

import anthropic
import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import answer_gate
import claim_verifier
import evidence_agent
import evidence_queries
import generation
import second_check
from test_analyst_import_api import api, wait_for_job  # noqa: F401 - the shared fixtures
from test_change_brief import (
    JUL,
    env,  # noqa: F401 - the shared repository fixture
)
from test_evidence_route import _fail, recorded

FALSE = "Die Position 1368.00 kostet ab sofort 99.9 TP und gilt rückwirkend ab 1. Januar 2020."
PRICING = generation.Pricing(
    input=4.0, output=20.0, cache_write_5m=5.0, cache_write_1h=8.0, cache_read=0.2,
    source="test prices", retrieved="2026-12-20",
)


def reply(content: list[dict], stop: str) -> dict:
    return {"id": "msg_test", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": content, "stop_reason": stop,
            "usage": {"input_tokens": 1500, "output_tokens": 100, "cache_creation_input_tokens": 0,
                      "cache_read_input_tokens": 0, "service_tier": "standard"}}


def searching(query: str, call: str) -> dict:
    return reply([{"type": "thinking", "thinking": "", "signature": "s"},
                  {"type": "tool_use", "id": call, "name": "search_commentary", "input": {"query": query}}], "tool_use")


class Provider:
    """The scripted model behind a real Anthropic client; every request body is kept, the
    counted ones apart (the provider counts each 1,500 input tokens)."""

    def __init__(self, *replies: dict):
        self.replies = list(replies)
        self.bodies: list[dict] = []
        self.counted: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """A count, or the next scripted reply; the request body is kept."""
        if request.url.path.endswith("/count_tokens"):
            self.counted.append(json.loads(request.content))
            return httpx.Response(200, json={"input_tokens": 1500})
        self.bodies.append(json.loads(request.content))
        return httpx.Response(200, json=self.replies.pop(0))

    def configured(self, tmp_path: Path):
        """A replacement for analyst_api._provider: the Claude route over this script."""
        client = anthropic.Anthropic(api_key="test-key", base_url="http://provider.test", max_retries=0,
                                     http_client=httpx.Client(transport=httpx.MockTransport(self)))
        books = evidence_agent.ProductBooks(ledger=tmp_path / "books" / "analyst-claude-ledger.jsonl",
                                            limit_usd=10.0, pricing=PRICING)
        return lambda: ({"route": "claude", "model": "claude-opus-5-5", "base": "http://provider.test"},
                        client, generation.Config(effort="high"), books)


@pytest.fixture()
def asked(api, monkeypatch, tmp_path):  # noqa: F811 - the fixture imported above
    """The imported comparison, its questions' vectors recorded, the gate, the judges and the
    comparison arm's loop refused; returns a function that asks for revision 1 of an answer."""
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    assert wait_for_job(api)["status"] == "done"
    (comparison,) = api.get("/api/v1/comparisons").json()
    queries = recorded(tmp_path / "queries.json", [["1368.00"], ["4700.00"], ["1368.00", "4700.00"]])
    monkeypatch.setattr(evidence_queries, "PATH", queries)
    empty = tmp_path / "approvals.json"
    empty.write_text(json.dumps({"schema": "approvals/1", "comparison_key": comparison["comparison_key"], "rows": []}))
    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(empty))
    for module in (answer_gate, claim_verifier, second_check):
        for name, value in vars(module).items():
            if (inspect.isfunction(value) or inspect.isclass(value)) and value.__module__ == module.__name__:
                monkeypatch.setattr(module, name, _fail(f"{module.__name__}.{name}"))
    monkeypatch.setattr(evidence_agent, "run_case", _fail("evidence_agent.run_case"))
    monkeypatch.setattr(analyst_api, "_agent_run", _fail("analyst_api._agent_run"))
    key = comparison["comparison_key"]

    def ask(positions: list[str]) -> dict:
        response = api.post("/api/v1/evidence-answers", json={"comparison": key, "positions": positions})
        assert response.status_code == 200, response.text
        return response.json()

    return ask


def test_the_agent_searches_by_code_and_its_words_reach_no_field_trace_or_ledger(api, asked, monkeypatch, tmp_path):  # noqa: F811
    provider = Provider(searching(FALSE, "toolu_1"), searching("Auftragstaxe " + FALSE, "toolu_2"))
    monkeypatch.setattr(analyst_api, "_provider", provider.configured(tmp_path))
    traced: list[dict] = []
    monkeypatch.setattr(analyst_api.trace, "annotate", lambda span, **attributes: traced.append(attributes))
    first = asked(["4700.00", "1368.00"])
    simple = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/search").json()
    response = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/agent")
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["schema"], body["answer_id"], body["route"], body["model"]) == ("agent-search/1", first["answer_id"], "claude", "claude-opus-5-5")
    assert (body["searched_again"], body["model_searches"], body["outcome"]) == (True, 2, "searches_used")
    assert [s["by"] for s in body["searches"]] == ["Einfache Suche", "Modell", "Modell"]
    assert all(1 <= len(s["ranks"]) <= 10 for s in body["searches"])
    assert body["searches"][0]["ranks"] == [{"rank": r["rank"], "passage_id": r["passage_id"]} for r in simple["search"]["runs"][0]["ranks"]]
    # the searches decide nothing shown: the answer is the simple search's revision 2
    answer = body["answer"]
    assert (answer["revision"], answer["model"]) == (2, "ohne Modell")
    assert answer["positions"] == simple["positions"] and answer["pair"] == simple["pair"] and answer["search"] == simple["search"]
    assert [(s["number"], s["input_tokens"], s["output_tokens"], s["cost_usd"]) for s in body["steps"]] == [(1, 1500, 100, 0.008), (2, 1500, 100, 0.008)]
    assert body["cost_usd"] == 0.016  # 1500 x 4 / 1e6 + 100 x 20 / 1e6, twice
    ledger = (tmp_path / "books" / "analyst-claude-agent-search-ledger.jsonl").read_text(encoding="utf-8")
    for text in (response.text, ledger, json.dumps(traced, ensure_ascii=False, default=str)):
        assert "99.9" not in text and "rückwirkend" not in text
    assert provider.bodies[0]["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True}


def test_without_a_provider_the_cards_stand_and_the_agent_says_so(api, asked, monkeypatch):  # noqa: F811
    def blocked():
        raise analyst_api._Refusal(503, "Claude nicht freigegeben", "the Claude route needs a key")

    monkeypatch.setattr(analyst_api, "_provider", blocked)
    first = asked(["1368.00"])
    body = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/agent").json()
    assert (body["outcome"], body["outcome_text"], body["technical"]) == ("not_configured", "Modell nicht eingerichtet oder nicht freigegeben", True)
    assert body["steps"] == [] and body["answer"]["positions"] == first["positions"]
    assert "needs a key" not in json.dumps(body) and "freigegeben" in body["outcome_text"]


def test_an_unknown_comparison_asks_no_model_and_an_unknown_answer_is_404(api, asked, monkeypatch):  # noqa: F811
    monkeypatch.setattr(analyst_api, "_provider", _fail("analyst_api._provider"))
    response = api.post("/api/v1/evidence-answers", json={"comparison": "1" * 64, "positions": ["1368.00"]})
    body = api.post(f"/api/v1/evidence-answers/{response.json()['answer_id']}/agent").json()
    assert (body["outcome"], body["searches"], body["steps"]) == ("search_unavailable", [], [])
    assert [n["code"] for n in body["answer"]["notices"]] == ["comparison_unknown"]
    assert api.post("/api/v1/evidence-answers/ea-0000000000000000/agent").status_code == 404


# --------------------------------------------------------------------------- #
# P3: the model's ordering (POST /api/v1/evidence-answers/{id}/order)
# --------------------------------------------------------------------------- #


def ordering(text: str) -> dict:
    return reply([{"type": "thinking", "thinking": "", "signature": "s"}, {"type": "text", "text": text}], "end_turn")


def test_without_two_sentences_of_one_role_nothing_is_ordered_and_no_model_asked(api, asked, monkeypatch):  # noqa: F811
    monkeypatch.setattr(analyst_api, "_provider", _fail("analyst_api._provider"))
    first = asked(["4700.00", "1368.00"])
    simple = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/search").json()
    body = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/order").json()
    assert (body["schema"], body["status"], body["origin"], body["steps"]) == ("evidence-order/1", "nothing_to_order", "fixed", [])
    assert body["answer"]["revision"] == 3 and body["answer"]["positions"] == simple["positions"]
    assert api.post("/api/v1/evidence-answers/ea-0000000000000000/order").status_code == 404


@pytest.mark.parametrize("permutation", [True, False])
def test_the_route_orders_by_a_complete_permutation_and_keeps_the_models_words_out(api, asked, monkeypatch, tmp_path, permutation):  # noqa: F811
    import test_evidence_order  # noqa: PLC0415 - its answers with two sentences of each role

    first = asked(["4700.00", "1368.00"])
    doubled = test_evidence_order.doubled("pair-a").model_copy(update={"answer_id": first["answer_id"], "revision": 3})
    monkeypatch.setattr(analyst_api, "_evidence_built", lambda *args: doubled)
    groups = test_evidence_order.evidence_order.groups(doubled)
    made = {"groups": [{"group": g["group"], "order": g["ids"][::-1]} for g in groups]}
    if not permutation:
        made["groups"][0]["why"] = FALSE
    provider = Provider(ordering(json.dumps(made)))
    monkeypatch.setattr(analyst_api, "_provider", provider.configured(tmp_path))
    traced: list[dict] = []
    monkeypatch.setattr(analyst_api.trace, "annotate", lambda span, **attributes: traced.append(attributes))
    response = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/order")
    body = response.json()
    assert body["status"] == ("ordered" if permutation else "not_a_permutation")
    assert body["content_sha256"] == test_evidence_order.evidence_order.content_sha256(doubled)
    shown = analyst_api.evidence_answer.EvidenceAnswer.model_validate(body["answer"])
    assert test_evidence_order.evidence_order.content_sha256(shown) == body["content_sha256"]
    assert (test_evidence_order.sequence(shown) != test_evidence_order.sequence(doubled)) is permutation
    assert [(s["input_tokens"], s["output_tokens"], s["cost_usd"]) for s in body["steps"]] == [(1500, 100, 0.008)]
    ledger = (tmp_path / "books" / "analyst-claude-evidence-order-ledger.jsonl").read_text(encoding="utf-8")
    for text in (response.text, ledger, json.dumps(traced, ensure_ascii=False, default=str)):
        assert "99.9" not in text and "rückwirkend" not in text
    assert "output_config" in provider.bodies[0] and "tools" not in provider.bodies[0]


# --------------------------------------------------------------------------- #
# The injection check over both model steps: a model full of false tariff sentences, as the agent's
# search arguments and final words and as the ordering result in every form the provider could
# return it, reaches no part of the product page's object, the run's ledger or a trace attribute.
# --------------------------------------------------------------------------- #

AGENT_REPLIES = {
    "false searches": lambda: (searching(FALSE, "toolu_1"), searching(FALSE + " " + FALSE, "toolu_2")),
    "false final words": lambda: (searching(FALSE, "toolu_1"), reply([{"type": "text", "text": FALSE}], "end_turn")),
    "false refusal": lambda: (reply([{"type": "text", "text": FALSE}], "refusal"),),
}


def _orderings(groups: list[dict]) -> dict[str, dict]:
    valid = {"groups": [{"group": g["group"], "order": g["ids"][::-1]} for g in groups]}
    return {
        "an extra field": ordering(json.dumps({**valid, "why": FALSE})),
        "text after the result": ordering(json.dumps(valid) + "\n" + FALSE),
        "a sentence as an id": ordering(json.dumps({"groups": [{"group": g["group"], "order": [FALSE, *g["ids"][1:]]} for g in groups]})),
        "only a sentence": ordering(FALSE),
        "a second text block": reply([{"type": "text", "text": json.dumps(valid)}, {"type": "text", "text": FALSE}], "end_turn"),
        "a refusal": reply([{"type": "text", "text": FALSE}], "refusal"),
    }


def _clean(*texts: str) -> None:
    for text in texts:
        assert "99.9" not in text and "rückwirkend" not in text and "kostet ab sofort" not in text


@pytest.mark.parametrize("case", sorted(AGENT_REPLIES))
def test_false_agent_arguments_and_words_reach_no_part_of_the_product_answer(api, asked, monkeypatch, tmp_path, case):  # noqa: F811
    provider = Provider(*AGENT_REPLIES[case]())
    monkeypatch.setattr(analyst_api, "_provider", provider.configured(tmp_path))
    traced: list[dict] = []
    monkeypatch.setattr(analyst_api.trace, "annotate", lambda span, **attributes: traced.append(attributes))
    first = asked(["4700.00", "1368.00"])
    simple = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/search").json()
    response = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/agent")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["outcome"] in {"searches_used", "finished", "refused_by_model"}
    assert {k: v for k, v in body["answer"].items() if k != "created_at"} == {k: v for k, v in simple.items() if k != "created_at"}
    ledger = (tmp_path / "books" / "analyst-claude-agent-search-ledger.jsonl").read_text(encoding="utf-8")
    _clean(response.text, ledger, json.dumps(traced, ensure_ascii=False, default=str))


@pytest.mark.parametrize("case", ["an extra field", "text after the result", "a sentence as an id", "only a sentence", "a second text block", "a refusal"])
def test_a_false_ordering_result_reaches_no_part_of_the_product_answer_and_the_order_stays_fixed(api, asked, monkeypatch, tmp_path, case):  # noqa: F811
    import test_evidence_order  # noqa: PLC0415 - its answers with two sentences of each role

    first = asked(["4700.00", "1368.00"])
    doubled = test_evidence_order.doubled("pair-a").model_copy(update={"answer_id": first["answer_id"], "revision": 3})
    monkeypatch.setattr(analyst_api, "_evidence_built", lambda *args: doubled)
    provider = Provider(_orderings(test_evidence_order.evidence_order.groups(doubled))[case])
    monkeypatch.setattr(analyst_api, "_provider", provider.configured(tmp_path))
    traced: list[dict] = []
    monkeypatch.setattr(analyst_api.trace, "annotate", lambda span, **attributes: traced.append(attributes))
    response = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/order")
    body = response.json()
    assert (body["origin"], body["origin_text"]) == ("fixed", "Feste Reihenfolge (Code)")
    assert body["status"] in {"not_a_permutation", "protocol_error", "refused_by_model"}
    shown = analyst_api.evidence_answer.EvidenceAnswer.model_validate(body["answer"])
    assert test_evidence_order.sequence(shown) == test_evidence_order.sequence(doubled)
    ledger = (tmp_path / "books" / "analyst-claude-evidence-order-ledger.jsonl").read_text(encoding="utf-8")
    _clean(response.text, ledger, json.dumps(traced, ensure_ascii=False, default=str))


def test_a_model_step_fits_the_routes_one_limit_beside_its_product_ledger(api, asked, monkeypatch, tmp_path):  # noqa: F811
    provider = Provider(searching(FALSE, "toolu_1"))
    monkeypatch.setattr(analyst_api, "_provider", provider.configured(tmp_path))
    product = tmp_path / "books" / "analyst-claude-ledger.jsonl"  # the comparison page's runs: USD 9.5 of 10
    product.parent.mkdir(parents=True)
    product.write_text("".join(json.dumps(e) + "\n" for e in (
        {"event": "books", "ledger": product.name, "budget_usd": 10.0, "time_budget_s": 600},
        {"event": "reserve", "attempt": "c1-agent-call1", "case": "c1", "condition": "agent", "call": 1,
         "question_sha256": "a" * 64, "editions": ["2026-07-01"], "reserved_usd": 9.5},
    )), encoding="utf-8")
    first = asked(["4700.00", "1368.00"])
    api.post(f"/api/v1/evidence-answers/{first['answer_id']}/search")
    agent = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/agent").json()
    ordered = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/order").json()
    assert (agent["outcome"], agent["steps"]) == ("budget", [])
    assert ordered["status"] in {"budget", "nothing_to_order"} and ordered["steps"] == []
    assert provider.bodies == []  # counted at most, never sent
    assert len(provider.counted) == 1 and "max_tokens" not in provider.counted[0]


# --------------------------------------------------------------------------- #
# Audit of 22 December 2026, B3: why a model step is not admitted. Each reason has its own code and
# text in both steps; before, all four read «Kostengrenze erreicht».
# --------------------------------------------------------------------------- #

NOT_ADMITTED = {  # the reason's code, its text without the step's own end, technical
    "budget": ("Kostengrenze erreicht", False),
    "books_other_limit": ("Kostengrenze geändert, die Kostenbücher gelten noch für die alte", True),
    "books_unreadable": ("Kostenbücher nicht lesbar", True),
    "input_too_long": ("Anfrage zu lang", False),
}


@pytest.mark.parametrize(
    ("route", "reason"),
    # the local route costs nothing: nothing is counted there and no amount is too much
    [("claude", r) for r in NOT_ADMITTED] + [("local", "books_other_limit"), ("local", "books_unreadable")],
)
def test_each_reason_a_model_step_is_not_admitted_is_named_and_nothing_is_sent_or_booked(  # noqa: PLR0913 - four fixtures and the case
    api, asked, monkeypatch, tmp_path, route, reason,  # noqa: F811 - the fixture imported above
):
    import test_evidence_order  # noqa: PLC0415 - its answers with two sentences of each role

    sent: list[dict] = []

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/count_tokens"):
            return httpx.Response(200, json={"input_tokens": 80_001 if reason == "input_too_long" else 1500})
        sent.append(json.loads(request.content))
        return httpx.Response(500)

    client = anthropic.Anthropic(api_key="test-key", base_url="http://provider.test", max_retries=0,
                                 http_client=httpx.Client(transport=httpx.MockTransport(answer)))
    monkeypatch.setattr(analyst_api.generation, "client", lambda *_, **__: client)
    monkeypatch.setattr(analyst_api.local_provider, "client", lambda *_, **__: client)
    books = tmp_path / "books"
    monkeypatch.setenv("TARIFHUB_ANALYST_BOOKS", str(books))
    monkeypatch.setenv("TARIFHUB_ANALYST_PROVIDER", route)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-secret")
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "10")
    first = asked(["4700.00", "1368.00"])
    # an earlier run opened the route's books (under USD 10 where the limit is what changes)
    product = analyst_api._provider()[3]
    opened = replace(product, limit_usd=10.0) if reason == "books_other_limit" else product
    spent = 9.9 if reason == "budget" else 0.0
    assert analyst_api._step_books(opened, route, "agent-search").reserve("as-earlier", 1, spent)
    if reason == "books_other_limit":
        monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "11")
    if reason == "books_unreadable":
        (books / f"analyst-{route}-evidence-order-ledger.jsonl").write_text("not a line of the books\n", encoding="utf-8")
    before = {p.name: p.read_bytes() for p in books.iterdir()}

    searched = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/agent").json()
    doubled = test_evidence_order.doubled("pair-a").model_copy(update={"answer_id": first["answer_id"], "revision": 3})
    monkeypatch.setattr(analyst_api, "_evidence_built", lambda *args: doubled)
    ordered = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/order").json()

    text, technical = NOT_ADMITTED[reason]
    assert (searched["outcome"], searched["outcome_text"], searched["technical"]) == (
        reason, f"{text}: kein weiterer Modellaufruf", technical)
    assert (ordered["status"], ordered["status_text"], ordered["technical"]) == (
        reason, f"{text}: feste Reihenfolge", technical)
    for facts in (searched, ordered):
        assert (facts["route"], facts["steps"], facts["cost_usd"]) == (route, [], 0.0)
        said = json.dumps({k: v for k, v in facts.items() if k != "answer"}, ensure_ascii=False)
        # no amount, path or exception text
        assert not any(word in said for word in ("USD", "limit_usd", str(tmp_path), "ledger", "budget_changed", "ValueError"))
    assert sent == []
    assert {p.name: p.read_bytes() for p in books.iterdir()} == before


# --------------------------------------------------------------------------- #
# The local route's default model (2026-12-24, ADR-033): with no setting both model steps of the
# product page ask it with its own settings; the comparison path's request is in test_analyst_api
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("tag", [None, "qwen3:4b-instruct-2507-q4_K_M"])
def test_the_agent_and_the_model_order_ask_the_local_default_with_its_settings(
    api, asked, monkeypatch, tmp_path, tag  # noqa: F811 - the fixture imported above
):
    import local_provider  # noqa: PLC0415 - only this test needs the adapter itself
    import test_evidence_order  # noqa: PLC0415 - its answers with two sentences of each role

    for name in ("AGENT_MODEL", "LOCAL_MODEL", "THINK", "MAX_OUTPUT", "TEMPERATURE", "SEED", "NUM_CTX"):
        monkeypatch.delenv(f"TARIFHUB_ANALYST_{name}", raising=False)
    if tag:
        monkeypatch.setenv("TARIFHUB_ANALYST_AGENT_MODEL", tag)
    monkeypatch.setenv("TARIFHUB_ANALYST_PROVIDER", "local")
    monkeypatch.setenv("TARIFHUB_ANALYST_BOOKS", str(tmp_path / "books"))
    sent: list[dict] = []

    def ollama(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={
            "message": {"role": "assistant", "content": "FERTIG"}, "done": True, "done_reason": "stop",
            "prompt_eval_count": 900, "eval_count": 2})

    original = local_provider.client
    monkeypatch.setattr(local_provider, "client", lambda url, **options: original(
        url, upstream=httpx.MockTransport(ollama), **options))
    first = asked(["4700.00", "1368.00"])
    searched = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/agent").json()
    assert searched["outcome"] == "finished", searched
    by_agent = len(sent)
    doubled = test_evidence_order.doubled("pair-a").model_copy(update={"answer_id": first["answer_id"], "revision": 3})
    monkeypatch.setattr(analyst_api, "_evidence_built", lambda *args: doubled)
    ordered = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/order").json()
    assert (searched["technical"], ordered["technical"]) == (False, False)
    assert 0 < by_agent < len(sent)  # both steps asked
    new = "qwen3.5:9b-q4_K_M"
    assert {r["model"] for r in sent} == {searched["model"], ordered["model"]} == {tag or new}
    assert [r.get("think", "not sent") for r in sent] == (["not sent"] if tag else [False]) * len(sent)
    limits = {r["options"]["num_predict"] for r in sent} - {1}  # 1: the count
    assert limits == {2048 if tag else 8192}
    assert {(r["options"]["num_ctx"], r["options"]["temperature"], r["options"]["seed"]) for r in sent} == {(16384, 0, 0)}
