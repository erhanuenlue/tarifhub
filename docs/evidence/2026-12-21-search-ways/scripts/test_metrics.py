"""Constructed facts, no provider, index or product import."""

from __future__ import annotations

import json
import unittest
from itertools import product
from pathlib import Path

import metrics
import recount

FIXTURE = Path(__file__).with_name("fixtures") / "metrics.json"


def sample():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def agent_run(record, *requests):
    start = record["answer"]["search"]["runs"][0]["ranks"]
    searches = [{"status": "ranked", "ranks": start}]
    for ids in requests:
        searches.append({
            "status": "ranked" if ids else "refused_repeat",
            "ranks": [{"rank": i, "passage_id": p} for i, p in enumerate(ids, 1)],
        })
    paid = record["route"] == "claude"
    price = 0.00008 if paid else 0
    steps = min(2, len(requests) + 1)
    found = any(r["passage_id"] == "p12" for s in searches for r in s["ranks"])
    record.update(way="agent", label="LIVE", agent={
        "route": record["route"], "technical": False, "searches": searches, "allowed_searches": 2,
        "model_requests": len(requests), "model_searches": sum(bool(r) for r in requests),
        "outcome": "searches_used" if len(requests) == 2 else "finished",
        "after": [{"approval": "A", "found": "alle Teile"},
                  {"approval": "B", "found": "alle Teile" if found else "einzelne Teile"},
                  {"approval": "C", "found": "alle Teile" if found else "kein Teil"}],
        "cost_usd": price * steps, "cost_complete": True,
        "steps": [{"cost_basis": "usage" if paid else "lokal, keine Kosten",
                   "cost_usd": price, "input_tokens": 10, "output_tokens": 2,
                   "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}] * steps,
    })
    return record


def grid():
    records = []
    for route, q, way, n in product(metrics.ROUTES, metrics.QUESTIONS, metrics.WAYS, metrics.ROUNDS):
        r = sample()
        r.update(route=route, selection=q, way=way, round=n, tag=f"{route}-{q}-{way}-{n}", server_ms=n * 2)
        if q == "pair-b":
            r["answer"]["search"]["runs"][0]["ranks"][-1]["passage_id"] = "p12"
        if way == "agent":
            if n == 3 or n == 2 and route == "local":
                agent_run(r)
            else:
                agent_run(r, ["p12"], ["p1"])
        records.append(r)
    return records


class MetricsTest(unittest.TestCase):
    def test_explain_a_passage_already_used_in_the_answer(self):
        details = recount.displayed(sample()["answer"])["example"]
        self.assertEqual(details["check"]["state"], "complete")
        self.assertEqual(details["by_passage"]["p12"], {"rank": None, "shown": ["B", "C"]})
        self.assertEqual(details["by_passage"]["p4"], {"rank": 4, "shown": ["B"]})

    def test_offline_complete_rank_differs_from_first_rank(self):
        answers = {"q": sample()["answer"]}
        order = [f"p{i}" for i in range(1, 13)]
        m = metrics.offline(answers, {"q": order})["q"]
        self.assertEqual((m["units"], m["sentences"], m["fully_found"], m["beyond_10"]), (5, 3, 1, 2))
        self.assertEqual(m["first"], {"A": 2, "B": 4, "C": 12})
        self.assertEqual(m["complete"], {"A": 2, "B": 12, "C": 12})
        self.assertEqual(m["mrr"], 0.25)
        for broken in (order[:-1], order[::-1]):
            with self.assertRaises(ValueError):
                metrics.offline(answers, {"q": broken})

    def test_identity_includes_rendered_order_source_and_status(self):
        a = metrics.identity(sample())
        r = sample()
        r["answer"].update(answer_id="other", created_at="later")
        self.assertEqual(a, metrics.identity(r))
        r["state"]["units"].reverse()
        self.assertNotEqual(a, metrics.identity(r))
        r = sample()
        r["answer"]["positions"][0]["elements"][0]["sources"][0]["page"] += 1
        self.assertNotEqual(a, metrics.identity(r))
        r = sample()
        r["answer"]["positions"][0]["check"]["state"] = "incomplete"
        self.assertNotEqual(a, metrics.identity(r))

    def test_complementary_passages_and_repeats_consume_rank_slots(self):
        m = metrics.measure(agent_run(sample(), ["p2", "p12"], ["p12", "p1"]))
        self.assertEqual((m["necessary"], m["unnecessary"], m["missed"]), (1, 1, 0))
        self.assertEqual((m["initial"], m["fully_found"], len(m["passages"])), (1, 3, 11))
        self.assertAlmostEqual(m["mrr"], (1/2 + 1/4 + 1/12) / 3)
        m = metrics.measure(agent_run(sample(), ["p2"], ["p3"]))
        self.assertEqual((m["necessary"], m["improved"], m["missed"]), (2, False, 0))

    def test_refusal_not_executed_and_gap_missed_on_voluntary_stop(self):
        m = metrics.measure(agent_run(sample(), []))
        self.assertEqual((m["requested"], m["searches"], m["refused"], m["missed"]), (1, 0, 1, 1))
        self.assertEqual(metrics.measure(sample())["missed"], 0)
        r = agent_run(sample())
        r["agent"]["after"][1]["found"] = "alle Teile"
        with self.assertRaises(ValueError):
            metrics.measure(r)

    def test_hypotheses_denominators_resources_and_stability(self):
        result = metrics.aggregate(grid()[::-1])
        self.assertEqual(result["H1"]["agent"], 36)
        self.assertEqual(result["H1"]["einfach"], 36)
        local, paid = (result["routes"][route] for route in metrics.ROUTES)
        self.assertFalse(local["H2"]["pass"])
        self.assertEqual((paid["H2"]["met"], paid["H2"]["questions"], paid["H2"]["runs"]), (5, 5, 15))
        self.assertEqual((paid["H3"]["zero_requests"], paid["H3"]["runs"], paid["H3"]["pass"]), (1, 3, False))
        cell = paid["questions"]["pair-a"]
        self.assertEqual(cell["stability"]["fully_found"], [3, 3, 1])
        self.assertEqual(cell["stability"]["distinct_passage_sets"], 2)
        self.assertEqual(paid["agent"]["gaps_closed"], 20)
        self.assertEqual(paid["stable_questions"]["passage_sets"], 1)
        self.assertEqual(paid["stable_questions"]["fully_found"], 1)
        self.assertEqual(cell["agent"]["search_counts"], [1, 0, 2])
        self.assertEqual(cell["agent"]["server_ms"], {"n": 3, "min": 2, "median": 4, "max": 6, "total": 12})
        self.assertEqual(cell["agent"]["input_tokens"]["total"], 50)
        self.assertEqual(result["cost_usd"], 0.0024)
        self.assertEqual(local["agent"]["cost_usd"]["total"], 0)

    def test_refutation_is_not_a_missing_run(self):
        runs = grid()
        runs[-1]["state"]["units"][2]["text"] = "different"
        runs[-4]["state"]["units"][2]["text"] = "also different"
        h1 = metrics.aggregate(runs)["H1"]
        self.assertFalse(h1["pass"])
        self.assertEqual(h1["mismatches"], [runs[-4]["tag"], runs[-1]["tag"]])
        for bad in (runs[:-1], runs + [runs[0]], [*runs[1:], dict(runs[0], label="dry")]):
            with self.assertRaises(ValueError):
                metrics.aggregate(bad)


if __name__ == "__main__":
    unittest.main()
