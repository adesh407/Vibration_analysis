import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

from calculations import bearing


class FormulaTests(unittest.TestCase):
    def test_published_6205_multiples(self):
        # Case Western Reserve University bearing data, 6205-2RS (it lists 2 x BSF = 4.7135)
        found = bearing.defect_frequencies(1, 9, 0.3126, 1.537)
        for value, expected in zip(found.values(), (3.5848, 5.4152, 4.7135 / 2, 0.39828)):
            self.assertAlmostEqual(value, expected, delta=0.0005)

    def test_ring_frequencies_add_up(self):
        found = list(bearing.defect_frequencies(50, 12, 10, 60, 25).values())
        self.assertAlmostEqual(found[0] + found[1], 12 * 50)
        self.assertAlmostEqual(found[0], 12 * found[3])

    def test_matches(self):
        found = {"A": 100.0, "B": 70.0}
        self.assertEqual([m[:2] for m in bearing.matches(201, found)], [("A", 2)])
        self.assertEqual(bearing.matches(120, found), [])

    def test_life(self):
        self.assertAlmostEqual(bearing.life_hours(10, 1, 1000), 1e9 / 60000)
        self.assertAlmostEqual(bearing.life_hours(10, 1, 1000, "Ball", 99), 0.25e9 / 60000)
        ratio = bearing.life_hours(10, 1, 1000, "Roller") / bearing.life_hours(10, 2, 1000, "Roller")
        self.assertAlmostEqual(ratio, 2 ** (10 / 3))

    def test_equivalent_load(self):
        self.assertEqual(bearing.equivalent_load(1000, 200, 0.3, 0.56, 1.45), 1000)
        self.assertAlmostEqual(bearing.equivalent_load(1000, 800, 0.3, 0.56, 1.45), 1720)


class PageTests(unittest.TestCase):
    def test_page(self):
        at = AppTest.from_file(str(ROOT / "views/bearing.py"), default_timeout=20).run()
        self.assertFalse(at.exception)

        def box(label):
            return next(n for n in at.number_input if n.label.startswith(label))

        value = {m.label: m.value for m in at.metric}
        self.assertEqual(value["Life without vibration"], "15,244 h")
        self.assertEqual(value["Extra load"], "245.2 N")
        box("Measured peak").set_value(180.0).run()
        self.assertFalse(at.exception)
        self.assertTrue(any("BPFO" in m.value and "1×" in m.value for m in at.markdown))
        box("Ball or roller d").set_value(50.0).run()
        self.assertFalse(at.exception)
        self.assertTrue(any("pitch diameter" in err.value for err in at.error))


if __name__ == "__main__":
    unittest.main()
