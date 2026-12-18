"""NDMI screening on an already aligned native 20 m grid; no upsampling."""
import numpy as np

def analyze_ndmi(nir, swir, scl, field_mask, min_pixels=30, min_coverage=.70):
    nir, swir = np.asarray(nir, dtype=float), np.asarray(swir, dtype=float)
    scl, field = np.asarray(scl), np.asarray(field_mask, dtype=bool)
    if nir.ndim != 2 or not (nir.shape == swir.shape == scl.shape == field.shape):
        raise ValueError("Expected identical two-dimensional grids")
    if min_pixels < 1 or not 0 < min_coverage <= 1:
        raise ValueError("Invalid quality thresholds")
    valid = (field & np.isin(scl, [4, 5]) & np.isfinite(nir) &
             np.isfinite(swir) & (nir >= 0) & (swir >= 0) & ((nir + swir) > 0))
    n, k = int(field.sum()), int(valid.sum())
    coverage = k / n if n else 0.
    values = np.full(nir.shape, np.nan)
    np.divide(nir-swir, nir+swir, out=values, where=valid)
    result = dict(status="insufficient_data", field_pixels=n, valid_pixels=k,
                  coverage=round(coverage, 4), median_ndmi=None, p10=None, p90=None)
    if k >= min_pixels and coverage >= min_coverage:
        result.update(status="usable", median_ndmi=float(np.median(values[valid])),
                      p10=float(np.percentile(values[valid], 10)),
                      p90=float(np.percentile(values[valid], 90)))
    return result, values
