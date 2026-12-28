import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

from calculations import profile, shock
from calculations.sine import G


class FormulaTests(unittest.TestCase):
    def test_book_half_sine(self):  # Table 23.2
        up, down, _ = shock.peaks("Half-sine", 50, 0.011, [10, 75, 400], 10)
        np.testing.assert_allclose(up, [20.3, 82.5, 51.8], rtol=0.005)
        np.testing.assert_allclose(down, [17.3, 65, 4.38], rtol=0.01)

    def test_book_drop(self):  # Table 23.1, 36 inch drop
        for fn, g, inch in ((200, 543, 0.133), (600, 1630, 0.044), (1000, 2710, 0.027)):
            v, a, x = shock.drop(36 * 0.0254, fn)
            self.assertAlmostEqual(v / 0.0254, 167, delta=0.5)
            self.assertAlmostEqual(a / G / g, 1, delta=0.003)
            self.assertAlmostEqual(x / 0.0254, inch, delta=0.0006)

    def test_velocity_change_is_pulse_area(self):
        for name, (pulse, _) in shock.PULSES.items():
            x = np.linspace(0, 1, 100_001)
            self.assertAlmostEqual(
                shock.velocity_change(name, 3, 0.5) / (1.5 * np.trapezoid(pulse(x), x)), 1, places=6
            )

    def test_short_pulse_acts_as_velocity_change(self):
        for name in shock.PULSES:
            up, _, _ = shock.peaks(name, 1000, 0.0001, 10, 1000)
            v = shock.velocity_change(name, 1000, 0.0001)
            self.assertAlmostEqual(up[0] / (2 * np.pi * 10 * v), 1, delta=0.003)

    def test_step_size_does_not_matter(self):
        for name in shock.PULSES:
            a = shock.response(name, 50, 0.011, [20, 300, 1300], 10)[2]
            b = shock.response(name, 50, 0.011, [20, 300, 1300], 10, 1.5, 8000)[2]
            np.testing.assert_allclose(a.max(axis=0), b.max(axis=0), rtol=1e-3)


class PageTests(unittest.TestCase):
    def test_page(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(profile, "FOLDER", Path(folder)):
            at = AppTest.from_file(str(ROOT / "views/shock.py"), default_timeout=20).run()
            self.assertFalse(at.exception)
            value = {m.label: m.value for m in at.metric}
            self.assertEqual(value["Velocity change"], "3.43 m/s")
            self.assertEqual(value["Impact velocity"], "4.43 m/s")
            next(n for n in at.number_input if n.label.startswith("Resonance f")).set_value(75).run()
            value = {m.label: m.value for m in at.metric}
            self.assertAlmostEqual(float(value["Highest response"].split()[0]), 82.5, delta=0.4)
            for name in shock.PULSES:
                at.selectbox[0].set_value(name)
                at.selectbox[1].set_value("m/s²").run()
                self.assertFalse(at.exception)


if __name__ == "__main__":
    unittest.main()
