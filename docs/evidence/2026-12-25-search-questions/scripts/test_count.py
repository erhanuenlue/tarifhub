"""The counting rules on invented passages and rankings: python3 docs/evidence/2026-12-25-search-questions/scripts/test_count.py"""

import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import count  # noqa: E402

IN_FORCE = "Diese Änderungen treten per 1. Juli in Kraft."
PASSAGES = [
    {"id": "a", "section": "2.1", "text": f"2.1 Erster Der Grund ist die Kosten- entwicklung. {IN_FORCE}"},
    {"id": "b", "section": "2.2", "text": "2.2 Zweiter Ein langer Satz beginnt hier und"},
    {"id": "c", "section": "2.2", "text": f"endet auf der nächsten Seite. {IN_FORCE}"},
    {"id": "d", "section": "3.1", "text": "3.1 Dritter Etwas anderes."},
]


def asked(name: str, section: str, *sentences: str) -> dict:
    return {
        "id": name,
        "section": f"2026-07-01 {section}",
        "places": [count.places(PASSAGES, section, s) for s in sentences],
    }


def outcome(section: str, base: bool, arm: bool, name: str = "q") -> dict:
    return {"id": name, "section": section, "H": base, "R": arm}


class Places(unittest.TestCase):
    def test_white_space_and_hyphenation_belong_to_the_comparison_and_nothing_else_does(self):
        self.assertEqual(count.places(PASSAGES, "2.1", "Der Grund ist die Kostenentwicklung."), [("a",)])
        self.assertEqual(count.places(PASSAGES, "2.1", "Der  Grund ist die Kosten-Entwicklung."), [])

    def test_a_sentence_split_over_two_passages_needs_both_and_ranks_with_the_later_one(self):
        split = count.places(PASSAGES, "2.2", "Ein langer Satz beginnt hier und endet auf der nächsten Seite.")
        self.assertEqual(split, [("b", "c")])
        self.assertEqual(count.rank(split, ["b", "a", "d", "c"]), 4)
        self.assertEqual(count.rank(split, ["c", "b", "a", "d"]), 2)
        self.assertIsNone(count.rank(split, ["b", "a", "d"]))

    def test_the_same_words_in_another_section_do_not_count(self):
        own = count.places(PASSAGES, "2.2", IN_FORCE)
        self.assertEqual(own, [("c",)])
        self.assertEqual(count.rank(own, ["a", "d", "b", "c"]), 4)

    def test_a_sentence_that_stands_twice_in_its_section_counts_from_the_better_place(self):
        twice = [*PASSAGES, {"id": "e", "section": "2.2", "text": IN_FORCE}]
        self.assertEqual(count.rank(count.places(twice, "2.2", IN_FORCE), ["e", "a", "c"]), 1)


class Complete(unittest.TestCase):
    def test_a_question_of_several_sentences_with_one_missing_is_not_complete(self):
        q = asked("q", "2.2", "Ein langer Satz beginnt hier und endet auf der nächsten Seite.", IN_FORCE)
        ranking = ["c", "a", "b", "d"]
        self.assertEqual([count.rank(p, ranking) for p in q["places"]], [3, 1])
        self.assertFalse(count.complete(q["places"], ranking, 2))
        self.assertTrue(count.complete(q["places"], ranking, 3))
        self.assertEqual(count.recall(q["places"], ranking, 2), Fraction(1, 2))

    def test_the_cut_off_takes_the_last_rank_it_names(self):
        ranking = ["d", "b", "c", "x", "a", "y"]
        place = count.places(PASSAGES, "2.1", IN_FORCE)
        self.assertTrue(count.complete([place], ranking, 5))
        self.assertFalse(count.complete([place], ranking, 4))


