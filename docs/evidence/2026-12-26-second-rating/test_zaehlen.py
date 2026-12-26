"""python3 -m unittest test_zaehlen, in this folder."""

import copy
import json
import unittest
from pathlib import Path

import zaehlen

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "summen.json").read_text(encoding="utf-8"))
PAGE = (HERE / "README.md").read_text(encoding="utf-8")


class Counting(unittest.TestCase):
    def test_known_kappa(self):
        self.assertAlmostEqual(zaehlen.kappa([[20, 5], [10, 15]]), 0.4)
        self.assertIsNone(zaehlen.kappa([[7, 0], [0, 0]]))

    def test_sums_agree_and_stand_in_the_page(self):
        self.assertEqual(zaehlen.contradictions(DATA), [])
        self.assertEqual(zaehlen.missing(DATA, PAGE), [])

    def test_a_moved_verdict_is_found(self):
        for name in DATA["tabellen"]:
            changed = copy.deepcopy(DATA)
            changed["tabellen"][name][0][0] -= 1
            changed["tabellen"][name][0][1] += 1
            self.assertTrue(zaehlen.contradictions(changed), name)
            self.assertTrue(zaehlen.missing(changed, PAGE), name)

    def test_a_changed_control_or_model_is_found(self):
        changed = copy.deepcopy(DATA)
        changed["kontrolle_fachperson"].update(nein=19, ja=1)
        changed["modelle_gegen_fachperson"]["astra"]["alle_40"]["kappa"] = 0.61
        self.assertEqual(len(zaehlen.missing(changed, PAGE)), 2)

    def test_a_changed_later_count_is_found(self):
        changed = copy.deepcopy(DATA)
        changed["nachtraeglich"]["fruehere_20"]["ohne"][0] = 4
        self.assertEqual(len(zaehlen.contradictions(changed)), 1)
        self.assertEqual(len(zaehlen.missing(changed, PAGE)), 1)


if __name__ == "__main__":
    unittest.main()
