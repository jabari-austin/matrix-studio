"""Headless renderer tests. Does not touch the panel or alter saved settings."""
from datetime import datetime
import unittest

from orientation import cardinal, rotation
from program import defaults, validate, ANGLES
from views import render, physical
from test_display import sample


class StudioTests(unittest.TestCase):
    def test_all_orientations(self):
        now = datetime(2028, 2, 29, 23, 59)
        program = validate(defaults())
        for kind in ["ticker", "countdown", "card"]:
            program["rows"].append(dict(kind=kind, text="HELLO", caption="PIXELS",
                color="#ff9900", bg="#111111", date="2028-03-01", id=kind))
        for angle in ANGLES:
            for row in program["rows"]:
                for data in (None, sample(now), dict(sample(now), stale=True)):
                    frame = render(row, now, data, angle, 1.5)
                    self.assertIsNotNone(frame.getbbox(),row["id"])
                    self.assertEqual(physical(frame,angle).size,(64,32))

    def test_calibration(self):
        self.assertEqual([rotation([-1,-2], k) for k in [-1,-2,1,2]], list(ANGLES))
        self.assertIsNone(rotation([-1,-2], 3))
        self.assertEqual(cardinal([0.02,-1,0.1]), -2)
        self.assertIsNone(cardinal([0.71,0.71,0]))
        self.assertIsNone(cardinal([2,0,0]))

    def test_bad_edits(self):
        for value in (0, -1, 3601, "15", None):
            program = defaults()
            program["rows"][0]["seconds"] = value
            with self.assertRaises(ValueError):
                validate(program)


if __name__ == "__main__":
    unittest.main()
