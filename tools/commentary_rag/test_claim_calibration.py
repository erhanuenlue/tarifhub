"""Offline tests for claim_calibration: the development set's join, the split, the budget and the
pre-registered choice. Every run, passage and reading here is invented; no real run record is
read and nothing is sent."""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claim_calibration as cc
import httpx
import pytest


def _write_set(tmp_path: Path) -> tuple[Path, Path]:
    """A published results file of two runs (one without statements) and one local record."""
    answer = {
        "status": "partial",
        "claims": [{"text": "A steigt.", "citations": ["x/p1"]}],
        "missing_evidence": ["Es fehlt B."],
    }
    results = {
        "runs": [
            {
                "run_id": "run-a",
                "arm": "A0",
                "question": "Q1",
                "statements": [
                    {
                        "id": "s1",
                        "where": "claims",
                        "verdict": "T",
                        "check": "shown",
                        "text": "A steigt.",
                    },
                    {
                        "id": "s2",
                        "where": "missing_evidence",
                        "verdict": "F",
                        "check": "shown",
                        "text": "Es fehlt B.",
                    },
                ],
            },
            {"run_id": "run-b", "arm": "A0", "question": "Q2", "statements": []},
        ]
    }
    record = {
        "answer": answer,
        "record": {"supplied": ["x/p1", "x/p2"]},
        "passages": [
            {"passage_id": "x/p1", "text": "A steigt, weil B."},
            {"passage_id": "x/p2", "text": "Anderes."},
        ],
    }
    (tmp_path / "A0-s1" / "runs").mkdir(parents=True)
    (tmp_path / "A0-s1" / "runs" / "run-a.json").write_text(json.dumps(record), "utf-8")
    (tmp_path / "results.json").write_text(json.dumps(results), "utf-8")
    return tmp_path / "results.json", tmp_path


def test_the_set_joins_each_labelled_statement_to_its_place_and_its_passages(tmp_path):
    results, root = _write_set(tmp_path)

    (run,) = cc.load(results, root)

    assert [(s.id, s.where, s.index, s.label) for s in run.statements] == [
        ("s1", "claims", 0, "T"),
        ("s2", "missing_evidence", 0, "F"),
    ]
    assert run.supplied == ("x/p1", "x/p2")
    assert run.texts["x/p1"] == "A steigt, weil B."


def test_the_halves_depend_on_the_run_ids_only():
    runs = [cc.DevRun(f"ca-{n}", "A0", "Q1", {}, (), {}, ()) for n in range(7)]

    first, second = cc.halves(runs)

    assert len(first) == 4 and len(second) == 3
    assert cc.halves(list(reversed(runs))) == (first, second)


def _reading(spread: dict, passages=("x/p1",)) -> dict:
    return {"passages": list(passages), "spread": spread, "reason": None}


def test_the_choice_takes_the_threshold_with_the_fewest_errors_on_the_first_half(tmp_path):
    results, root = _write_set(tmp_path)
    runs = cc.load(results, root)
    # luna: the true claim supports at 0.65; the false entry holds by both passages, at 0.85 and
    # 0.95 (luna misses the error)
    raw = {
        "run-a": {
            "wording_sha256": "w",
            "judges": {
                "luna": {
                    "latency_s": 1.0,
                    "cost_usd": 0.0,
                    "readings": {
                        "claims:0": [
                            _reading({"supports": 0.65, "contradicts": 0.05, "says_nothing": 0.3})
                        ],
                        "missing_evidence:0": [
                            _reading({"supports": 0.85, "contradicts": 0.15, "says_nothing": 0}),
                            _reading(
                                {"supports": 0.95, "contradicts": 0.05, "says_nothing": 0},
                                ("x/p2",),
                            ),
                        ],
                    },
                }
            },
        }
    }

    low = cc.outcomes(runs, raw, {"luna": 0.6})
    assert low == {"s1": "confirmed", "s2": "confirmed"}
    assert cc.confusion(runs, low, shown_only=True)["errors"] == 1
    # only 0.9 leaves the false entry unconfirmed: no error, at the price of the true claim
    assert cc.choose_threshold(runs, raw, "luna") == 0.9
    assert cc.outcomes(runs, raw, {"luna": 0.9}) == {"s1": "unconfirmed", "s2": "unconfirmed"}


def test_the_budget_refuses_a_request_over_its_cap_and_books_the_usage_of_one_it_sent(tmp_path):
    sent = []

    def provider(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"model": "m", "usage": {"input_tokens": 1000}})

    ledger = tmp_path / "ledger.jsonl"
    budget = cc.Budget(
        httpx.MockTransport(provider),
        {"api.example": Decimal("0.0021")},
        {"m": (Decimal("1"), Decimal("0"))},
        ledger,
    )
    client = httpx.Client(transport=budget)

    client.post("https://api.example/v1/x", json={"model": "m"})  # ceiling 2014 bytes: USD 0.002
    with pytest.raises(cc.BudgetRefused):
        client.post("https://api.example/v1/x", json={"model": "m", "input": "x" * 100})

    assert len(sent) == 1
    (row,) = [json.loads(line) for line in ledger.read_text("utf-8").splitlines()]
    assert (row["cost_usd"], row["basis"]) == ("0.001", "usage")
    again = cc.Budget(
        httpx.MockTransport(provider),
        {"api.example": Decimal("0.0021")},
        {"m": (Decimal("1"), Decimal("0"))},
        ledger,
    )
    assert again.spent["api.example"] == Decimal("0.001")  # the ledger counts after a restart
