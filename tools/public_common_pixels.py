"""Compare fixed public NDVI scenes on exactly the same clear pixels, or abstain."""
import json

import numpy as np
from osgeo import osr

import pipeline

CASES = (
    ("2026-12-05", "S2C_T38PMC_20261205T074131_L2A"),
    ("2026-12-07", "S2A_T38PMC_20261207T074425_L2A"),
    ("2026-11-10", "S2B_T38PMC_20261110T073820_L2A"),
)


def compare(first, second):
    a, x, m, crs_a, gt_a = first
    b, y, n, crs_b, gt_b = second
    result = {'previous_scene': a['scene_id'], 'current_scene': b['scene_id'],
              'status': 'incompatible_grid', 'common_pixels': None,
              'field_pixels': None, 'median_pixel_delta_ndvi': None}
    left, right = (osr.SpatialReference(wkt=wkt) for wkt in (crs_a, crs_b))
    if (gt_a != gt_b or not left.IsSame(right) or not (x.shape == y.shape == m.shape == n.shape)
            or not np.array_equal(m, n)):
        return result
    common = m & np.isfinite(x) & np.isfinite(y)
    total, count = int(m.sum()), int(common.sum())
    result.update(status='insufficient_common_pixels', field_pixels=total, common_pixels=count)
    if count >= 30 and 10 * count >= 7 * total:
        result.update(status='comparable',
                      median_pixel_delta_ndvi=float(np.median(y[common]-x[common])))
    return result


def retrieve(day, scene_id):
    matches = [item for item in pipeline.discover(pipeline.DEMO, day, day)
               if item['id'] == scene_id]
    if len(matches) != 1:
        raise ValueError('Archived public scene not found: ' + scene_id)
    return pipeline._read_scene_grid(pipeline.DEMO, matches[0], pipeline._remote_asset)


def main():
    first, second, cloudy = (retrieve(*case) for case in CASES)
    print(json.dumps({'study_kind':'public-example',
                      'method':'Median of paired NDVI differences on common clear 10 m pixels; not field diagnosis',
                      'comparisons':[compare(first, second), compare(cloudy, first)]},
                     indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
