import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

from calculations import signal_processing as sp


def sine(f, rate=1000, count=1000):
    return np.sin(2 * np.pi * f * np.arange(count) / rate)


class FormulaTests(unittest.TestCase):
    def test_whole_cycles_read_exactly(self):
        for name in sp.WINDOWS:
            f, a = sp.spectrum(3 * sine(50) + 2, 1000, name)
            self.assertEqual(f[a[10:].argmax() + 10], 50)
            self.assertAlmostEqual(a[50], 3, places=6)
            self.assertAlmostEqual(a[0], 2, places=6)

    def test_rectangular_keeps_energy(self):
        x = np.random.default_rng(0).normal(size=1001)
        _, a = sp.spectrum(x, 1000)
        self.assertAlmostEqual(a[0] ** 2 + (a[1:] ** 2).sum() / 2, np.mean(x**2))

    def test_book_alias(self):  # Figure 19.6
        self.assertAlmostEqual(sp.alias(180, 200), 20)
        f, a = sp.spectrum(sine(180, 200, 200), 200)
        self.assertEqual(f[a.argmax()], 20)
        self.assertEqual(sp.alias(50, 1000), 50)

    def test_known_window_properties(self):
        for name, reading, width in (
            ("None (rectangular)", 2 / np.pi, 1.0),
            ("Hanning", 0.8488, 1.5),
            ("Hamming", 0.8176, 1.363),
            ("Flat top", 0.999, 3.770),
        ):
            self.assertAlmostEqual(sp.worst_reading(name), reading, delta=0.002)
            self.assertAlmostEqual(sp.noise_bandwidth(name), width, delta=0.002)

    def test_hanning_rms_correction(self):  # Section 20.2.2
        w = sp.window("Hanning", 1000)
        self.assertAlmostEqual(np.sqrt(1 / np.mean(w**2)), np.sqrt(8 / 3))

    def test_trend(self):
        t = np.arange(1000) / 1000
        np.testing.assert_allclose(sp.remove_trend(t, 3 + 5 * t), 0, atol=1e-9)

    def test_filter(self):
        x = sine(10) + sine(100) + sine(400) + 4
        _, a = sp.spectrum(sp.band_filter(x, 1000, 30, 200), 1000)
        self.assertLess(max(a[0], a[10], a[400]), 0.07)
        self.assertAlmostEqual(a[100], 1, delta=0.01)
        _, a = sp.spectrum(sp.band_filter(sine(100), 1000, 100), 1000)
        self.assertAlmostEqual(a[100], 1 / np.sqrt(2))

    def test_spike_removal_leaves_clean_signals_alone(self):
        noise = np.random.default_rng(3).normal(size=1000)
        for f in (1, 7.3, 50, 123.4, 250, 333, 480):
            for scatter in (0, 0.001, 0.1, 1):
                with self.subTest(f=f, scatter=scatter):
                    x = sine(f) + scatter * noise
                    self.assertEqual(sp.remove_spikes(x)[1], 0)

    def test_cleaning_recovers_signal(self):
        rate, t, clean, raw = sp.example_signal()
        x, spikes = sp.remove_spikes(raw)
        self.assertEqual(spikes, 8)
        x = sp.band_filter(sp.remove_trend(t, x), rate, 5, 300)
        self.assertLess(np.sqrt(np.mean((x - clean) ** 2)), 0.12)
        self.assertGreater(np.sqrt(np.mean((raw - clean) ** 2)), 2)


class PageTests(unittest.TestCase):
    def test_page(self):
        at = AppTest.from_file(str(ROOT / "views/signal_processing.py"), default_timeout=20).run()
        self.assertFalse(at.exception)
        self.assertFalse(at.error)

        def box(label):
            return next(n for n in at.number_input if n.label.startswith(label))

        def value(label):
            return next(m.value for m in at.metric if m.label == label)

        self.assertEqual(value("Peak without window"), "0.64 G")
        box("Real vibration").set_value(180.0)
        box("Sample rate").set_value(200.0).run()
        self.assertEqual(value("Peak appears at"), "20 Hz")
        self.assertEqual(len(at.error), 1)
        for name in sp.WINDOWS:
            at.selectbox[0].set_value(name).run()
            self.assertFalse(at.exception)
        for step in range(3):
            at.checkbox[step].uncheck().run()
            self.assertFalse(at.exception)
        self.assertEqual(value("Raw level"), value("Cleaned level"))


if __name__ == "__main__":
    unittest.main()
