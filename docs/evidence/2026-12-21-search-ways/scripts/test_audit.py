"""Guard and cost regression tests, with invented usage and no network calls."""

import unittest

import audit
from live.register import order


class AuditTests(unittest.TestCase):
    def test_price(self):
        usage = {
            "input_tokens": 1000,
            "output_tokens": 100,
            "cache_creation_input_tokens": 100,
            "cache_creation_1h_input_tokens": 40,
            "cache_read_input_tokens": 1000,
            "us_inference": True,
        }
        prices = {
            "input": 4,
            "output": 20,
            "cache_write_5m": 5,
            "cache_write_1h": 8,
            "cache_read": 0.2,
        }
        self.assertEqual(audit.price(usage, prices), 0.007502)
        with self.assertRaises(ValueError):
            audit.price(dict(usage, cache_creation_1h_input_tokens=101), prices)

    def test_schedule(self):
        rows = order()
        self.assertEqual(len(rows), 72)
        self.assertEqual([r["route"] for r in rows], ["local"] * 36 + ["claude"] * 36)
        for offset in range(0, 72, 12):
            block = rows[offset : offset + 12]
            self.assertEqual(len({r["selection"] for r in block}), 6)
            for a, b in zip(block[::2], block[1::2]):
                self.assertEqual(a["selection"], b["selection"])
                self.assertEqual(
                    [a["way"], b["way"]],
                    (
                        ["agent", "einfach"]
                        if offset % 36 == 12
                        else ["einfach", "agent"]
                    ),
                )

    def test_halt(self):
        failed = {"route": "local", "failure": "technical"}
        ok = {"route": "local"}
        self.assertIsNone(audit.halt([failed, ok, failed, failed], 24))
        self.assertIsNone(
            audit.halt([failed, failed, dict(failed, route="claude")], 24)
        )
        self.assertEqual(audit.halt([failed] * 3, 0), "three technical failures")
        self.assertEqual(audit.halt([ok], 25), "budget")
        self.assertEqual(audit.halt([dict(ok, stop="H1"), ok], 0), "H1")

    def test_provider(self):
        manifest = {"routes": {"local": {"model": "example"}}}
        answer = {"mode": "LIVE", "model": "ohne Modell"}
        facts = {
            "model": "example",
            "route": "local",
            "outcome": "finished",
            "steps": [{"model": "example"}],
        }
        record = {
            "route": "local",
            "answer": answer,
            "agent": facts,
            "state": {"mode": "LIVE"},
        }
        self.assertIsNone(audit.provider(record, manifest))
        for field, value in (
            ("model", "other"),
            ("route", "claude"),
            ("outcome", "model_mismatch"),
            ("steps", [{"model": "other"}]),
        ):
            self.assertEqual(
                audit.provider(dict(record, agent={**facts, field: value}), manifest),
                "unexpected agent model",
            )
        answer["mode"] = "Mock"
        self.assertEqual(
            audit.provider(record, manifest), "unexpected answer mode or model"
        )
