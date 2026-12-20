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

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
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
    assert [e["event"] for e in events] == ["books", "reserve", "settle"]
    assert (events[1]["reserved_usd"], events[2]["cost_usd"]) == (4.4352, 0.0)
