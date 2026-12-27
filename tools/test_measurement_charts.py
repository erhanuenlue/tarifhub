"""Tests of tools/measurement_charts.py: python3 -m unittest tools/test_measurement_charts.py"""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measurement_charts as charts

PAGE = """| Judge | Raw |
|---|---|
| astra | 0.90 |

| Judge | Kappa |
|---|---|
| astra | **0.69** |
| luna | 0.13 |

| Judge | Kappa |
|---|---|
| astra | 0.00 |
"""


class MeasurementCharts(unittest.TestCase):
    def test_every_chart_matches_its_evidence(self):
        for make in charts.CHARTS:
            chart = make()
            with self.subTest(chart.name):
                self.assertEqual((charts.OUT / f"{chart.name}.svg").read_text(encoding="utf-8"), charts.draw(chart))

    def test_reads_the_first_table_with_the_columns(self):
        with mock.patch.object(charts, "page", return_value=PAGE):
            self.assertEqual(charts.table("p.md", "Judge", "Kappa"), [{"Judge": "astra", "Kappa": "0.69"}, {"Judge": "luna", "Kappa": "0.13"}])
            with self.assertRaises(SystemExit):
                charts.table("p.md", "Judge", "Missing")

    def test_a_title_the_evidence_no_longer_carries_stops_the_run(self):
        read = charts.page
        for make, old, new in ((charts.judges, "| 0.41 |", "| 0.75 |"), (charts.search, '"decision": "H"', '"decision": "R"'),
                               (charts.false_reasons, "| 0 / 0 / 0 | 2 / 2 / 2 |", "| 0 / 1 / 0 | 2 / 2 / 2 |")):
            with self.subTest(make.__name__), mock.patch.object(charts, "page", lambda path: read(path).replace(old, new)):
                with self.assertRaisesRegex(SystemExit, "no longer carries the title"):
                    make()

    def test_a_value_beyond_its_scale_and_a_label_without_room_stop_the_run(self):
        for row in (("A", [charts.Bar(1.2, "1.2")]), ("A label that is far too long for its place", [charts.Bar(.5, "0.5")])):
            panel = charts.Panel("P", "m", [row], charts.SHARE)
            with self.subTest(row[0]), self.assertRaises(SystemExit):
                charts.draw(charts.Chart("c", "T", "l", [panel], "n", "s"))


if __name__ == "__main__":
    unittest.main()
