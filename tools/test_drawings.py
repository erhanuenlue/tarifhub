"""Tests of tools/drawings/:

uv run --python 3.12 --no-project --with-requirements tools/drawings/requirements.txt python -m unittest tools/test_drawings.py
"""

import base64
import itertools
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent / "drawings"))
import decision
import draw
import equal
import evidence
import index
import judges
import measure

RUN = f"{evidence.RUNS}/V02.json"
AGAIN = "docs/evidence/2026-12-28-judge-remeasure/results.json"
STEP = f"{evidence.NOTEBOOK}/schritt-"
# One changed place per evidence file: (drawing, file, what stands there, what a changed file would say).
CHANGED = (
    ("ai-pipeline", RUN, '"elapsed_ms": 62590', '"elapsed_ms": 63590'),
    ("ai-pipeline", f"{STEP}09.json", '"from_value": "21.6"', '"from_value": "22.6"'),
    ("agent-decision", f"{evidence.RUNS}/V04.json", '"claude-opus-5-5"', '"claude-opus-5-6"'),
    ("agent-decision", "tools/commentary_rag/evidence_agent.py", "GENERATION_CALLS = 3", "GENERATION_CALLS = 4"),
    ("pdf-to-vector", f"{STEP}04.json", '"analyst_index_v3_page": 13', '"analyst_index_v3_page": 14'),
    ("judge-models", evidence.JUDGES, "| carbon | reasoning | 0.80 | 0.41 |", "| carbon | reasoning | 0.80 | 0.61 |"),
    ("judge-models", evidence.SECOND, "| astra | 13 von 20 | 0.36 |", "| astra | 13 von 20 | 0.63 |"),
    ("judge-models", AGAIN, '"nein": 0', '"nein": 1'),
    ("released-statements", evidence.SHEET, "[x] teilweise", "[x] belegt"),
    ("released-statements", evidence.RATINGS, "33 der 35 Bemerkungen", "32 der 35 Bemerkungen"),
    ("schritte", f"{STEP}07.json", '"aussagen": 17', '"aussagen": 18'),
    ("datenmodell", f"{STEP}03.json", "0.0058079375885427", "0.0068079375885427"),
)


def faults(name: str) -> list[str]:
    """What the check says about one drawing; an evidence file that no longer fits stops it, which counts as well."""
    rel = next(rel for rel in draw.DRAWINGS if Path(rel).stem == name)
    try:
        return draw.drawing(rel)[1]
    except (SystemExit, KeyError, ValueError) as stopped:
        return [str(stopped) or "stopped"]


