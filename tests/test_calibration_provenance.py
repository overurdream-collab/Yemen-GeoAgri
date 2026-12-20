import unittest
from dataclasses import replace
import numpy as np
from calibration_provenance import SampleSet, verify_paired_samples


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        xy = np.column_stack((np.arange(10)*20, np.zeros(10)))
        dn = np.arange(2000, 3000, 100)
        self.raw = SampleSet("synthetic-product", "B11", "cog", "a",
                             "EPSG:32638", xy, dn, np.ones(10, bool))
        self.ref = replace(self.raw, source="reference", asset_id="b",
                           values=dn*.0001-.1)

    def verify(self, ref):
        return verify_paired_samples(self.raw, ref, scale=.0001)

    def test_match(self):
        self.assertEqual(self.verify(self.ref)["offset"], -.1)

    def test_mismatches(self):
        for changes in (dict(product_id="other"), dict(band="B8A"),
                        dict(crs="EPSG:32639"), dict(source="cog"),
                        dict(asset_id="a"), dict(asset_id=""),
                        dict(xy=self.ref.xy[::-1]),
                        dict(clear=np.zeros(10, bool)),
                        dict(values=self.ref.values[:9])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.verify(replace(self.ref, **changes))

    def test_duplicate_coordinates(self):
        xy = np.zeros((10, 2))
        with self.assertRaises(ValueError):
            verify_paired_samples(replace(self.raw, xy=xy),
                                  replace(self.ref, xy=xy), scale=.0001)


if __name__ == "__main__":
    unittest.main()
