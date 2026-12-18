import unittest
import numpy as np
from calibration_gate import verify_calibration


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.raw = np.arange(2000, 3000, 100, dtype=float)

    def test_unapplied_offset(self):
        result = verify_calibration(self.raw, self.raw * .0001 - .1, scale=.0001)
        self.assertEqual(result["offset"], -.1)
        self.assertEqual(result["sample_count"], 10)

    def test_already_applied(self):
        result = verify_calibration(self.raw, self.raw * .0001, scale=.0001)
        self.assertEqual(result["offset"], 0.)

    def test_wrong_reference(self):
        with self.assertRaisesRegex(ValueError, "unresolved"):
            verify_calibration(self.raw, self.raw * .0001 + .05, scale=.0001)

    def test_ambiguous(self):
        with self.assertRaisesRegex(ValueError, "unresolved"):
            verify_calibration(self.raw, self.raw * .0001, scale=.0001,
                               offsets=(0., .0001))

    def test_insufficient(self):
        with self.assertRaises(ValueError):
            verify_calibration(self.raw[:9], self.raw[:9] * .0001, scale=.0001)

    def test_nodata(self):
        self.raw[0] = 0
        with self.assertRaises(ValueError):
            verify_calibration(self.raw, self.raw * .0001, scale=.0001)

    def test_nonfinite_reference(self):
        reference = self.raw * .0001
        reference[0] = np.nan
        with self.assertRaises(ValueError):
            verify_calibration(self.raw, reference, scale=.0001)

    def test_invalid_scale(self):
        with self.assertRaises(ValueError):
            verify_calibration(self.raw, self.raw * .0001, scale=0.)

if __name__ == "__main__":
    unittest.main()