class Sections(unittest.TestCase):
    def test_the_section_is_the_unit_over_all_its_questions(self):
        rows = [
            outcome("s1", False, True), outcome("s1", False, True), outcome("s1", True, False),  # +1/3: won once
            outcome("s2", True, False), outcome("s2", False, True),  # evens out: tied
            outcome("s3", True, False), outcome("s4", True, True),
        ]
        values = count.by_section(rows, "R")
        self.assertEqual(values, {"s1": Fraction(1, 3), "s2": 0, "s3": -1, "s4": 0})
        self.assertEqual(count.signs(values), (1, 1, 2))

    def test_equal_ranks_leave_an_arm_without_any_difference_undecided(self):
        rows = [outcome(f"s{n}", n % 2 == 0, n % 2 == 0) for n in range(39)]
        got = count.compare(rows, "R", seed=1, draws=200)
        self.assertEqual((got["won"], got["lost"], got["tied"]), (0, 0, 39))
        self.assertEqual((got["p"], got["difference"], got["interval"]), (1.0, 0, [0, 0]))
        self.assertTrue(got["fewer_than_six_differ"])

    def test_the_sign_test_is_exact_and_two_sided(self):
        self.assertEqual(count.sign_test(6, 0), Fraction(1, 32))
        self.assertEqual(count.sign_test(0, 6), Fraction(1, 32))
        self.assertEqual(count.sign_test(5, 0), Fraction(1, 16))
        self.assertEqual(count.sign_test(8, 1), Fraction(20, 512))
        self.assertEqual(count.sign_test(3, 3), 1)
        self.assertEqual(count.sign_test(0, 0), 1)

    def test_fewer_than_six_differing_sections_never_reach_the_level(self):
        rows = [outcome(f"s{n}", False, n < 5) for n in range(39)]
        got = count.compare(rows, "R", seed=1, draws=200)
        self.assertTrue(got["fewer_than_six_differ"])
        self.assertGreater(got["p"], 0.05)

    def test_holm_takes_the_smaller_p_twice_and_never_falls_below_it(self):
        self.assertEqual(count.holm({"K": Fraction(1, 100), "R": Fraction(4, 100)}), {"K": Fraction(2, 100), "R": Fraction(4, 100)})
        self.assertEqual(count.holm({"K": Fraction(3, 100), "R": Fraction(2, 100)}), {"K": Fraction(4, 100), "R": Fraction(4, 100)})
        self.assertEqual(count.holm({"K": Fraction(1, 2), "R": Fraction(1)}), {"K": Fraction(1), "R": Fraction(1)})

    def test_the_interval_draws_whole_sections_and_repeats_with_its_seed(self):
        rows = [outcome(f"s{n // 2}", False, n % 4 == 0) for n in range(40)]
        first = count.compare(rows, "R", seed=20261225, draws=2000)
        self.assertEqual(first["interval"], count.compare(rows, "R", seed=20261225, draws=2000)["interval"])
        self.assertLessEqual(first["interval"][0], first["difference"])
        self.assertGreaterEqual(first["interval"][1], first["difference"])
        same = [outcome("only", False, True), outcome("only", False, False)]
        self.assertEqual(count.compare(same, "R", seed=1, draws=50)["interval"], [1, 1])


class Decision(unittest.TestCase):
    @staticmethod
    def facts(**changed) -> dict:
        good = {"p_holm": 0.01, "won": 12, "lost": 1, "complete10": 60, "complete10_H": 58, "complete5": 50,
                "by_set": {"A": {"won": 6, "lost": 1}, "B": {"won": 7, "lost": 2}}}
        return good | changed

    def test_clearly_better_needs_all_three_conditions(self):
        self.assertEqual(count.judged(self.facts()), "better")
        self.assertEqual(count.judged(self.facts(p_holm=0.05)), "open")
        self.assertEqual(count.judged(self.facts(complete10=57)), "open")
        self.assertEqual(count.judged(self.facts(by_set={"A": {"won": 1, "lost": 2}, "B": {"won": 9, "lost": 0}})), "open")
        self.assertEqual(count.judged(self.facts(won=1, lost=12)), "worse")

    def test_the_standard_stays_unless_an_arm_is_clearly_better(self):
        weak, strong = self.facts(p_holm=0.4), self.facts()
        self.assertEqual(count.decide({"K": weak, "R": weak}), "H")
        self.assertEqual(count.decide({"K": self.facts(won=1, lost=12), "R": weak}), "H")
        self.assertEqual(count.decide({"K": weak, "R": strong}), "R")
        self.assertEqual(count.decide({"K": strong, "R": self.facts(complete5=51)}), "R")
        self.assertEqual(count.decide({"K": strong, "R": strong}), "K")


class Lookup(unittest.TestCase):
    def test_a_position_is_named_by_its_number_or_a_short_designation(self):
        position = {"position": "1314.00", "designation": "Ferritin"}
        self.assertTrue(count.names("Die Position 1314.00 bleibt.", position))
        self.assertTrue(count.names("Das ferritin wird gemessen.", position))
        self.assertFalse(count.names("Position 1314.001 oder 21314.00", {"position": "1314.00", "designation": "x" * 41}))
        self.assertFalse(count.names("Eisen", {"position": "1.00", "designation": "Eisen"}))  # five letters


class Described(unittest.TestCase):
    def test_a_question_that_does_not_count_is_on_no_clock_either(self):
        rows = [{"question": n, "form": f, "arm": "R", "seconds": s} for n, f, s in
                (("q1", "main", 1.0), ("q2", "main", 3.0), ("n02", "main", 90.0), ("q1", "product", 80.0))]
        self.assertEqual(count.seconds(rows, {"q1", "q2"})["R"], {"median": 2.0, "largest": 3.0})

    def test_a_number_is_no_word_of_five_letters(self):
        asked_ = [{"question": "Wie viele Taxpunkte gibt 4707.10?", "evidence": [{"text": "4707.10 gibt 13 Taxpunkte"}]}]
        self.assertEqual(count.overlap(asked_), {"all_words": 60.0, "words_of_five_letters_or_more": 50.0})


if __name__ == "__main__":
    unittest.main()
