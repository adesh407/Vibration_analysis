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

from calculations import profile
from calculations import random_vibration as rv
from calculations.sine import G

NAVMAT = ([20, 80, 350, 2000], [0.01, 0.04, 0.04, 0.007])


class FormulaTests(unittest.TestCase):
    def test_book_overall_level(self):  # Table 21.1
        self.assertAlmostEqual(rv.psd_rms(*NAVMAT), 6.06, delta=0.01)

    def test_book_response(self):  # Eq. 21.20 and Section 21.8
        self.assertAlmostEqual(rv.miles_rms(200, 10, 0.04), 11.2, delta=0.05)
        rms, rate, stress_rate = rv.response(*NAVMAT, 200, 10)
        self.assertAlmostEqual(rms, 11.2, delta=0.2)
        self.assertAlmostEqual(stress_rate, 200, delta=4)

    def test_book_crest_factor(self):  # Eq. 18.11
        self.assertAlmostEqual(rv.expected_crest_factor(600 * 60), 4.71, delta=0.005)

    def test_book_rayleigh(self):  # Table 18.3
        for sigma, percent in ((1, 60.65), (2, 13.53), (3, 1.11), (4, 0.034)):
            self.assertAlmostEqual(rv.cycles_above(100, sigma), percent, delta=0.006)

    def test_integrals_match_numerical(self):
        freqs, psd = [10, 50, 50, 300, 900], [2, 2, 0.5, 0.5 * 6**-1, 3]
        f, y = profile.curve(freqs, psd, 20_000)
        w = 2 * math.pi * f
        for exact, values in (
            (rv.psd_rms(freqs, psd), y),
            (rv.velocity_rms(freqs, psd), y / w**2),
            (rv.displacement_rms(freqs, psd), y / w**4),
        ):
            self.assertAlmostEqual(math.sqrt(np.trapezoid(values, f)) / exact, 1, places=5)

    def test_response_matches_fine_grid(self):
        for fn, q in ((30, 5), (200, 10), (200, 200), (1999, 50), (5000, 10)):
            with self.subTest(fn=fn, q=q):
                f, y = profile.curve(*NAVMAT, 200_000)
                r, d = f / fn, (f / fn / q) ** 2
                exact = math.sqrt(np.trapezoid(y * (1 + d) / ((1 - r**2) ** 2 + d), f))
                self.assertAlmostEqual(rv.response(*NAVMAT, fn, q)[0] / exact, 1, places=3)

    def test_csv_units(self):
        for heading in ("PSD (G²/Hz)", "G^2/Hz", "Grms2/Hz"):
            data = f"Hz,{heading}\n20,0.01\n80,0.04\n".encode()
            np.testing.assert_allclose(
                profile.read_csv(data, profile.RANDOM)[1], [0.01 * G**2, 0.04 * G**2]
            )
        saved = profile.write_csv([20, 80], [1, 4], {}, profile.RANDOM)
        np.testing.assert_allclose(profile.read_csv(saved, profile.RANDOM)[1], [1, 4])

    def test_local_profiles_match_stated_level(self):
        for name, path in profile.saved_profiles(profile.RANDOM).items():
            with self.subTest(name):
                freqs, psd, settings = profile.read_csv(path.read_bytes(), profile.RANDOM)
                profile.check(freqs, psd)
                stated = settings["source"].split("stated ")[1].split(" ")[0]
                self.assertAlmostEqual(rv.psd_rms(freqs, psd) / float(stated), 1, delta=0.005)


class PageTests(unittest.TestCase):
    def open(self, files):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        (Path(folder.name) / "random").mkdir()
        for name, data in files.items():
            (Path(folder.name) / "random" / f"{name}.csv").write_bytes(data)
        patcher = patch.object(profile, "FOLDER", Path(folder.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        at = AppTest.from_file(str(ROOT / "views/random_vibration.py"), default_timeout=20).run()
        self.assertFalse(at.exception)
        return at

    def metric(self, at, label):
        return next(m for m in at.metric if m.label == label).value

    def test_own_table(self):
        at = self.open({})
        self.assertEqual(self.metric(at, "Overall level"), "6.058 Grms")
        self.assertEqual(self.metric(at, "Total test time"), "24 h")
        next(r for r in at.radio if r.label == "Table unit").set_value("PSD ((m/s²)²/Hz)").run()
        self.assertFalse(at.exception)
        self.assertEqual(self.metric(at, "Overall level"), "6.058 Grms")
        next(n for n in at.number_input if n.label.startswith("Resonance")).set_value(5e3).run()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.warning), 1)

    def test_saved_profile(self):
        data = profile.write_csv([10, 110], [G**2, G**2], {"hours": 3.0}, profile.RANDOM)
        at = self.open({"Place": data})
        self.assertEqual(self.metric(at, "Overall level"), "10 Grms")
        self.assertEqual(self.metric(at, "Total test time"), "9 h")

    def test_broken_file(self):
        at = self.open({"Bad": b"f,a\n1,x\n2,3\n"})
        self.assertEqual(len(at.error), 1)
        self.assertEqual(len(at.metric), 0)


if __name__ == "__main__":
    unittest.main()
