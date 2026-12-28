import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

from calculations import sine


class FormulaTests(unittest.TestCase):
    def test_book_titan_example(self):  # Eq. 13.8
        x = sine.peak_amplitudes("Acceleration", 5 * sine.G, 11)["Displacement"]
        self.assertAlmostEqual(x / sine.INCH, 0.40, delta=0.005)

    def test_book_ship_example(self):  # Eq. 13.9
        x = sine.peak_amplitudes("Acceleration", 0.2, 0.2)["Displacement"]
        self.assertAlmostEqual(x * 100, 12.7, delta=0.05)

    def test_every_quantity_round_trips(self):
        expected = sine.peak_amplitudes("Displacement", 0.002, 50)
        for quantity, peak in expected.items():
            for other, value in sine.peak_amplitudes(quantity, peak, 50).items():
                self.assertAlmostEqual(value, expected[other])

    def test_waveforms_match_peaks_rms_and_derivatives(self):
        t = np.linspace(0, 0.1, 100_001)
        waves = sine.waveforms(0.002, 50, t)
        peaks = sine.peak_amplitudes("Displacement", 0.002, 50)
        for q, wave in waves.items():
            self.assertAlmostEqual(np.max(np.abs(wave)) / peaks[q], 1, places=5)
            rms = math.sqrt(np.mean(wave[:-1] ** 2))
            self.assertAlmostEqual(rms * sine.TO_PEAK["RMS"] / peaks[q], 1, places=5)
        for a, b in (("Displacement", "Velocity"), ("Velocity", "Acceleration")):
            error = np.gradient(waves[a], t)[1:-1] - waves[b][1:-1]
            self.assertLess(np.max(np.abs(error)) / peaks[b], 1e-5)

    def test_histogram(self):
        _, share = sine.sine_histogram()
        self.assertAlmostEqual(share.sum(), 1)
        self.assertEqual(share.argmax() % (len(share) - 1), 0)  # an end bin

    def test_beat(self):  # Section 13.4
        self.assertEqual(sine.beat_frequency(583, 691), 108)
        signal, envelope = sine.beat_signal(1, 583, 0.5, 691, np.linspace(0, 0.05, 5001))
        self.assertTrue(np.all(np.abs(signal) <= envelope + 1e-9))

    def test_book_crossover_example(self):  # Eq. 17.4
        fc = sine.crossover_frequency(0.5 * sine.INCH, 12 * sine.G)
        self.assertAlmostEqual(fc, 15.3, delta=0.05)
        x, a = sine.sweep_profile(0.5 * sine.INCH, 12 * sine.G, [5, fc, 100])
        np.testing.assert_allclose(x[:2], 0.5 * sine.INCH)
        np.testing.assert_allclose(a[1:], 12 * sine.G)

    def test_log_sweep(self):  # Section 17.2.3: 20 to 2000 Hz takes about 400 s
        octaves, minutes, cycles = sine.log_sweep(20, 2000, 1)
        self.assertAlmostEqual(minutes * 60, 400, delta=2)
        t = np.linspace(0, minutes, 200_001)
        f = 20 * 2**t
        integral = np.sum((f[1:] + f[:-1]) / 2 * np.diff(t)) * 60
        self.assertAlmostEqual(cycles / integral, 1, places=6)
        with self.assertRaises(ValueError):
            sine.log_sweep(100, 10, 1)

    def test_half_power_band(self):
        low, high = sine.half_power_band(200, 10)
        self.assertAlmostEqual(high - low, 20)
        self.assertAlmostEqual(low * high, 200**2)
        _, minutes, cycles = sine.log_sweep(low, high, 1)
        self.assertAlmostEqual(20 * cycles, 20 * 60 * 20 / math.log(2))
        self.assertAlmostEqual(20 * minutes, 2.88, delta=0.01)

    def test_zero_frequency_is_rejected(self):
        with self.assertRaises(ValueError):
            sine.peak_amplitudes("Acceleration", 1, 0)


