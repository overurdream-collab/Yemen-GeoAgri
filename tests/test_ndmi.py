import unittest
import numpy as np
from ndmi import analyze_ndmi

class NdmiTests(unittest.TestCase):
    def setUp(self):
        self.nir = np.full((10,10), .6)
        self.swir = np.full((10,10), .2)
        self.scl = np.full((10,10), 4)
        self.field = np.ones((10,10), dtype=bool)

    def run_index(self):
        return analyze_ndmi(self.nir,self.swir,self.scl,self.field)

    def test_formula(self):
        result, values = self.run_index()
        self.assertEqual(result["status"], "usable")
        self.assertAlmostEqual(result["median_ndmi"], .5)
        self.assertTrue(np.allclose(values,.5))

    def test_cloud_and_nodata(self):
        self.scl[:2] = 9
        self.nir[2,0] = np.nan
        self.swir[2,1] = -1
        self.nir[2,2] = self.swir[2,2] = 0
        result, values = self.run_index()
        self.assertEqual(result["valid_pixels"],77)
        self.assertEqual(np.isnan(values).sum(),23)

    def test_small_field(self):
        self.field[:] = False
        self.field[:2] = True
        result,_ = self.run_index()
        self.assertEqual(result["coverage"],1)
        self.assertIsNone(result["median_ndmi"])

    def test_low_coverage(self):
        self.scl[:4] = 8
        result,_ = self.run_index()
        self.assertEqual(result["coverage"],.6)
        self.assertIsNone(result["median_ndmi"])

    def test_empty_and_mismatch(self):
        self.field[:] = False
        self.assertEqual(self.run_index()[0]["coverage"],0)
        with self.assertRaises(ValueError):
            analyze_ndmi(self.nir,self.swir[:2],self.scl,self.field)

if __name__ == "__main__":
    unittest.main()
