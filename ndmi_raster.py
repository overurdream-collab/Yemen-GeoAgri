"""Fail-closed native 20 m NDMI raster adapter; no implicit resampling."""
import numpy as np
from ndmi import analyze_ndmi

def analyze_rasters(nir, swir, scl, field, *, nir_scale, nir_offset,
                    swir_scale, swir_offset, **quality):
    """Accept open rasterio datasets with explicit reflectance calibration.

    Field is a binary raster on the same grid. Offsets are in reflectance
    units (reflectance = DN * scale + offset). Caller must verify provenance.
    """
    if nir.crs is None or not nir.crs.is_projected:
        raise ValueError("Projected CRS required")
    if nir.crs.linear_units_factor[1] != 1:
        raise ValueError("Metre CRS required")
    t = nir.transform
    if not np.allclose([t.a, t.b, t.d, t.e], [20, 0, 0, -20], rtol=0, atol=1e-8):
        raise ValueError("North-up native 20 m grid required")
    for ds in (nir, swir, scl, field):
        if (ds.count != 1 or ds.crs != nir.crs or ds.transform != t
                or ds.shape != nir.shape):
            raise ValueError("Raster grid mismatch")
    for scale, offset in ((nir_scale, nir_offset), (swir_scale, swir_offset)):
        if not np.isfinite(scale) or scale <= 0 or not np.isfinite(offset):
            raise ValueError("Invalid reflectance calibration")
    def reflectance(ds, scale, offset):
        a = ds.read(1, masked=True).astype(float)
        return a.filled(np.nan) * scale + offset
    f = field.read(1, masked=True)
    if np.any(np.ma.getmaskarray(f)) or not np.isin(f.data, [0, 1]).all():
        raise ValueError("Complete binary field mask required")
    return analyze_ndmi(reflectance(nir, nir_scale, nir_offset),
                        reflectance(swir, swir_scale, swir_offset),
                        scl.read(1, masked=True).astype(float).filled(np.nan),
                        f.data == 1, **quality)
