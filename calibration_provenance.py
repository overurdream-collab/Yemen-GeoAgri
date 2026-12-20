"""Validate paired sample provenance before numerical calibration.

Metadata must be extracted from actual assets by the caller; this module
does not authenticate sources or retrieve pixels.
"""
from dataclasses import dataclass
import numpy as np
from calibration_gate import verify_calibration


@dataclass(frozen=True)
class SampleSet:
    product_id: str
    band: str
    source: str
    asset_id: str
    crs: str
    xy: object
    values: object
    clear: object


def verify_paired_samples(raw, reference, *, scale, **options):
    for s in (raw, reference):
        if any(not isinstance(v, str) or not v.strip() for v in
               (s.product_id, s.band, s.source, s.asset_id, s.crs)):
            raise ValueError("Missing provenance")
        if s.band not in ("B04", "B08", "B8A", "B11"):
            raise ValueError("Unsupported band")
    if (raw.product_id, raw.band, raw.crs) != (
            reference.product_id, reference.band, reference.crs):
        raise ValueError("Product, band or CRS mismatch")
    if raw.source == reference.source or raw.asset_id == reference.asset_id:
        raise ValueError("Independent reference required")
    a, b = np.asarray(raw.xy, float), np.asarray(reference.xy, float)
    if (a.ndim != 2 or a.shape[1] != 2 or a.shape != b.shape
            or not np.isfinite(a).all() or not np.array_equal(a, b)
            or len(np.unique(a, axis=0)) != len(a)):
        raise ValueError("Sample coordinate mismatch or duplicates")
    for s in (raw, reference):
        values, clear = np.asarray(s.values), np.asarray(s.clear)
        if values.shape != (len(a),) or clear.shape != values.shape:
            raise ValueError("Sample shape mismatch")
        if clear.dtype != np.bool_ or not clear.all():
            raise ValueError("Clear samples required")
    result = verify_calibration(raw.values, reference.values,
                                scale=scale, **options)
    return dict(result, product_id=raw.product_id, band=raw.band,
                raw_asset=raw.asset_id, reference_asset=reference.asset_id,
                raw_source=raw.source, reference_source=reference.source,
                crs=raw.crs)
