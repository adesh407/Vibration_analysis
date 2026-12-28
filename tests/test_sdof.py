import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

from calculations import sdof

LBM, LBF_PER_IN = 0.45359237, 175.126835  # kg, N/m


class FormulaTests(unittest.TestCase):
    def test_book_natural_frequency(self):  # Eq. 5.7
        fn = sdof.natural_frequency(5 * LBM, 20000 * LBF_PER_IN)
        self.assertAlmostEqual(fn, 200, delta=3)

    def test_book_isolator_stiffness(self):  # Eq. 5.27
        k = sdof.stiffness_for(5 * LBM, 30)
        self.assertAlmostEqual(k / LBF_PER_IN, 460, delta=1)

    def test_book_applied_force(self):  # Section 14.2.2; the book's plot is still building up
        fn = sdof.natural_frequency(20, 78960)
        self.assertAlmostEqual(fn, 10, places=3)
        x = 20 / 78960 * sdof.dynamic_magnification(1, 0.05)
        self.assertAlmostEqual(x * 1e3, 2.53, delta=0.01)

    def test_free_vibration_solves_equation_of_motion(self):
        fn, wn = 10, 2 * math.pi * 10
        t = np.linspace(0, 0.3, 30_001)
        for zeta in (0.05, 0.999, 1, 1.001, 3):
            with self.subTest(zeta):
                x = sdof.free_vibration(fn, zeta, 0.002, 0.1, t)
                v = np.gradient(x, t)
                a = np.gradient(v, t)
                residual = (a + 2 * zeta * wn * v + wn**2 * x)[3:-3]
                self.assertLess(np.max(np.abs(residual)) / np.max(np.abs(a)), 1e-3)
                self.assertAlmostEqual(x[0], 0.002)
                self.assertAlmostEqual((x[1] - x[0]) / t[1], 0.1, delta=0.005)

    def test_transmissibility(self):
        for zeta in (0.01, 0.1, 0.5):
            self.assertAlmostEqual(float(sdof.transmissibility(math.sqrt(2), zeta)), 1)
            curve = sdof.transmissibility(np.linspace(0.01, 3, 200_000), zeta)
            self.assertAlmostEqual(curve.max(), sdof.peak_transmissibility(zeta), places=4)
        self.assertAlmostEqual(float(sdof.transmissibility(1, 0.05)), 10, delta=0.1)

    def test_design_round_trip(self):
        for zeta in (0.001, 0.1, 1):
            for target in (0.01, 0.2, 0.99):
                r = sdof.ratio_for_transmissibility(target, zeta)
                self.assertGreater(r, math.sqrt(2))
                self.assertAlmostEqual(float(sdof.transmissibility(r, zeta)), target)

    def test_base_response_matches_complex_solution(self):  # Eq. 14.49
        wn, w, zeta = 2 * math.pi * 20, 2 * math.pi * 50, 0.1
        h = abs(1 / (wn**2 - w**2 + 2j * zeta * w * wn))
        self.assertAlmostEqual(sdof.base_relative_displacement(9.8, 50, 20, zeta), 9.8 * h)


class PageTests(unittest.TestCase):
    def page(self):
        at = AppTest.from_file(str(ROOT / "views/sdof.py"), default_timeout=20).run()
        self.assertFalse(at.exception)
        return at

    def widget(self, widgets, label):
        return next(w for w in widgets if w.label == label)

    def metric(self, at, label):
        return self.widget(at.metric, label).value

    def test_system(self):
        at = self.page()
        self.assertEqual(self.metric(at, "Natural frequency"), "10 Hz")
        self.assertEqual(self.metric(at, "Amplification factor, Q"), "10")
        for value, text in ((1.0, "Critically"), (2.0, "Overdamped")):
            self.widget(at.number_input, "Damping ratio ζ").set_value(value).run()
            self.assertFalse(at.exception)
            self.assertTrue(any(text in m.value for m in at.markdown))
        for how in ("Q", "Coefficient (N·s/m)"):
            self.widget(at.selectbox, "Damping given as").select(how).run()
            self.assertFalse(at.exception)
            self.assertAlmostEqual(float(self.metric(at, "Damping ratio")), 0.05, places=3)

    def test_isolation(self):
        at = self.page()
        self.assertEqual(self.metric(at, "Transmissibility"), "0.2")
        self.assertEqual(self.metric(at, "Isolation"), "80 %")
        self.assertEqual(len(at.success), 1)
        self.widget(at.radio, "What are you isolating?").set_value(
            "The floor from a vibrating machine"
        ).run()
        self.assertEqual(self.metric(at, "Transmitted level (peak)"), "20 N")
        self.widget(at.radio, "What do you want to do?").set_value("Check mounts I have").run()
        self.assertFalse(at.exception)
        self.widget(at.number_input, "Stiffness per mount (N/mm)").set_value(5000.0).run()
        self.assertFalse(at.exception)
        self.assertEqual(self.metric(at, "Isolation"), "None")
        self.assertEqual(len(at.error), 1)


if __name__ == "__main__":
    unittest.main()