class Drawings(unittest.TestCase):
    def test_every_drawing_is_the_one_its_script_makes_and_holds(self):
        for rel in draw.DRAWINGS:
            with self.subTest(rel):
                svg, found = draw.drawing(rel)
                self.assertEqual(found, [])
                self.assertEqual(
                    draw.without_fonts((draw.ROOT / rel).read_text(encoding="utf-8")), draw.without_fonts(svg)
                )
                self.assertEqual(svg, draw.drawing(rel)[0], "the same input gives the same file")

    def test_a_changed_evidence_file_turns_the_check_red(self):
        read = evidence.text
        for name, path, old, new in CHANGED:
            with self.subTest(f"{name}: {path}"):
                self.assertIn(old, read(path), "the test looks for a place that is no longer there")
                with mock.patch.object(
                    evidence,
                    "text",
                    lambda p, path=path, old=old, new=new: read(p).replace(old, new) if p == path else read(p),
                ):
                    self.assertNotEqual(faults(name), [])

    def test_a_changed_ranking_turns_the_picture_of_equal_amounts_red(self):
        changed = evidence.counted().replace("109 of 114", "108 of 114")
        self.assertNotEqual(changed, evidence.counted())
        with mock.patch.object(evidence, "counted", return_value=changed):
            self.assertNotEqual(faults("agent-equal-passages"), [])

    def test_a_figure_that_only_the_drawing_knows_is_a_fault(self):
        for rel, (script, build) in draw.DRAWINGS.items():
            with self.subTest(rel):
                for words in ("Tested on 12 more answers.", "Tested on three more answers."):
                    fig = build()
                    fig.text(40, 40, words)
                    self.assertIn(
                        f"a figure without evidence: {words!r}", evidence.FACTS[Path(rel).stem](script).faults(fig)
                    )

    def test_a_sentence_that_leaves_the_drawing_is_a_fault(self):
        fig = judges.build()
        fig.b = [line for line in fig.b if "0.83, 0.69, 0.69" not in line]
        self.assertTrue(any(fault.startswith("not in the drawing") for fault in evidence.judges(judges).faults(fig)))

    def test_two_figures_that_change_places_are_a_fault(self):
        for rel, one, two in (
            (f"{draw.DOCS}/released-statements.svg", "36", "31"),  # the legend
            (f"{draw.DOCS}/pdf-to-vector.svg", "8", "6"),  # page_count and page in the rows of the tables
            (f"{draw.DOCS}/ai-pipeline.svg", "21.6", "16.6"),  # the old and the new value of a position
            (f"{draw.DOCS}/agent-equal-passages.svg", "109 of 114", "112 of 114"),  # two rows under the plot
        ):
            with self.subTest(rel):
                script, build = draw.DRAWINGS[rel]
                fig = build()
                other = {f">{one}</text>": f">{two}</text>", f">{two}</text>": f">{one}</text>"}
                fig.b, before = [re.sub("|".join(map(re.escape, other)), lambda m, to=other: to[m[0]], x) for x in fig.b], fig.b
                self.assertNotEqual(fig.b, before)
                self.assertNotEqual(evidence.FACTS[Path(rel).stem](script).faults(fig), [])

    def test_figures_that_change_places_between_tables_panels_or_marks_are_a_fault(self):
        """Each figure still stands beside words that fit it somewhere in the drawing, but not here."""
        for name, *pairs in (
            ("pdf-to-vector", (("fe1856df…", 1), ("e9b02f4b…", 0))),  # the two checksums of the passage table
            ("agent-equal-passages", (("109 of 114", 0), ("177 of 210", 0))),  # one row of the two panels
            ("released-statements", (("36", 0), ("31", 0)), (("fully supported", 0), ("partly", 0))),  # the legend
        ):
            with self.subTest(name):
                script, build = draw.DRAWINGS[f"{draw.DOCS}/{name}.svg"]
                fig = build()
                at = lambda words, nth, fig=fig: [k for k, x in enumerate(fig.b) if f">{words}</text>" in x][nth]
                for (one, i), (two, j) in pairs:
                    a, b = at(one, i), at(two, j)
                    fig.b[a] = fig.b[a].replace(f">{one}<", f">{two}<")
                    fig.b[b] = fig.b[b].replace(f">{two}<", f">{one}<")
                self.assertNotEqual(evidence.FACTS[name](script).faults(fig), [])

    def test_no_two_texts_of_a_drawing_can_change_places_unseen(self):
        """Every pair, in all eight drawings. Two full lines, such as the title and a note, may: each says all it means itself."""
        for rel, (script, build) in draw.DRAWINGS.items():
            with self.subTest(rel):
                units, facts = evidence.texts(build()), evidence.FACTS[Path(rel).stem](script)
                self.assertEqual(facts.misplaced(units), [])
                unseen = []
                for (i, one), (j, two) in itertools.combinations(enumerate(units), 2):
                    if one != two and min(len(one), len(two)) <= 45:
                        other = [*units]
                        other[i], other[j] = two, one
                        if not facts.misplaced(other):
                            unseen.append((one, two))
                self.assertEqual(unseen, [])

    def test_a_mark_that_shows_another_value_is_a_fault(self):
        """What is drawn is read back: a point through its ticks, a box through the legend, a curve through its two ends."""
        for name, old, new in (
            ("agent-equal-passages", "L162.4 221.1", "L162.4 211.1"),  # one point of the curve
            ("agent-equal-passages", 'cx="162.429" cy="221.053"', 'cx="162.429" cy="211.053"'),  # one dot on it
            ("agent-equal-passages", 'cx="280.071"', 'cx="290.071"'),  # the median of the agent
            ("released-statements", '"f-half s-ink" x="215.301"', '"f-ground s-ink" x="215.301"'),  # one of the legend
            ("released-statements", '"f-half s-ink" x="485.1"', '"f-ground s-ink" x="485.1"'),  # one statement
            ("judge-models", 'cx="439.1"', 'cx="449.1"'),  # kappa of one judge
            ("ai-pipeline", "M480 457C536 457", "M480 442C536 442"),  # one citation
            ("pdf-to-vector", '"s-mark" d="M770.6 ', '"s-line" d="M770.6 '),  # the place of the passage in a ranking
        ):
            with self.subTest(f"{name}: {old}"):
                script, build = draw.DRAWINGS[f"{draw.DOCS}/{name}.svg"]
                fig = build()
                fig.b, before = [line.replace(old, new) for line in fig.b], fig.b
                self.assertNotEqual(fig.b, before, "the test looks for a mark that is no longer there")
                self.assertNotEqual(evidence.FACTS[name](script).faults(fig), [])

    def test_a_text_or_a_mark_at_another_place_on_the_sheet_is_a_fault(self):
        """The order of drawing stays, only the place changes: two figures trade their rows, a line starts at another passage."""
        place = re.compile(r' x="[^"]+" y="[^"]+"')
        for name, one, two in (
            ("agent-equal-passages", ">109 of 114</text>", ">112 of 114</text>"),
            ("released-statements", ">10 of 10</text>", ">8 of 8</text>"),
            ("ai-pipeline", 'd="M138 373H424"', 'd="M138 382H424"'),  # from the first passages to the model
        ):
            with self.subTest(name):
                rel = f"{draw.DOCS}/{name}.svg"
                script, build = draw.DRAWINGS[rel]
                fig = build()
                i = next(k for k, line in enumerate(fig.b) if one in line)
                if one.startswith(">"):
                    j = next(k for k, line in enumerate(fig.b) if two in line)
                    a, b = place.search(fig.b[i])[0], place.search(fig.b[j])[0]
                    self.assertNotEqual(a, b)
                    fig.b[i], fig.b[j] = fig.b[i].replace(a, b), fig.b[j].replace(b, a)
                else:
                    fig.b[i] = fig.b[i].replace(one, two)
                with mock.patch.dict(draw.DRAWINGS, {rel: (script, lambda fig=fig: fig)}):
                    self.assertNotEqual(draw.drawing(rel)[1], [])

    def test_a_label_and_its_figure_that_trade_places_in_a_script_are_a_fault(self):
        """What a script calls a figure comes from the evidence too: the script swaps two of its own words, and the check sees it."""
        words = index.EN
        swapped = words | dict(numbers=words["waynote"][2], waynote=(*words["waynote"][:2], words["numbers"]))
        with mock.patch.object(index, "EN", swapped):
            self.assertNotEqual(evidence.index(index).faults(index.build(index.EN)), [])
        (one, topic, *a), (two, other, *b) = measure.ROWS[0], measure.ROWS[-1]
        with mock.patch.object(measure, "ROWS", [(one, other, *a), *measure.ROWS[1:-1], (two, topic, *b)]):
            self.assertNotEqual(evidence.measure(measure).faults(measure.build()), [])
        fig = equal.build()
        fig.d = fig.d.replace("Claude 112", "·").replace("Qwen3.5-9B 153", "Claude 112").replace("·", "Qwen3.5-9B 153")
        self.assertNotEqual(evidence.equal(equal).faults(fig), [])

    def test_a_picture_nobody_has_looked_at_is_a_fault(self):
        """Any changed word, also one without a figure: the names of two tables of the index."""
        rel = f"{draw.DOCS}/pdf-to-vector.svg"
        first, second, *rest = index.EN["about"]
        with mock.patch.object(index, "EN", index.EN | dict(about=(second, first, *rest))):
            self.assertNotEqual(draw.drawing(rel)[1], [])

    def test_a_line_that_leaves_a_quotation_is_a_fault(self):
        fig = index.build(index.EN)
        fig.b = [line for line in fig.b if index.QUOTE[5] not in line]
        self.assertNotEqual(evidence.index(index).faults(fig), [])

    def test_a_judge_under_another_models_name_is_a_fault(self):
        (first, second, *others) = judges.ROWS
        swapped = ((first[0], second[1], *first[2:]), (second[0], first[1], *second[2:]), *others)
        with mock.patch.object(judges, "ROWS", swapped):
            self.assertNotEqual(faults("judge-models"), [])

    def test_a_curve_that_is_not_the_counted_one_is_a_fault(self):
        x, day, curve, *rest = equal.P[0]
        other = ((x, day, [curve[0], curve[0], *curve[2:]], *rest), *equal.P[1:])
        with mock.patch.object(equal, "P", other):
            self.assertNotEqual(faults("agent-equal-passages"), [])

    def test_a_selection_under_the_wrong_heading_is_a_fault(self):
        rows = list(measure.ROWS)
        rows[2], rows[3] = rows[3], rows[2]
        with mock.patch.object(measure, "ROWS", rows):
            self.assertNotEqual(faults("released-statements"), [])

    def test_a_missing_mark_of_a_statement_or_a_passage_is_a_fault(self):
        for kind, mark in (("a statement", "<circle "), ("a passage", 'stroke-width="3"')):
            with self.subTest(kind):
                fig = decision.build()
                del fig.b[max(i for i, line in enumerate(fig.b) if mark in line)]
                self.assertNotEqual(evidence.decision(decision).faults(fig), [])

    def test_the_judges_without_the_second_rating_name_no_second_person(self):
        fig = judges.build(second=False)
        self.assertEqual(evidence.judges(judges, second=False).faults(fig), [])
        words = f"{fig.t} {fig.d} {' '.join(fig.b)}".lower()
        for gone in (
            "second person",
            "two people",
            "tariff experience",
            "0.36",
            "0.30",
            "0.45",
            "26 december",
            "11 and 26",
        ):
            self.assertNotIn(gone, words)

    def test_the_notebook_shows_the_two_pictures_of_its_folder(self):
        book = json.loads(evidence.text("notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb"))
        shown = [o["data"].get("image/png", "") for c in book["cells"] for o in c.get("outputs", []) if "data" in o]
        for name in ("schritte", "datenmodell"):
            png = (draw.ROOT / draw.NOTEBOOK / f"{name}.png").read_bytes()
            self.assertEqual(shown.count(base64.b64encode(png).decode()), 1, name)
            size = [int.from_bytes(png[at : at + 4], "big") for at in (16, 20)]
            fig = draw.DRAWINGS[f"{draw.NOTEBOOK}/{name}.svg"][1]()
            self.assertEqual(size, [1920, 2 * fig.H], f"{name}: png.mjs writes it from the drawing")

    def test_only_the_bytes_of_the_fonts_are_left_out_of_the_comparison(self):
        svg = draw.drawing(f"{draw.DOCS}/judge-models.svg")[0]
        self.assertNotEqual(draw.without_fonts(svg), draw.without_fonts(svg.replace("0.69", "0.68")))
        self.assertGreater(len(svg), len(draw.without_fonts(svg)))
        self.assertIn("a script", draw.refused(svg.replace("</svg>", "<script/></svg>")))


if __name__ == "__main__":
    unittest.main()
