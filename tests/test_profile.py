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
from calculations.sine import G

# Made-up levels, not from a standard
STEPS = ([20, 60, 200, 200, 400], [10, 90, 90, 50, 50])


class FormulaTests(unittest.TestCase):
    def test_level_at(self):
        self.assertAlmostEqual(profile.level_at(*STEPS, 100), 90)
        self.assertEqual(profile.level_at(*STEPS, 200), 90)  # higher side of the step
        self.assertAlmostEqual(profile.level_at(*STEPS, 201), 50)
        # 10 to 90 over 20 to 60 Hz is a slope of 2, which is constant displacement
        self.assertAlmostEqual(profile.level_at(*STEPS, 40), 40)

    def test_curve(self):
        f, a = profile.curve(*STEPS)
        self.assertTrue(np.all(np.diff(f) >= 0))
        np.testing.assert_allclose((f[0], f[-1], a.max()), (20, 400, 90))
        self.assertEqual(sorted({round(v) for v in a[np.isclose(f, 200)]}), [50, 90])

    def test_csv_round_trip(self):
        data = profile.write_csv(*STEPS, {"rate": 0.5, "hours": 22.0, "source": "Test: A"})
        freqs, levels, settings = profile.read_csv(data)
        np.testing.assert_allclose((freqs, levels), STEPS)
        self.assertEqual(settings, {"rate": 0.5, "hours": 22.0, "source": "Test: A"})

    def test_csv_from_excel(self):
        text = "# hours: 8;\r\nFrequency;Level (m/s²)\r\n10;5\r\n20;6\r\n;\r\n"
        freqs, levels, settings = profile.read_csv(text.encode("cp1252"))
        self.assertEqual((list(freqs), list(levels)), ([10, 20], [5, 6]))
        self.assertEqual(settings, {"hours": 8})
        levels = profile.read_csv(b"Hz,Level (G)\n10,1\n20,2\n")[1]
        np.testing.assert_allclose(levels, [G, 2 * G])

    def test_bad_csv(self):
        for text in ("", "a,b\n1,2\n", "10,5\n20,6\n30,7\n", "f,a\n1,x\n2,3\n", "f,a\n1\n2,3\n",
                     "# hours: x\nf,a\n1,2\n2,3\n", "# rate: 0\nf,a\n1,2\n2,3\n"):
            with self.subTest(text), self.assertRaises(ValueError):
                profile.read_csv(text.encode())

    def test_bad_profiles(self):
        profile.check(*STEPS)
        nan = float("nan")
        for freqs, levels in (([10], [1]), ([10, 20], [1, nan]), ([0, 20], [1, 1]),
                              ([20, 10], [1, 1]), ([10, 20, 20, 20, 30], [1] * 5),
                              ([10, 10, 20], [1, 2, 2]), ([10, 20], [1, 0])):
            with self.subTest(freqs), self.assertRaises(ValueError):
                profile.check(freqs, levels)

    def test_local_profiles_are_valid(self):
        for name, path in profile.saved_profiles().items():
            with self.subTest(name):
                profile.check(*profile.read_csv(path.read_bytes())[:2])


class PageTests(unittest.TestCase):
    def open(self, files):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, data in files.items():
            (Path(folder.name) / f"{name}.csv").write_bytes(data)
        patcher = patch.object(profile, "FOLDER", Path(folder.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        at = AppTest.from_file(str(ROOT / "views/sinusoidal.py"), default_timeout=20).run()
        at = self.widget(at.radio, "Test level type").set_value("Stepped profile").run()
        self.assertFalse(at.exception)
        return at

    def widget(self, widgets, label):
        return next(w for w in widgets if w.label == label)

    def metric(self, at, label):
        return self.widget(at.metric, label).value

    def test_saved_profile(self):
        at = self.open({"Location": profile.write_csv(*STEPS, {"rate": 0.5, "hours": 10.0})})
        self.assertEqual(self.metric(at, "Time per axis"), "10 h")
        self.assertEqual(self.widget(at.number_input, "Sweep rate (octaves/min)").value, 0.5)
        self.assertEqual(self.metric(at, "Input at resonance"), f"{90 / G / 2**0.5:.4g} Grms")
        self.widget(at.number_input, "Resonance frequency (Hz)").set_value(300.0).run()
        self.assertEqual(self.metric(at, "Input at resonance"), f"{50 / G / 2**0.5:.4g} Grms")
        # Switching source must reset the rate and duration, and going back must restore them
        source = self.widget(at.selectbox, "Mounting location or profile")
        source.select("My own table").run()
        self.assertFalse(at.exception)
        self.assertEqual(self.widget(at.number_input, "Sweep rate (octaves/min)").value, 1)
        self.widget(at.radio, "Test level type").set_value("Single level").run()
        self.assertEqual(self.metric(at, "Crossover frequency"), "59.57 Hz")

    def test_location_table(self):
        text = "# source: Test, 1\nPlace,Level\n\"Engine, big\",5\nBody,\n"
        at = self.open({"_locations": text.encode("utf-8-sig")})
        table = next(d.value for d in at.dataframe if "Place" in d.value.columns)
        self.assertEqual(table.values.tolist(), [["Engine, big", "5"], ["Body", "–"]])
        self.assertTrue(any("Source: Test, 1." in c.value for c in at.caption))
        options = self.widget(at.selectbox, "Mounting location or profile").options
        self.assertEqual(options, ["My own table", "Upload a CSV file"])

    def test_without_saved_profiles(self):
        at = self.open({})
        self.assertFalse(any("by mounting location" in m.value for m in at.markdown))
        self.assertEqual(self.metric(at, "Input at resonance"), f"{50 / G / 2**0.5:.4g} Grms")
        self.widget(at.selectbox, "Mounting location or profile").select("Upload a CSV file").run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Choose a CSV" in m.value for m in at.info))

    def test_broken_file(self):
        at = self.open({"Broken": b"f,a\n1,x\n2,3\n"})
        self.assertTrue(any("cannot be used" in m.value for m in at.error))


if __name__ == "__main__":
    unittest.main()
