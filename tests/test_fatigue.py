import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

from calculations import fatigue, profile
from calculations import random_vibration as rv


class FormulaTests(unittest.TestCase):
    def test_sn_line(self):
        self.assertAlmostEqual(fatigue.cycles_to_failure(100, 100, 1e7, 5), 1e7)
        self.assertAlmostEqual(fatigue.cycles_to_failure(200, 100, 1e7, 5), 1e7 / 32)

    def test_sine_far_below_resonance(self):  # no amplification: every cycle has the input level
        top, total = fatigue.sine_sweep([10, 100], [3, 3], 1e5, 10, 2, 4)
        self.assertAlmostEqual(top, 3, places=4)
        self.assertAlmostEqual(total / (81 * 7200 * 90 / math.log(10)), 1, places=4)

    def test_sine_through_resonance(self):  # closed form of the resonance integral for b = 2
        top, total = fatigue.sine_sweep([0.01, 1e5], [5, 5], 200, 10, 1, 2)
        self.assertAlmostEqual(top, 50, delta=0.1)
        exact = 25 * 200 * math.pi * 10 / 2 * 3600 / math.log(1e7)
        self.assertAlmostEqual(total / exact, 1, delta=0.001)

    def test_random_b2_is_mean_square(self):
        # For b = 2 a narrowband response gives cycles x 2 x mean square
        rms, cycles, total = fatigue.random([150, 260], [0.04, 0.04], 200, 50, 1, 2)
        self.assertAlmostEqual(total / (cycles * 2 * rms**2), 1, delta=0.03)
        self.assertAlmostEqual(cycles / 3600, 200, delta=2)

    def test_random_narrowband(self):
        for b in (4, 6.4, 10):
            rms, cycles, total = fatigue.random([150, 260], [0.04, 0.04], 200, 50, 1, b)
            rayleigh = cycles * (math.sqrt(2) * rms) ** b * math.gamma(1 + b / 2)
            self.assertAlmostEqual(total / rayleigh, 1, delta=0.08)

    def test_random_rms_matches_random_page(self):
        psd = ([20, 80, 350, 2000], [0.01, 0.04, 0.04, 0.007])
        rms, cycles, _ = fatigue.random(*psd, 200, 10, 1, 6)
        self.assertAlmostEqual(rms / rv.response(*psd, 200, 10)[0], 1, delta=0.01)
        self.assertAlmostEqual(cycles / 3600, rv.response(*psd, 200, 10)[2], places=3)


class PageTests(unittest.TestCase):
    def open(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = patch.object(profile, "FOLDER", Path(folder.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        at = AppTest.from_file(str(ROOT / "views/fatigue.py"), default_timeout=20).run()
        self.assertFalse(at.exception)
        return at

    def used(self, at):
        self.assertFalse(at.exception)
        return float(at.metric[0].value.rstrip("%"))

    def test_tests_add_up(self):
        at = self.open()
        both = self.used(at)
        at.checkbox[0].uncheck().run()
        random = self.used(at)
        at.checkbox[0].check()
        at.checkbox[1].uncheck().run()
        sine = self.used(at)
        self.assertAlmostEqual((sine + random) / both, 1, delta=0.01)
        at.checkbox[0].uncheck().run()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.metric), 0)

    def test_stress_and_failure(self):
        at = self.open()
        before = self.used(at)
        stress = next(n for n in at.number_input if n.label.startswith("Stress per G"))
        stress.set_value(2.0).run()
        self.assertAlmostEqual(self.used(at) / before / 2**6.4, 1, delta=0.02)
        next(n for n in at.number_input if n.label.startswith("Stress per G")).set_value(10.0).run()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.error), 2)
        self.assertEqual(at.metric[0].value, "Over 1000%")


if __name__ == "__main__":
    unittest.main()
