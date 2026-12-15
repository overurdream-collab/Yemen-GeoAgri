import unittest

import numpy as np
from osgeo import osr

from tools.public_common_pixels import compare


def scene(key, values, *, origin=0, inside=None, epsg=32638):
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(epsg)
    samples = np.array(values, dtype=float)
    return ({'scene_id':key}, samples,
            np.ones(samples.shape, dtype=bool) if inside is None else np.array(inside, dtype=bool),
            srs.ExportToWkt(), (origin, 10, 0, 0, 0, -10))


class PairedPublicPixels(unittest.TestCase):
    def test_median_paired_is_not_difference_of_medians(self):
        a = scene('a', [0, .2, .9] * 10)
        b = scene('b', [.4, .9, 1] * 10)
        self.assertAlmostEqual(compare(a,b)['median_pixel_delta_ndvi'], .4)

    def test_individually_usable_masks_can_fail_together(self):
        a = scene('a', [.2]*70 + [np.nan]*30)
        b = scene('b', [np.nan]*30 + [.1]*70)
        out = compare(a,b)
        self.assertEqual(out['common_pixels'], 40)
        self.assertEqual(out['status'], 'insufficient_common_pixels')
        self.assertIsNone(out['median_pixel_delta_ndvi'])

    def test_exact_coverage_and_minimum(self):
        a = scene('a', [.2]*100)
        b = scene('b', [.1]*70 + [np.nan]*30)
        self.assertEqual(compare(a,b)['status'], 'comparable')
        under = scene('c', [.2]*29)
        self.assertEqual(compare(under,under)['status'], 'insufficient_common_pixels')

    def test_reject_misalignment_crs_and_footprint(self):
        a = scene('a', [.2]*40)
        others = [scene('b', [.2]*40, origin=10),
                  scene('b', [.2]*40, epsg=32637),
                  scene('b', [.2]*40, inside=[True]*39+[False])]
        for other in others:
            with self.subTest():
                self.assertEqual(compare(a,other)['status'], 'incompatible_grid')

    def test_infinity_and_outside_do_not_count(self):
        mask = [True]*44 + [False]*3
        a = scene('a', [.2]*47, inside=mask)
        b = scene('b', [.1]*31+[np.inf]*13+[.9]*3, inside=mask)
        out = compare(a,b)
        self.assertEqual((out['field_pixels'],out['common_pixels']), (44,31))
        self.assertAlmostEqual(out['median_pixel_delta_ndvi'], -.1)
