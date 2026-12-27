"""Tests of tools/embed_diagram_fonts.py: python3 -m unittest tools/test_embed_diagram_fonts.py"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from embed_diagram_fonts import embed, findings

DRAWING = """<?xml version="1.0" encoding="UTF-8"?>
<svg viewBox="0 0 960 400" xmlns="http://www.w3.org/2000/svg"><title>t</title><desc>d</desc>
<text x="8" y="40" font-size="16" font-family="'Geist', sans-serif">Code builds the answer</text></svg>
"""


class EmbedDiagramFonts(unittest.TestCase):
    def test_adds_the_named_font_and_the_size_once(self):
        done = embed(DRAWING)
        self.assertEqual(done.count("@font-face"), 1)
        self.assertIn('width="960" height="400"', done)
        self.assertIn("Code builds the answer</text>", done)
        self.assertEqual(embed(done), done)
        self.assertEqual(findings(done), [])

    def test_reports_what_a_reader_would_not_see_or_could_not_stop(self):
        done = embed(DRAWING)
        moving = "<style>@keyframes a{to{opacity:1}} text{animation:a 2s infinite}</style></svg>"
        for old, new, words in (
            ('font-size="16"', 'font-size="9"', ["smaller than 11"]),
            ("Code builds", "\u2603 builds", ["do not hold"]),
            ("</svg>", '<image href="https://example.org/a.png"/></svg>', ["outside the file"]),
            ("</svg>", moving, ["prefers-reduced-motion", "never ends"]),
        ):
            with self.subTest(words):
                found = "; ".join(findings(done.replace(old, new)))
                for word in words:
                    self.assertIn(word, found)


if __name__ == "__main__":
    unittest.main()
