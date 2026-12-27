"""Regression tests for the bundled dataset. No extra packages needed."""
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import timezone
from pathlib import Path

from analyze import ROOT, clock, extract, hourly, load, normalize, pearson, split_sessions
from charts import draw


class TestStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load(ROOT / "observations.csv")
        cls.sessions = split_sessions(cls.rows)
        cls.hours = hourly(cls.rows)

    def test_paper_result(self):
        self.assertEqual(len(self.rows), 2173)
        self.assertAlmostEqual(pearson(self.rows), 0.67506667858, places=9)

    def test_sessions(self):
        self.assertEqual([len(s) for s in self.sessions], [454, 485, 1234])
        self.assertEqual([round(pearson(s), 4) for s in self.sessions], [0.7555, 0.6039, 0.6430])
        self.assertEqual([sum(r["aircraft_count"] >= 4 for r in s)
                          for s in self.sessions], [0, 0, 36])

    def test_time_conversion(self):
        self.assertEqual(clock(self.rows[0]).isoformat(), "2026-04-08T23:32:05+09:00")
        self.assertEqual(clock(self.rows[0], timezone.utc).hour, 14)
        for key, expected in (("mean_bad", 10), ("mean_aircraft", 11)):
            best = max((h for h in self.hours if h["n"]), key=lambda h: h[key])
            self.assertEqual(best["hour_kst"], expected)
            dates = {clock(r).date().isoformat() for r in self.rows if clock(r).hour == expected}
            self.assertEqual(dates, {"2026-05-06"})

    def test_missing_values(self):
        self.assertEqual([h["hour_kst"] for h in self.hours if not h["n"]], [22])
        self.assertIsNone(self.hours[22]["mean_bad"])
        self.assertEqual(sum(h["n_signal"] for h in self.hours), 1143)

    def test_totals(self):
        self.assertEqual(sum(r["accepted"] for r in self.rows), 527370)
        self.assertEqual(sum(r["bad"] for r in self.rows), 6315190)

    def test_duplicates(self):
        first = self.rows[0]
        self.assertEqual(normalize([first, first]), [first])
        with self.assertRaises(ValueError):
            normalize([first, dict(first, bad=first["bad"] + 1)])
        self.assertIsNone(pearson([first, first]))

    def test_json_mapping(self):
        sample = {"now": 1778065144.6, "aircraft_with_pos": 1, "aircraft_without_pos": 0,
                  "last1min": {"local": {"accepted": [55, 5], "bad": 1342,
                                          "noise": -44.4, "signal": -35.7}}}
        self.assertEqual(extract(sample), self.rows[-1])

    def test_figures(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            draw(out, self.rows, self.hours, self.sessions, clock, pearson(self.rows))
            for name in ("correlation.svg", "hourly.svg", "sessions.svg"):
                tree = ET.parse(out / name)
                self.assertTrue(tree.getroot().tag.endswith("svg"))
                if name == "correlation.svg":
                    self.assertEqual(len(tree.findall(".//{*}circle")), len(self.rows))


if __name__ == "__main__":
    unittest.main()
