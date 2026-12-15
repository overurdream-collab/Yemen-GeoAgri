import unittest

import numpy as np

from live_public_small_windows import summarize


class SmallWindowsTest(unittest.TestCase):
    def test_clear_small_window_still_withheld(self):
        values = np.full((5, 5), 0.4)
        result = summarize(values, np.ones_like(values, dtype=bool), 5)
        self.assertEqual(result["max_valid_pixels"], 25)
        self.assertEqual(result["usable_windows"], 0)
        self.assertIsNone(result["usable_ndvi_range"])

    def test_quality_thresholds_and_footprint(self):
        values = np.full((7, 7), 0.4)
        mask = np.ones_like(values, dtype=bool)
        mask[0, 0] = False
        self.assertEqual(summarize(values, mask, 6)["usable_windows"], 3)
        values[:2, :] = np.nan
        self.assertEqual(summarize(values, mask, 6)["usable_windows"], 2)
        self.assertEqual(summarize(values, mask, 7)["overlapping_windows"], 0)

    def test_high_clear_count_does_not_override_low_coverage(self):
        values = np.full((10, 10), 0.4)
        values[:3, :] = np.nan
        mask = np.ones_like(values, dtype=bool)
        self.assertEqual(summarize(values, mask, 10)["usable_windows"], 1)
        values[3, 0] = np.nan
        self.assertEqual(summarize(values, mask, 10)["usable_windows"], 0)
