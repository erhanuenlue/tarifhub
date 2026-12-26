"""recount.py notices a changed mark, a missing answer and an answer of another round. Standard library only, on a copy of the folder:

    python3 docs/evidence/2026-12-26-product-answers/scripts/test_recount.py
"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import recount  # noqa: E402


class Copy(unittest.TestCase):
    """A copy of the folder. Its files may be changed, and the list of hashes is left out, so that the count itself has to notice."""

    def setUp(self):
        held = tempfile.TemporaryDirectory()
        self.addCleanup(held.cleanup)
        self.folder = Path(held.name) / "copy"
        shutil.copytree(recount.FOLDER, self.folder, ignore=shutil.ignore_patterns("SHA256SUMS", "__pycache__"))

    def change(self, name, edit):
        file = self.folder / name
        held = json.loads(file.read_text(encoding="utf-8"))
        edit(held)
        file.write_text(json.dumps(held, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    def refused(self, words):
        with self.assertRaises(recount.Wrong) as caught:
            recount.counted(self.folder)
        self.assertIn(words, str(caught.exception))


class WhatTheFilesSay(Copy):
    def test_the_untouched_copy_counts(self):
        self.assertEqual(recount.counted(self.folder), recount.counted())

    def test_a_changed_mark(self):
        for name, answer in (("24-december", "4700.00"), ("round-1", "1777.00"), ("round-2", "6284.60"), ("round-3", "1314.00")):
            with self.subTest(name):
                self.setUp()

                def turn(held, answer=answer):
                    marks = held["answers"][answer]
                    marks["vollstaendig"] = "nein" if marks["vollstaendig"] == "ja" else "ja"
                    marks["bemerkung"] = "Ein Satz fehlt."

                self.change(f"{name}/export.json", turn)
                self.refused("his message")

    def test_two_marks_changed_against_each_other(self):
        """The sums stay the same. His message names the positions with a «nein»."""

        def turn(held):
            one, other = held["answers"]["1653.00"], held["answers"]["1777.00"]
            one["vollstaendig"], other["vollstaendig"], other["bemerkung"] = "ja", "nein", one["bemerkung"]

        self.change("round-1/export.json", turn)
        self.refused("his message names")

    def test_a_changed_remark(self):
        self.change("round-3/export.json", lambda held: held["answers"]["1314.00"].update(bemerkung="Alles klar."))
        self.assertNotEqual(recount.differences(self.folder), [])

    def test_a_nein_without_his_reason(self):
        self.change("round-1/export.json", lambda held: held["answers"]["1653.00"].update(bemerkung=""))
        self.refused("no reason")

    def test_a_mark_that_is_no_mark(self):
        self.change("round-1/export.json", lambda held: held["answers"]["1777.00"].update(korrekt="meistens"))
        self.refused("meistens")

    def test_a_missing_mark(self):
        self.change("round-1/export.json", lambda held: held["answers"]["1777.00"].pop("korrekt"))
        self.refused("1777.00")

    def test_a_missing_answer(self):
        for name, answer in (("24-december", "1368.00"), ("round-1", "suche-6299.50"), ("round-2", "6284.60"), ("round-3", "1314.00")):
            with self.subTest(name):
                self.setUp()
                self.change(f"{name}/export.json", lambda held, answer=answer: held["answers"].pop(answer))
                self.refused(answer)

    def test_a_missing_answer_that_the_hashes_miss_as_well(self):
        """The draw still names it."""
        for file in ("export", "state"):
            self.change(f"round-2/{file}.json", lambda held: held.get("answers", held).pop("6284.60"))
        self.refused("6284.60")

    def test_an_answer_of_another_round(self):
        """The same position as it read in round 2, put into round 3."""
        other = json.loads((self.folder / "round-2/export.json").read_text(encoding="utf-8"))["answers"]["1374.00"]
        self.change("round-3/export.json", lambda held: held["answers"].update({"1374.00": other}))
        self.refused("1374.00")

    def test_an_answer_of_round_1_among_the_six_of_24_december(self):
        """The six carry no hash in their export. An answer of a later round does, or was judged after that export."""
        other = json.loads((self.folder / "round-1/export.json").read_text(encoding="utf-8"))["answers"]["1012.00"]
        for name, entry in (("with its hash", other), ("without it", {k: v for k, v in other.items() if k != "hash"})):
            with self.subTest(name):
                self.setUp()
                self.change("24-december/export.json", lambda held, entry=entry: held["answers"].update({"1012.00": entry}))
                self.refused("1012.00")

    def test_an_answer_that_this_round_did_not_show(self):
        other = json.loads((self.folder / "round-2/export.json").read_text(encoding="utf-8"))["answers"]["1474.10"]
        self.change("round-3/export.json", lambda held: held["answers"].update({"1474.10": other}))
        self.refused("1474.10")

    def test_the_export_of_another_round(self):
        shutil.copyfile(self.folder / "round-2/export.json", self.folder / "round-3/export.json")
        self.refused("round-3")


class TheEarlierCount(unittest.TestCase):
    def test_rounds_2_and_3_agree_with_the_count_made_before(self):
        """earlier-count.json was made outside this repository, by other code."""
        rounds, held = recount.counted()["rounds"], recount.load(recount.FOLDER, "earlier-count.json")
        second, third = held["round_2"], held["round_3"]
        for mark in recount.MARKS:
            both = [rounds["round-1"]["groups"]["all"][mark], rounds["round-2"]["groups"]["again"][mark]]
            self.assertEqual(both, second["teil_a"][mark])
            self.assertEqual(rounds["round-2"]["groups"]["new"][mark], second["teil_b"][mark])
            for group, part in (("again", "teil_a"), ("changed", "teil_c")):
                self.assertEqual(rounds["round-3"]["groups"][group][mark], third[part]["runde_3"][mark])
            for group, part in (("new", "teil_b"), ("lowered", "teil_d")):
                self.assertEqual(rounds["round-3"]["groups"][group][mark], third[part][mark])
            for way in ("nein_zu_ja", "ja_zu_nein"):
                self.assertEqual(sorted(recount.counted()["turned"][mark][way]), sorted(second["wechsel"][mark][way]))
        self.assertEqual({n: a["bemerkung"] for n, a in rounds["round-3"]["answers"].items() if a["bemerkung"]}, third["bemerkung_bei_drei_ja"])
        self.assertEqual({n: a["bemerkung"] for n, a in rounds["round-2"]["answers"].items() if a["bemerkung"]}, {n: v["begruendung"] for n, v in second["nein"].items()})


class ThePage(Copy):
    def test_it_agrees_with_the_files(self):
        self.assertEqual(recount.differences(), [])

    def test_a_changed_number_in_a_sentence(self):
        page = self.folder / "README.md"
        text = page.read_text(encoding="utf-8")
        for right, wrong in (("131 Positionen", "132 Positionen"), ("5 von 5 und 1 von 1", "6 von 6")):
            with self.subTest(right):
                self.assertIn(right, text)
                page.write_text(text.replace(right, wrong), encoding="utf-8")
                self.assertNotEqual(recount.differences(self.folder), [])

    def test_no_percentage_stands_in_the_counted_parts(self):
        for name, part in recount.parts(recount.counted()).items():
            words = "\n".join(line for line in part.splitlines() if "«" not in line)  # his own remarks may hold one
            self.assertNotRegex(words, r"\d ?%|Prozent", name)


if __name__ == "__main__":
    unittest.main()
