"""Local native-grid GeoTIFF fixtures; no network or real parcel."""
from copy import deepcopy
import unittest
from uuid import uuid4

import numpy as np
from osgeo import gdal, osr

from ndmi_public import process_ndmi


class NativeNDMITests(unittest.TestCase):
    def setUp(self):
        self.assets = {}
        self.prefix = f"/vsimem/{uuid4()}"
        self.ref = osr.SpatialReference()
        self.ref.ImportFromEPSG(32638)
        wgs = osr.SpatialReference()
        wgs.ImportFromEPSG(4326)
        wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        transform = osr.CoordinateTransformation(self.ref, wgs)
        self.area = {"type": "Polygon", "coordinates": [[
            transform.TransformPoint(400000+x,1700000-y)[:2]
            for x,y in [(0,0),(200,0),(200,200),(0,200),(0,0)]]]}

        self.write("nir08", 7000, "B8A")
        self.write("swir16", 3000, "B11")
        self.write("scl", 4)
        self.item = {"id": "SYNTHETIC", "properties": {"datetime": "2026-01-01T00:00:00Z"},
                     "assets": self.assets}

    def write(self, key, value, band=None, shift=0, spacing=20):
        path = f"{self.prefix}-{key}.tif"
        ds = gdal.GetDriverByName("GTiff").Create(path, 12,12,1,gdal.GDT_UInt16)
        ds.SetProjection(self.ref.ExportToWkt())
        ds.SetGeoTransform((400000+shift,spacing,0,1700000,0,-spacing))
        ds.GetRasterBand(1).WriteArray(np.full((12,12), value, dtype=np.uint16))
        ds = None
        self.assets[key] = {"href": path, "raster:bands": [{"scale": .0001,"offset": -.1,"nodata": 0}],
                            "eo:bands": [{"name": band}]}

    def tearDown(self):
        for a in self.assets.values():
            gdal.Unlink(a["href"])

    def process(self, item=None):
        return process_ndmi(self.area, self.item if item is None else item, opener=lambda a:a["href"])

    def test_native_grid_reflectances(self):
        result = self.process()
        self.assertEqual((result["field_pixels"],result["valid_pixels"]),(100,100))
        self.assertEqual(result["scene_id"], "SYNTHETIC")
        self.assertAlmostEqual(result["median_ndmi"], .5)

    def test_masked_cloud_does_not_become_zero(self):
        self.write("scl", 9)
        result = self.process()
        self.assertEqual(result["valid_pixels"], 0)
        self.assertIsNone(result["median_ndmi"])

    def test_reject_offset_or_wrong_resolution(self):
        for shift,spacing in [(10,20),(0,10)]:
            with self.subTest(shift=shift, spacing=spacing):
                self.write("swir16", 3000, "B11", shift, spacing)
                with self.assertRaisesRegex(ValueError, 'native 20 m grids'):
                    self.process()

    def test_reject_mislabeled_band(self):
        wrong = deepcopy(self.item)
        wrong["assets"]["nir08"]["eo:bands"][0]["name"] = "B08"
        with self.assertRaisesRegex(ValueError, "band provenance"):
            self.process(wrong)
