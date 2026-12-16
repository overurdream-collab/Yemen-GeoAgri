import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from osgeo import gdal, osr

import compare_public_safe_jp2 as probe


def raster(value, shift=0):
    ds = gdal.GetDriverByName("MEM").Create("",4,4,1,gdal.GDT_UInt16)
    s = osr.SpatialReference()
    s.ImportFromEPSG(32638)
    ds.SetSpatialRef(s)
    ds.SetGeoTransform((400000+shift,20,0,1700000,0,-20))
    ds.GetRasterBand(1).WriteArray(np.full((4,4),value,dtype=np.uint16))
    return ds


class PixelComparisonTest(unittest.TestCase):
    def test_no_unsigned_wrap_in_comparison(self):
        self.assertEqual(probe.compare(raster(3100),raster(3102),(1,1,2,2)),
                         {"pixels":4,"equal_dn":0,"max_absolute_dn_difference":2})

    def test_misalignment_rejected(self):
        with self.assertRaisesRegex(ValueError,"grids"):
            probe.compare(raster(3100),raster(3100,20),(1,1,2,2))

    def test_no_data_rejected(self):
        with self.assertRaisesRegex(ValueError,"NoData"):
            probe.compare(raster(0),raster(3100),(1,1,2,2))

    def test_real_file_formats_with_generated_pixels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            safe = root / probe.PRODUCT
            bands = safe / "GRANULE/mock/IMG_DATA/R20m"
            bands.mkdir(parents=True)
            meta = safe / "MTD_MSIL2A.xml"
            meta.write_text(f"<root><PRODUCT_URI>{probe.PRODUCT}</PRODUCT_URI></root>")
            jp2 = gdal.GetDriverByName("JP2OpenJPEG")
            tif = gdal.GetDriverByName("GTiff")
            for name in ("B8A","B11"):
                src = raster(3100)
                jp2.CreateCopy(str(bands / f"T38PMC_20261205T074131_{name}_20m.jp2"),src,
                               options=["REVERSIBLE=YES","QUALITY=100"])
                tif.CreateCopy(str(root / f"{name}.tif"),src)
            with patch.object(probe,"WINDOW",(1,1,2,2)):
                self.assertEqual(probe.run(safe,root)["status"],"matched")
                tif.CreateCopy(str(root / "B11.tif"),raster(3101))
                self.assertEqual(probe.run(safe,root)["status"],"mismatch")
            meta.write_text("<root><PRODUCT_URI>other</PRODUCT_URI></root>")
            with self.assertRaisesRegex(ValueError,"identity"):
                probe.run(safe,root)
