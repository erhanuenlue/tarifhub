"""page.py prints what the counting scripts wrote and counts nothing itself:
python3 docs/evidence/2026-12-25-search-questions/scripts/test_page.py"""

import copy
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import page  # noqa: E402


class OnlyFormats(unittest.TestCase):
    def setUp(self):
        self.page = page.Page()
        self.page.r, self.page.after = copy.deepcopy(self.page.r), copy.deepcopy(self.page.after)

    def test_what_was_seen_after_the_run_comes_from_its_own_file(self):
        self.page.after["left_open_by_H"] = {"questions": 41, "sections": 17, "smallest_p": 0.0123}
        said = self.page.room()
        for number in ("41 von 76", "17 Abschnitten", "17 zu 0", "p = 0.0123"):
            self.assertIn(number, said)

    def test_the_lookup_on_set_b_comes_from_the_counts(self):
        self.page.r["lookup"]["set_b"]["with_position_questions"] = 23
        self.page.r["lookup"]["set_b"]["with_position_complete"] = 19
        self.assertIn("23 anderen lagen die Belege in 19 Fällen", self.page.set_b())

    def test_the_differing_sections_come_from_the_counts(self):
        self.page.main = self.page.r["rankings"]
        self.page.main["against_H"]["K"]["differing"] = 4
        self.assertIn("Nur 4 Abschnitte unterscheiden sich", self.page.intervals())


if __name__ == "__main__":
    unittest.main()
