"""Compare original SAFE JP2 against COG DNs for one pinned public Yemen scene."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from osgeo import gdal
import numpy as np

PRODUCT = "S2C_MSIL2A_20261205T073301_N0513_R049_T38PMC_20261205T105246.SAFE"
PREFIX = "T38PMC_20261205T??????"
WINDOW = (1083, 4734, 2, 2)


def compare(cog, jp2, window):
    for d in (cog, jp2):
        if d is None or d.RasterCount != 1 or d.GetRasterBand(1).DataType != gdal.GDT_UInt16:
            raise ValueError("Expected a one-band UInt16 raster")
    crs, other = cog.GetSpatialRef(), jp2.GetSpatialRef()
    grid = cog.GetGeoTransform()
    if not crs or not other or not crs.IsSame(other) or grid != jp2.GetGeoTransform() or (
        cog.RasterXSize, cog.RasterYSize
    ) != (jp2.RasterXSize, jp2.RasterYSize) or (grid[1], grid[2], grid[4], grid[5]) != (20, 0, 0, -20):
        raise ValueError("Native 20 m grids do not match")
    x, y, w, h = window
    if min(x,y) < 0 or min(w,h) < 1 or x+w > cog.RasterXSize or y+h > cog.RasterYSize:
        raise ValueError("Sample window outside raster")
    a, b = (d.ReadAsArray(x,y,w,h) for d in (cog,jp2))
    if a is None or b is None or a.shape != (h,w) or b.shape != a.shape:
        raise ValueError("Incomplete window")
    if np.any(a == 0) or np.any(b == 0):
        raise ValueError("Sample contains NoData")
    return {"pixels": int(a.size), "equal_dn": int(np.count_nonzero(a == b)),
            "max_absolute_dn_difference": int(np.abs(a.astype("int32") - b.astype("int32")).max())}


def run(safe, cog_dir):
    if safe.name != PRODUCT or not (safe / "MTD_MSIL2A.xml").is_file():
        raise ValueError("This tool expects the specified public SAFE product only")
    xml = ET.parse(safe / "MTD_MSIL2A.xml").getroot()
    names = [e.text for e in xml.iter() if e.tag.rsplit("}", 1)[-1] == "PRODUCT_URI"]
    if names != [PRODUCT]:
        raise ValueError("Embedded SAFE product identity does not match")
    gdal.UseExceptions()
    checks = {}
    for band in ("B8A","B11"):
        matches = list(safe.glob(f"GRANULE/*/IMG_DATA/R20m/{PREFIX}_{band}_20m.jp2"))
        if len(matches) != 1:
            raise ValueError("Expected exactly one original JP2 per band")
        source = gdal.Open(str(matches[0]))
        cog = gdal.Open(str(cog_dir / f"{band}.tif"))
        if not source.GetDriver().ShortName.startswith("JP2") or cog.GetDriver().ShortName != "GTiff":
            raise ValueError("Unexpected raster formats")
        checks[band] = compare(cog, source, WINDOW)
    return {"product": PRODUCT, "window_xywh": WINDOW, "bands": checks,
            "status": "matched" if all(x["max_absolute_dn_difference"] == 0 for x in checks.values())
            else "mismatch", "scope": "sampled raw pixels; operator must establish file provenance"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("safe", type=Path)
    parser.add_argument("cog_dir", type=Path)
    args = parser.parse_args()
    try:
        result = run(args.safe, args.cog_dir)
    except (ValueError, RuntimeError, OSError, ET.ParseError):
        parser.exit(2, "Withheld: expected native public SAFE and COG samples are not comparable.\n")
    print(json.dumps(result))
    return 0 if result["status"] == "matched" else 1


if __name__ == "__main__":
    raise SystemExit(main())