class PageTests(unittest.TestCase):
    def page(self):
        at = AppTest.from_file(str(ROOT / "views/sinusoidal.py"), default_timeout=20).run()
        self.assertFalse(at.exception)
        return at

    def widget(self, widgets, label):
        return next(w for w in widgets if w.label == label)

    def metric(self, at, label):
        return self.widget(at.metric, label).value

    def test_home(self):
        at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
        self.assertFalse(at.exception)
        self.assertEqual(at.title[0].value, "Vibration Analysis")

    def test_graphs(self):
        charts = [json.loads(c.proto.spec) for c in self.page().get("plotly_chart")]
        self.assertEqual([len(c["data"]) for c in charts], [3, 1, 2, 2])
        axes = charts[0]["layout"]
        self.assertEqual({axes["xaxis"]["matches"], axes["xaxis2"]["matches"]}, {"x3"})
        self.assertEqual(charts[3]["layout"]["xaxis"]["type"], "log")

    def test_converter_inputs(self):
        at = self.page()
        self.assertEqual(self.metric(at, "Peak displacement"), "10.26 mm")
        self.widget(at.selectbox, "Known quantity").select("Displacement").run()
        self.widget(at.selectbox, "Amplitude type").select("Peak-to-peak").run()
        self.assertFalse(at.exception)
        self.assertEqual(self.metric(at, "Peak displacement"), "2.5 mm")

    def test_beat_edge_cases(self):
        at = self.page()
        self.assertEqual(self.metric(at, "Beat frequency"), "108 Hz")
        second = self.widget(at.number_input, "Frequency 2 (Hz)")
        for value, message in ((583.0, "no beat"), (583.01, "only the envelope")):
            second.set_value(value).run()
            self.assertFalse(at.exception)
            self.assertIn(message, at.info[0].value)

    def test_sweep_inputs(self):
        at = self.page()
        self.assertEqual(self.metric(at, "Crossover frequency"), "59.57 Hz")
        self.assertEqual(self.metric(at, "Time per sweep cycle"), "11.29 min")
        end = self.widget(at.number_input, "End frequency (Hz)")
        end.set_value(50.0).run()
        self.assertFalse(at.exception)
        self.assertTrue(any("displacement controls" in m.value for m in at.markdown))
        end.set_value(5.0).run()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.error), 1)

    def test_duration_in_hours(self):
        at = self.page()
        self.widget(at.number_input, "Sweep rate (octaves/min)").set_value(0.5).run()
        self.widget(at.selectbox, "Duration set by").select("Hours").run()
        self.assertFalse(at.exception)
        self.assertEqual(self.metric(at, "Time per axis"), "22 h")
        self.assertEqual(self.metric(at, "Total sweep time"), "66 h")
        # 22 h = 1320 min; one cycle is 2 * log2(50) / 0.5 = 22.58 min
        self.assertTrue(any("**58.47 sweep cycles**" in m.value for m in at.markdown))
        # Same time as the matching number of cycles gives the same damaging cycles
        sweeps = 1320 / (4 * math.log2(50))
        expected = 2 * sweeps * 60 * 20 / (0.5 * math.log(2))
        self.assertEqual(self.metric(at, "Damaging cycles per axis"), f"{expected:,.0f}")

    def test_resonance_inputs(self):
        at = self.page()
        self.assertEqual(self.metric(at, "Input at resonance"), "3.536 Grms")
        self.assertEqual(self.metric(at, "Response at resonance"), "35.36 Grms")
        self.assertEqual(self.metric(at, "Damaging cycles per axis"), "34,625")
        resonance = self.widget(at.number_input, "Resonance frequency (Hz)")
        for edge in (10.0, 500.0):  # band is cut off at the end of the sweep
            resonance.set_value(edge).run()
            self.assertFalse(at.exception)
            self.assertEqual(len(at.warning), 0)
        resonance.set_value(900.0).run()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.warning), 1)


if __name__ == "__main__":
    unittest.main()
