import unittest
from contextlib import ExitStack
import numpy as np
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from ndmi_raster import analyze_rasters


class RasterTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.transform = from_origin(400000, 1700000, 20, 20)

    def raster(self, value, **kwargs):
        data = np.full((10, 10), value, dtype="uint16") if np.isscalar(value) else value
        profile = dict(driver="GTiff", width=10, height=10, count=1,
                       dtype=data.dtype, crs="EPSG:32638", transform=self.transform)
        profile.update(kwargs)
        mem = self.stack.enter_context(MemoryFile())
        with mem.open(**profile) as ds:
            ds.write(data, 1)
        return self.stack.enter_context(mem.open())

    def analyze(self, nir=None, swir=None, scl=None, field=None, **kwargs):
        calibration = dict(nir_scale=.0001, nir_offset=-.1,
                           swir_scale=.0001, swir_offset=-.1)
        calibration.update(kwargs)
        return analyze_rasters(
            nir if nir is not None else self.raster(7000),
            swir if swir is not None else self.raster(3000),
            scl if scl is not None else self.raster(4),
            field if field is not None else self.raster(1), **calibration)

    def test_calibration(self):
        result, values = self.analyze()
        self.assertEqual(result["status"], "usable")
        self.assertAlmostEqual(result["median_ndmi"], .5)
        np.testing.assert_allclose(values, .5)

    def test_shifted_grid(self):
        with self.assertRaisesRegex(ValueError, "grid mismatch"):
            self.analyze(swir=self.raster(3000, transform=from_origin(400010, 1700000, 20, 20)))

    def test_crs_mismatch(self):
        with self.assertRaisesRegex(ValueError, "grid mismatch"):
            self.analyze(scl=self.raster(4, crs="EPSG:32639"))

    def test_wrong_resolution(self):
        with self.assertRaisesRegex(ValueError, "20 m"):
            self.analyze(nir=self.raster(7000, transform=from_origin(400000, 1700000, 10, 10)))

    def test_nodata_and_cloud(self):
        nir = np.full((10, 10), 7000, dtype="uint16")
        nir[0, 0] = 0
        scl = np.full((10, 10), 4, dtype="uint16")
        scl[0, 1] = 9
        result, values = self.analyze(nir=self.raster(nir, nodata=0), scl=self.raster(scl))
        self.assertEqual(result["valid_pixels"], 98)
        self.assertTrue(np.isnan(values[0, :2]).all())

    def test_invalid_field(self):
        with self.assertRaisesRegex(ValueError, "binary"):
            self.analyze(field=self.raster(2))

    def test_invalid_calibration(self):
        with self.assertRaisesRegex(ValueError, "calibration"):
            self.analyze(nir_scale=0)


if __name__ == "__main__":
    unittest.main()
