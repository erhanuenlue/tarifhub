"""All choices in these tests belong to a synthetic one-sentence fixture."""

import unittest
from pathlib import Path
from unittest.mock import patch

import sheet


class SheetTest(unittest.TestCase):
    def setUp(self):
        self.fixture = sheet.read(Path(__file__).parent / "fixtures" / "sheet.json")
        self.records = [
            dict(self.fixture, route="local", way="einfach", agent=None),
            dict(self.fixture, route="local", way="agent"),
            dict(self.fixture, route="local", way="agent"),
            dict(self.fixture, route="claude", way="agent", agent={"searches": [{}]}),
        ]
        self.passages = {
            "baseline": {"page": 3, "text": "Passage eins", "bag_url": "https://example.org/test.pdf"},
            "extra": {"page": 8, "text": "Passage zwei", "bag_url": "https://example.org/test.pdf"},
        }
        self.prior = {self.identity(): {"rows": ["F01"], "ticks": ["belegt"]}}

    def identity(self):
        return next(sheet.cards(self.fixture["answer"], self.fixture["state"]))[0]

    def plan(self):
        with (
            patch.object(sheet, "QUESTIONS", ("4700.00",)),
            patch.object(sheet, "previous", return_value=self.prior),
            patch.object(sheet, "bridges", return_value={"synthetic": {"bridge"}}),
        ):
            return sheet.plan(self.records, self.passages, 42)

    def test_carry_over_only_for_same_target_text_and_source(self):
        unit = self.fixture["state"]["units"][0]
        block = self.fixture["answer"]["positions"][0]
        unit["text"] = "Ein Beispielsatz.\nVon der Suche gefunden: kein Teil"
        self.assertIn(self.identity(), self.prior)
        unit["text"] = "Ein anderer Satz."
        self.assertNotIn(self.identity(), self.prior)
        unit["text"] = "Ein Beispielsatz."
        block["position"] = "1368.00"
        self.assertNotIn(self.identity(), self.prior)
        block["position"] = "4700.00"
        block["elements"][0]["sources"][0]["page"] = 5
        self.assertNotIn(self.identity(), self.prior)

    def test_rank_and_origin_hidden(self):
        data = self.plan()
        text = sheet.render(data)
        self.assertIn("Herkunft verdeckt", text)
        self.assertIn("Passage zwei", text)
        self.assertIn("S. 8", text)
        for token in ("extra", "baseline", "agent_only", "claude", "Von der Suche gefunden", "[x]"):
            self.assertNotIn(token, text)
        self.assertEqual(sheet.summarize(data)["A"], 1)
        self.assertEqual(sheet.summarize(data)["C"], 2)
        self.assertEqual(data["key"]["excluded"]["4700.00"]["only_in_bridge"], 1)
        by_id = {r["passage_id"]: r for r in data["key"]["C"]}
        self.assertEqual(by_id["baseline"]["simple_rank"], 2)
        self.assertEqual(by_id["extra"]["additional_hits"][0]["rank"], 3)
        self.assertIn("#page=8", text)

    def test_check_and_count(self):
        data = self.plan()
        blank = sheet.render(data)
        filled = blank.replace("[ ] brauchbar", "[X] brauchbar").replace("[ ] fehlt in", "[x] fehlt in")
        totals = sheet.count(data, sheet.checked_votes(data, filled))["total"]
        self.assertEqual(totals["A"]["not_supported"], 0)
        self.assertEqual(totals["A"]["sources"], 1)
        self.assertEqual(totals["B"], {"rows": 1, "vollständig": 0, "brauchbar": 1})
        self.assertEqual(totals["C"]["agent_only"]["fehlt in der Antwort"], 1)
        self.assertEqual(totals["C_by_route"]["local"]["agent_only"]["rows"], 1)
        self.assertEqual(totals["C_by_route"]["claude"]["agent_only"]["rows"], 0)
        self.assertEqual(totals["C_by_route"]["claude"]["simple"]["rows"], 1)
        for invalid in [
            blank,
            filled.replace("[ ] unklar", "[x] unklar"),
            filled + "\n",
            filled.replace("Passage eins", "Etwas anderes"),
            filled.replace("belegt", "falsch"),
        ]:
            with self.assertRaises(ValueError):
                sheet.checked_votes(data, invalid)

    def test_both_copies_must_match_the_blank_and_keep_their_own_counts(self):
        data = self.plan()
        first = sheet.render(data).replace("[ ] fehlt in", "[x] fehlt in")
        row = next(c["row"] for c in data["key"]["C"] if c["origin"] == "agent_only")
        final = first.replace(f"{row} [x] fehlt in der Antwort · [ ]", f"{row} [ ] fehlt in der Antwort · [x]")
        result = sheet.count_versions(data, first, final)
        self.assertEqual(list(result["changed"]), [row])
        self.assertEqual(result["version_1"]["total"]["C"]["agent_only"]["fehlt in der Antwort"], 1)
        self.assertEqual(result["version_2"]["total"]["C"]["agent_only"]["fehlt in der Antwort"], 0)
        self.assertEqual(result["version_2"]["total"]["C"]["simple"]["fehlt in der Antwort"], 1)
        self.assertEqual(result["version_2"]["missing"][0]["passage_id"], "baseline")
        self.assertEqual(len(result["version_1"]["missing"]), 2)
        for copies in [(first + " ", final), (first, final + " ")]:
            with self.assertRaises(ValueError):
                sheet.count_versions(data, *copies)

    def test_approved_expansion_includes_all_61_and_samples_20_of_44(self):
        rows = [
            {"question": "4700.00", "passage_id": f"p{i}", "origin": "agent_only" if i < 61 else "simple"}
            for i in range(105)
        ]
        with patch.object(sheet, "candidates", return_value=(rows, {})):
            data = self.plan()
            self.assertEqual(data, self.plan())
        counts = sheet.summarize(data)
        self.assertEqual(counts["sample"]["agent_only"], {"eligible": 61, "selected": 61})
        self.assertEqual(counts["sample"]["simple"], {"eligible": 44, "selected": 20})
        self.assertEqual(counts["C"], 81)
        self.assertEqual(len({row["passage_id"] for row in data["key"]["C"]}), 81)

    def test_cap_samples_only_simple_rows_and_is_reproducible(self):
        with patch.object(sheet, "LIMIT", 1):
            first = self.plan()
            self.assertEqual(first, self.plan())
            self.assertEqual(first["key"]["sample"]["simple"], {"eligible": 1, "selected": 0})
            self.assertEqual(first["key"]["C"][0]["passage_id"], "extra")


if __name__ == "__main__":
    unittest.main()
