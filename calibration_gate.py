"""Compare raw COG samples against independently calibrated reference samples.
No catalog flag alone is sufficient. Inputs must be co-located, cloud-free,
non-nodata samples of the same acquisition and band.
"""
import numpy as np

def verify_calibration(raw, reference, *, scale, offsets=(0., -.1), tolerance=.0002):
    raw, reference = np.asarray(raw, float), np.asarray(reference, float)
    if raw.shape != reference.shape or raw.size < 10:
        raise ValueError("At least ten paired samples required")
    if not np.isfinite(raw).all() or not np.isfinite(reference).all() or np.any(raw <= 0):
        raise ValueError("Invalid or nodata samples")
    if not np.isfinite(scale) or scale <= 0 or not 0 < tolerance <= .001:
        raise ValueError("Invalid scale or tolerance")
    candidates = tuple(float(x) for x in offsets)
    if len(set(candidates)) < 2 or not np.isfinite(candidates).all():
        raise ValueError("Distinct finite candidate offsets required")
    errors = {offset: float(np.max(np.abs(raw * scale + offset - reference)))
              for offset in candidates}
    matches = [offset for offset, error in errors.items() if error <= tolerance]
    if len(matches) != 1:
        raise ValueError("Calibration unresolved")
    return {"scale": float(scale), "offset": matches[0],
            "max_error": errors[matches[0]], "sample_count": int(raw.size)}
