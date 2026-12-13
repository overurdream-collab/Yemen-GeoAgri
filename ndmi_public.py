"""Opt-in NDMI demonstration for the existing public Yemen study area only."""
import argparse
import json

import numpy as np
from osgeo import gdal

from ndmi import analyze_ndmi
from pipeline import DEMO, _footprint, _metadata, _remote_asset, _window, field, run

BANDS = {"nir08": "B8A", "swir16": "B11"}


def _matches_grid(a, b):
    crs_a, crs_b = a.GetSpatialRef(), b.GetSpatialRef()
    return (crs_a is not None and crs_b is not None and crs_a.IsSame(crs_b)
            and a.GetGeoTransform() == b.GetGeoTransform()
            and (a.RasterXSize, a.RasterYSize) == (b.RasterXSize, b.RasterYSize))


def process_ndmi(area, item, opener=_remote_asset):
    geom, _ = field(area)
    assets = item["assets"]
    for key, name in BANDS.items():
        bands = assets[key].get("eo:bands")
        if (not isinstance(bands, list) or len(bands) != 1 or
                not isinstance(bands[0], dict) or bands[0].get("name") != name):
            raise ValueError("Expected explicit B8A and B11 band provenance")
    nir, swir, scl = (gdal.Open(opener(assets[key]), gdal.GA_ReadOnly)
                      for key in ("nir08", "swir16", "scl"))
    expected_grid = (20.0, 0.0, 0.0, -20.0)
    gt = nir.GetGeoTransform()
    if (nir.GetSpatialRef() is None or nir.GetSpatialRef().GetLinearUnits() != 1.0 or
        (gt[1], gt[2], gt[4], gt[5]) != expected_grid or
        not _matches_grid(nir, swir) or not _matches_grid(nir, scl)):
        raise ValueError("Expected matching native 20 m grids; no resampling")
    geom, win, _, window_gt = _window(nir, geom)
    _, _, width, height = win
    mask = _footprint(geom, nir.GetSpatialRef(), window_gt, width, height)

    def reflectance(ds, asset):
        scale, offset, nodata = _metadata(asset)
        values = ds.ReadAsArray(*win)
        return np.where(values == nodata, np.nan, values.astype(np.float64) * scale + offset)

    result, _ = analyze_ndmi(reflectance(nir, assets["nir08"]),
                             reflectance(swir, assets["swir16"]), scl.ReadAsArray(*win), mask)
    return {"scene_id": item["id"], "datetime": item["properties"]["datetime"], **result}


def run_public(start, end):
    result = run(DEMO, start, end, scene_processor=process_ndmi)
    result.update(study_kind="public-example", product="NDMI_B8A_B11",
                  source="Sentinel-2 L2A / Earth Search", native_resolution_m=20,
                  minimum_valid_pixels=30, minimum_coverage=0.7,
                  note="Independent date masks; spectral screening only, not soil moisture, irrigation advice, or crop diagnosis.")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    args = parser.parse_args()
    print(json.dumps(run_public(args.start, args.end), indent=2, allow_nan=False))
