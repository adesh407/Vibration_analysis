import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

from calculations import iec60068 as iec
from calculations import sine


class FormulaTests(unittest.TestCase):
    def test_frequency_tolerance(self):
        for freq, expected in ((0.3, 0.05), (2, 0.2), (5, 0.5), (50, 0.5), (100, 0.5), (200, 1)):
            self.assertAlmostEqual(iec.critical_frequency_tolerance(freq), expected)

    def test_check_point_tolerance(self):
        self.assertEqual([iec.check_point_tolerance(f) for f in (500, 501)], [0.25, 0.5])

    def test_restricted_sweep_matches_dwell(self):
        for q in (1, 10, 50):  # at Q = 1 the band is wider than the restricted range
            minutes, sweeps = iec.equivalent_restricted_sweep(200, q, 360_000, 1)
            self.assertAlmostEqual(minutes, 2 * math.log2(1.5))
            t = np.linspace(0, minutes / 2, 400_001)
            f = 160 * 2**t
            low, high = sine.half_power_band(200, q)
            inside = f[(f >= low) & (f <= high)]
            cycles = inside.sum() * (t[1] - t[0]) * 60 * 2 * sweeps
            self.assertAlmostEqual(cycles / 360_000, 1, places=3)

    def test_points_in_band(self):
        for q in (5, 10, 37):
            low, high = sine.half_power_band(200, q)
            for wanted in (3, 5):
                n = iec.points_needed(200, q, 10, 500, wanted)
                self.assertEqual(iec.points_in_band(200, q, 10, 500, n), wanted)
                self.assertLess(iec.points_in_band(200, q, 10, 500, n - 1), wanted)
                f = np.geomspace(10, 500, n)
                self.assertGreaterEqual(np.sum((f >= low) & (f <= high)), wanted)

    def test_overturning_moment(self):
        self.assertAlmostEqual(iec.overturning_moment(5, 0.1, 50), 25)


class PageTests(unittest.TestCase):
    def setUp(self):
        self.at = AppTest.from_file(str(ROOT / "views/sinusoidal.py"), default_timeout=20).run()
        self.assertFalse(self.at.exception)

    def metric(self, label):
        return next(m for m in self.at.metric if m.label == label).value

    def enter(self, label, value):
        next(w for w in self.at.number_input if w.label == label).set_value(value).run()
        self.assertFalse(self.at.exception)

    def shows(self, kind, text):
        return any(text in m.value for m in getattr(self.at, kind))

    def test_dwell(self):
        self.assertEqual(self.metric("Cycles per axis"), "360,000")
        self.assertEqual(self.metric("Time to reach 10⁷ cycles"), "13.89 h")
        self.assertEqual(self.metric("Sweep range"), "160–240 Hz")
        self.enter("Dwell time (min)", 900.0)
        self.assertTrue(self.shows("warning", "more than 10⁷"))
        next(s for s in self.at.selectbox if s.label == "Dwell set by").select(
            "Number of cycles"
        ).run()
        self.enter("Target cycles", 1e7)
        self.assertEqual(self.metric("Dwell per axis"), "13.89 h")
        self.assertFalse(self.shows("warning", "more than 10⁷"))

    def test_shift(self):
        self.assertTrue(self.shows("success", "within the measurement"))
        self.enter("Frequency after (Hz)", 198.5)
        self.assertTrue(self.shows("warning", "Borderline"))
        self.enter("Frequency after (Hz)", 190.0)
        self.assertTrue(self.shows("error", "more than measurement error"))

    def test_moment(self):
        self.assertTrue(self.shows("success", "below 0.2"))
        self.assertEqual(self.metric("Horizontal test"), "24.52 N·m")
        self.enter("Part mass (kg)", 10.0)
        self.assertTrue(self.shows("info", "allowed moment"))
        for allowed, kind, text in (
            (200.0, "success", "within 50%"),
            (80.0, "warning", "over 50%"),
            (40.0, "error", "more than the shaker"),
        ):
            self.enter("Shaker's allowed moment (N·m)", allowed)
            self.assertTrue(self.shows(kind, text))

    def test_data_points(self):
        self.assertEqual(self.metric("Points in that width"), "5")
        self.enter("Data points per sweep", 50)
        self.assertTrue(self.shows("warning", "Too few points"))
        self.enter("End frequency (Hz)", 100.0)
        self.assertTrue(self.shows("markdown", "outside the range"))


if __name__ == "__main__":
    unittest.main()
